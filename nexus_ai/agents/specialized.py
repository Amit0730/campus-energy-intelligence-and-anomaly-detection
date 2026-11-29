"""Nine Specialized Agents Coordinated via Structured Schemas by NEXUS AI Orchestrator."""

from typing import Any, Dict, List
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db_models import Equipment
from nexus_ai.core.policies import PolicyEnforcementEngine
from nexus_ai.tools.registry import ToolRegistry


class AgentEvent(BaseModel):
    event_id: str
    building_id: str
    mode: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class AgentFinding(BaseModel):
    agent_name: str
    status: str
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str
    data: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)


class SpecializedAgentSuite:
    """Deterministic Python multi-agent specialists sharing one ToolRegistry & LocalLLM."""

    def __init__(self, tools: ToolRegistry, policy: PolicyEnforcementEngine):
        self.tools = tools
        self.policy = policy

    def run_forecast_agent(self, db: Session, event: AgentEvent) -> AgentFinding:
        res = self.tools.execute("run_forecast_and_anomaly", db, building_id=event.building_id)
        fc = res["forecast"]
        return AgentFinding(
            agent_name="ForecastAgent",
            status="ok",
            confidence=0.88,
            summary=f"24h demand forecast={fc.get('total_kwh')} kWh (peak {fc.get('peak_kw')} kW) using {fc.get('model')}.",
            data=fc,
        )

    def run_anomaly_agent(self, db: Session, event: AgentEvent) -> AgentFinding:
        res = self.tools.execute("run_forecast_and_anomaly", db, building_id=event.building_id)
        ac = res["anomaly_check"]
        is_anom = ac.get("status") != "Normal"
        return AgentFinding(
            agent_name="AnomalyAgent",
            status="alert" if is_anom else "normal",
            confidence=min(0.96, max(0.55, float(ac.get("score", 0.5)))),
            summary=f"Sentinel status={ac.get('status')} (score={ac.get('score')}, z={ac.get('residual_zscore')}).",
            data=ac,
        )

    def run_diagnostic_agent(self, db: Session, event: AgentEvent, context: Dict[str, Any]) -> AgentFinding:
        diag = self.tools.execute("diagnose_root_causes", db, building_id=event.building_id, **context)
        top = diag["ranked_hypotheses"][0]
        return AgentFinding(
            agent_name="DiagnosticAgent",
            status="diagnosed",
            confidence=float(top["confidence"]),
            summary=f"Top hypothesis: {top['cause']} ({top['confidence']:.0%}).",
            data=diag,
            warnings=[diag["causal_caveat"]],
        )

    def run_maintenance_agent(self, db: Session, event: AgentEvent) -> AgentFinding:
        eqs = db.query(Equipment).filter(Equipment.building_id == event.building_id).all()
        lowest = min(eqs, key=lambda e: e.health_score, default=None)
        needs_attn = [e.equipment_id for e in eqs if e.health_score < 88.0]
        return AgentFinding(
            agent_name="MaintenanceAgent",
            status="inspection_recommended" if needs_attn else "healthy",
            confidence=0.85,
            summary=(
                f"Lowest asset health: {lowest.name} ({lowest.health_score:.1f}/100)."
                if lowest
                else "No equipment records found."
            ),
            data={"flagged_equipment": needs_attn, "lowest_health": lowest.health_score if lowest else 100.0},
        )

    def run_optimization_agent(self, db: Session, event: AgentEvent, context: Dict[str, Any]) -> AgentFinding:
        sim = self.tools.execute("simulate_corrective_action", db, building_id=event.building_id, **context)
        best = max(sim["candidates"], key=lambda c: c["simulated_cost_savings_inr"])
        return AgentFinding(
            agent_name="OptimizationAgent",
            status="plan_generated",
            confidence=0.82,
            summary=f"Top candidate '{best['action']}': simulated savings {best['simulated_cost_savings_inr']} INR/24h.",
            data=sim,
        )

    def run_sustainability_agent(self, db: Session, event: AgentEvent, context: Dict[str, Any]) -> AgentFinding:
        impact = self.tools.execute("evaluate_financial_carbon_impact", db, building_id=event.building_id, **context)
        return AgentFinding(
            agent_name="SustainabilityAgent",
            status="ok",
            confidence=0.90,
            summary=f"Estimated excess CO2 exposure={impact['estimated_co2_kg']} kg CO2.",
            data={"estimated_co2_kg": impact["estimated_co2_kg"]},
        )

    def run_finance_agent(self, db: Session, event: AgentEvent, context: Dict[str, Any]) -> AgentFinding:
        impact = self.tools.execute("evaluate_financial_carbon_impact", db, building_id=event.building_id, **context)
        return AgentFinding(
            agent_name="FinanceAgent",
            status="ok",
            confidence=0.90,
            summary=f"Estimated ToU financial exposure={impact['estimated_cost_impact_inr']} INR.",
            data=impact,
        )

    def run_audit_agent(self, db: Session, event: AgentEvent, context: Dict[str, Any]) -> AgentFinding:
        dq = self.tools.execute("check_data_quality", db, building_id=event.building_id, **context)
        return AgentFinding(
            agent_name="AuditAgent",
            status="ok" if not dq["issues"] else "warning",
            confidence=0.95,
            summary=f"Data quality={dq['quality_status']} (source={dq['data_source']}, issues={len(dq['issues'])}).",
            data=dq,
            warnings=dq["issues"],
        )

    def run_safety_agent(self, db: Session, action_name: str, params: Dict[str, Any]) -> AgentFinding:
        decision = self.policy.evaluate_action(db, action_name=action_name, parameters=params, human_approved=False)
        return AgentFinding(
            agent_name="SafetyAgent",
            status="approved" if decision.allowed else ("awaiting_approval" if decision.requires_approval else "blocked"),
            confidence=1.0,
            summary=decision.reason,
            data={
                "allowed": decision.allowed,
                "requires_approval": decision.requires_approval,
                "violated_constraints": decision.violated_constraints,
            },
            warnings=decision.violated_constraints,
        )
