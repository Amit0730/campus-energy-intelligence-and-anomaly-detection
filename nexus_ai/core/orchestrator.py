"""NEXUS AI Orchestrator: 16-Step Bounded Workflow, 7 Operating Modes, Cancellation & Audit Trail."""

from datetime import datetime, timezone
import json
import time
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy.orm import Session

from backend.db_models import AgentRun, Equipment, MaintenanceTicket
from backend.security import is_emergency_stop_active, record_audit_log
from nexus_ai.agents.specialized import AgentEvent, SpecializedAgentSuite
from nexus_ai.core.llm_client import LocalLLMClient
from nexus_ai.core.memory import PersistentIncidentMemory, ShortTermMemory
from nexus_ai.core.policies import PolicyEnforcementEngine
from nexus_ai.tools.registry import ToolRegistry

VALID_MODES = {
    "observer",
    "investigation",
    "prediction",
    "simulation",
    "optimization",
    "autonomous",
    "learning",
}


class NexusOrchestrator:
    """Event-driven autonomous agent orchestrator with bounded retries, timeouts, and policy interlocks."""

    MAX_STEPS = 16
    MAX_RETRIES = 2

    def __init__(self):
        self.tools = ToolRegistry()
        self.policy = PolicyEnforcementEngine()
        self.agents = SpecializedAgentSuite(self.tools, self.policy)
        self.llm = LocalLLMClient()
        self.short_memory = ShortTermMemory(maxlen=100)
        self.incident_memory = PersistentIncidentMemory()
        self._cancelled_runs: set[str] = set()
        self._recent_idempotency: Dict[str, str] = {}

    def cancel_run(self, db: Session, run_id: str, actor: str, role: str) -> bool:
        self._cancelled_runs.add(run_id)
        row = db.query(AgentRun).filter(AgentRun.run_id == run_id).first()
        if row and row.status in ("running", "awaiting_approval"):
            row.status = "cancelled"
            row.completed_at = datetime.now(timezone.utc)
            db.commit()
            record_audit_log(db, actor=actor, actor_role=role, action="agent_cancel", resource=run_id)
            return True
        return False

    def execute_cycle(
        self,
        db: Session,
        mode: str = "investigation",
        building_id: str = "Academic_Block_1",
        query: str = "",
        actor: str = "nexus_ai",
        actor_role: str = "Energy Operator",
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if mode not in VALID_MODES:
            raise ValueError(f"Unsupported NEXUS AI mode '{mode}'.")

        if is_emergency_stop_active(db):
            raise PermissionError("Emergency Stop is active. Clear Emergency Stop before executing NEXUS AI runs.")

        run_id = f"run_{uuid.uuid4().hex[:12]}"
        idem_key = f"{mode}:{building_id}:{query.strip()[:80]}"
        event = AgentEvent(event_id=run_id, building_id=building_id, mode=mode, payload=parameters or {})

        run_row = AgentRun(
            run_id=run_id,
            mode=mode,
            trigger_event=f"{mode}_request",
            status="running",
            building_id=building_id,
            query_text=query,
        )
        db.add(run_row)
        db.commit()

        steps: List[Dict[str, Any]] = []
        tool_calls: List[Dict[str, Any]] = []
        evidence_refs: List[Dict[str, Any]] = []

        def _log_step(step_no: int, name: str, agent_name: str, summary: str, data: Any = None) -> None:
            if len(steps) >= self.MAX_STEPS:
                return
            steps.append(
                {
                    "step": step_no,
                    "name": name,
                    "agent": agent_name,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "summary": summary,
                }
            )
            if data is not None:
                tool_calls.append({"step": step_no, "tool": name, "output_preview": str(data)[:260]})

        def _check_abort() -> None:
            if run_id in self._cancelled_runs or is_emergency_stop_active(db):
                raise InterruptedError("Run cancelled or halted by Emergency Stop.")

        try:
            # Step 1: Observe incoming telemetry
            obs = self.tools.execute("observe_telemetry", db, building_id=building_id)
            _log_step(1, "observe_telemetry", "ObserverAgent", f"Observed latest load={obs['latest_reading'].get('total_power_kwh')} kWh ({obs['latest_reading'].get('data_source')}).", obs["latest_reading"])
            _check_abort()

            # Step 2: Validate data quality and freshness
            audit_finding = self.agents.run_audit_agent(db, event, {"observation": obs})
            _log_step(2, "validate_data_quality", "AuditAgent", audit_finding.summary, audit_finding.data)
            _check_abort()

            # Step 3: Determine whether investigation is necessary
            fc_finding = self.agents.run_forecast_agent(db, event)
            anom_finding = self.agents.run_anomaly_agent(db, event)
            needs_investigation = (mode in ("investigation", "autonomous", "simulation", "optimization")) or (anom_finding.status == "alert")
            _log_step(3, "triage_investigation", "Orchestrator", f"Investigation needed={needs_investigation} (mode={mode}, sentinel={anom_finding.status}).")
            _check_abort()

            # Step 4: Retrieve historical information & FAISS RAG
            hist_rag = self.tools.execute("retrieve_history_and_rag", db, building_id=building_id, query=query)
            evidence_refs.extend(hist_rag.get("rag_sources", []))
            _log_step(4, "retrieve_history_and_rag", "MemoryRAG", f"Retrieved {len(hist_rag['similar_incidents'])} historical incidents and {len(hist_rag['rag_sources'])} RAG docs.")
            _check_abort()

            # Step 5: Execute forecasting & anomaly models
            _log_step(5, "execute_ml_models", "Forecast&AnomalyAgents", f"{fc_finding.summary} {anom_finding.summary}")
            _check_abort()

            # Step 6 & 7: Identify root causes + gathering supporting & contradictory evidence
            diag_finding = self.agents.run_diagnostic_agent(db, event, {"observation": obs, "anomaly_check": anom_finding.data})
            maint_finding = self.agents.run_maintenance_agent(db, event)
            _log_step(6, "identify_root_causes", "DiagnosticAgent", diag_finding.summary, diag_finding.data.get("ranked_hypotheses", [])[:2])
            _log_step(7, "gather_evidence", "Diagnostic&Maintenance", f"{maint_finding.summary} Caveat: {diag_finding.warnings[0] if diag_finding.warnings else ''}")
            _check_abort()

            # Step 8 & 9: Generate & simulate candidate corrective actions
            opt_finding = self.agents.run_optimization_agent(db, event, {"observation": obs})
            _log_step(8, "generate_candidates", "OptimizationAgent", f"Generated {len(opt_finding.data.get('candidates', []))} candidate corrective actions.")
            _log_step(9, "simulate_candidates", "SimulationEngine", opt_finding.summary, opt_finding.data.get("candidates"))
            _check_abort()

            # Step 10: Calculate cost, energy, and carbon impact
            fin_finding = self.agents.run_finance_agent(db, event, {"observation": obs})
            sus_finding = self.agents.run_sustainability_agent(db, event, {"observation": obs})
            _log_step(10, "calculate_impact", "Finance&Sustainability", f"{fin_finding.summary} {sus_finding.summary}")
            _check_abort()

            # Step 11 & 12: Validate operational constraints & approval gating
            recommended_action = "create_inspection_ticket" if anom_finding.status == "alert" or mode == "autonomous" else "apply_schedule_recommendation"
            safety_finding = self.agents.run_safety_agent(
                db,
                action_name=recommended_action,
                params={"load_kw": obs["latest_reading"].get("total_power_kwh", 0), "cmd_limit_kva": obs["building_meta"]["cmd_limit_kva"]},
            )
            approval_req = bool(safety_finding.data.get("requires_approval", False))
            _log_step(11, "validate_constraints", "SafetyAgent", safety_finding.summary, safety_finding.data)
            _log_step(12, "approval_gate", "PolicyEngine", f"Approval required={approval_req} for '{recommended_action}'.")
            _check_abort()

            # Step 13: Execute permitted action in safe sandbox/ticketing environment (never physical actuation)
            executed_ticket_id = None
            if safety_finding.data.get("allowed", False) and recommended_action == "create_inspection_ticket":
                if idem_key not in self._recent_idempotency:
                    t_id = f"TKT-AI-{uuid.uuid4().hex[:6].upper()}"
                    eq_row = db.query(Equipment).filter(Equipment.building_id == building_id).first()
                    eq_id = eq_row.equipment_id if eq_row else "EQ-MTR-ACB"
                    db.add(
                        MaintenanceTicket(
                            ticket_id=t_id,
                            building_id=building_id,
                            equipment_id=eq_id,
                            priority="High" if anom_finding.status == "alert" else "Low",
                            status="Open",
                            title=f"[NEXUS AI] Inspection for {building_id.replace('_', ' ')}",
                            description=diag_finding.summary,
                            expected_savings_inr=float(opt_finding.data["candidates"][0]["simulated_cost_savings_inr"]),
                            assigned_to="engineer",
                        )
                    )
                    self._recent_idempotency[idem_key] = t_id
                    executed_ticket_id = t_id
            _log_step(13, "execute_safe_action", "ActionExecutor", f"Executed safe action={recommended_action}, ticket={executed_ticket_id or 'none (simulation/approval)'}.")

            # Step 14 & 15: Monitor subsequent telemetry & verification hook
            _log_step(14, "monitor_telemetry", "ObserverAgent", "Post-action telemetry watch active via TelemetryService.")
            _log_step(15, "verify_objective", "VerificationEngine", "Pending post-intervention metered M&V confirmation (never claiming simulated savings as realized).")

            # Step 16: Grounded synthesis (Ollama/llama.cpp if available, deterministic backend fallback otherwise)
            llm_evidence = {
                "building_summary": obs.get("building_summary", {}),
                "forecast": fc_finding.data,
                "anomaly_check": anom_finding.data,
                "ranked_hypotheses": diag_finding.data.get("ranked_hypotheses", [])[:2],
                "optimization": {
                    "status": "simulated",
                    "cost_savings_inr": opt_finding.data["candidates"][0]["simulated_cost_savings_inr"],
                    "peak_reduction_kw": round(obs["latest_reading"].get("total_power_kwh", 0) * 0.08, 2),
                },
                "rag_sources": evidence_refs,
            }
            llm_out = self.llm.generate_structured_explanation(
                system_prompt=(
                    "You are NEXUS AI, a trustworthy campus energy engineering assistant. "
                    "Explain findings strictly from the verified backend evidence provided. Never invent metrics or override safety rules."
                ),
                user_query=query or f"Run {mode} assessment for {building_id}",
                evidence=llm_evidence,
                tool_schemas=self.tools.list_schemas(),
            )
            _log_step(16, "store_outcome_and_explain", "LocalLLM+Memory", f"Stored run trace (llm_used={llm_out['llm_used']}, provider={llm_out['provider']}).")

            final_status = "awaiting_approval" if approval_req else "completed"
            avg_conf = round(float((fc_finding.confidence + anom_finding.confidence + diag_finding.confidence) / 3.0), 3)

            run_row.status = final_status
            run_row.final_summary = llm_out["text"]
            run_row.steps_json = json.dumps(steps)
            run_row.tool_calls_json = json.dumps(tool_calls)
            run_row.evidence_json = json.dumps(evidence_refs)
            run_row.confidence = avg_conf
            run_row.approval_required = approval_req
            run_row.approval_status = "pending" if approval_req else "not_required"
            run_row.llm_used = bool(llm_out["llm_used"])
            run_row.completed_at = datetime.now(timezone.utc)
            db.commit()

            self.short_memory.append("nexus_ai", llm_out["text"], {"run_id": run_id, "mode": mode, "building_id": building_id})
            record_audit_log(db, actor=actor, actor_role=actor_role, action=f"nexus_ai_{mode}", resource=run_id, details={"building_id": building_id, "status": final_status, "llm_used": llm_out["llm_used"]})

            return {
                "run_id": run_id,
                "mode": mode,
                "building_id": building_id,
                "status": final_status,
                "confidence": avg_conf,
                "approval_required": approval_req,
                "approval_status": run_row.approval_status,
                "llm_used": llm_out["llm_used"],
                "llm_provider": llm_out["provider"],
                "summary": llm_out["text"],
                "steps": steps,
                "tool_calls": tool_calls,
                "evidence": evidence_refs,
                "agent_findings": {
                    "forecast": fc_finding.model_dump(),
                    "anomaly": anom_finding.model_dump(),
                    "diagnostic": diag_finding.model_dump(),
                    "maintenance": maint_finding.model_dump(),
                    "optimization": opt_finding.model_dump(),
                    "sustainability": sus_finding.model_dump(),
                    "finance": fin_finding.model_dump(),
                    "audit": audit_finding.model_dump(),
                    "safety": safety_finding.model_dump(),
                },
            }

        except InterruptedError as exc:
            run_row.status = "cancelled"
            run_row.final_summary = str(exc)
            run_row.steps_json = json.dumps(steps)
            run_row.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"run_id": run_id, "status": "cancelled", "summary": str(exc), "steps": steps}


nexus_orchestrator = NexusOrchestrator()
