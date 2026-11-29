"""NEXUS AI Agent Orchestration, Approval, Cancellation & RAG Endpoints (/api/v1/agent)."""

from datetime import datetime, timezone
import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import AgentRun, User
from backend.schemas import AgentApprovalRequest, AgentRunRequest
from backend.security import record_audit_log, require_roles, sanitize_prompt_input
from backend.ws_hub import ws_hub
from nexus_ai.core.orchestrator import nexus_orchestrator

router = APIRouter(prefix="/agent", tags=["NEXUS AI Autonomous Agent"])


@router.get("/status")
def agent_status(db: Session = Depends(get_db)):
    llm_info = nexus_orchestrator.llm.status()
    recent_count = db.query(AgentRun).count()
    pending_approvals = db.query(AgentRun).filter(AgentRun.approval_status == "pending").count()
    return {
        "llm": llm_info,
        "allowlisted_tools": [t["function"]["name"] for t in nexus_orchestrator.tools.list_schemas()],
        "total_runs": recent_count,
        "pending_approvals": pending_approvals,
        "short_term_memory_items": len(nexus_orchestrator.short_memory.recent(100)),
    }


@router.post("/run")
async def run_nexus_ai(
    payload: AgentRunRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Maintenance Engineer", "Researcher"])),
    db: Session = Depends(get_db),
):
    safe_query = sanitize_prompt_input(payload.query)
    try:
        result = nexus_orchestrator.execute_cycle(
            db=db,
            mode=payload.mode,
            building_id=payload.building_id or "Academic_Block_1",
            query=safe_query,
            actor=user.username,
            actor_role=user.role,
            parameters=payload.parameters,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=423, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await ws_hub.broadcast("agent", "agent_run_completed", {"run_id": result["run_id"], "mode": payload.mode, "status": result["status"], "building_id": payload.building_id})
    return result


@router.get("/runs")
def list_agent_runs(
    limit: int = Query(default=25, ge=1, le=200),
    mode: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(AgentRun)
    if mode:
        q = q.filter(AgentRun.mode == mode)
    rows = q.order_by(AgentRun.created_at.desc()).limit(limit).all()
    return {
        "runs": [
            {
                "run_id": r.run_id,
                "mode": r.mode,
                "building_id": r.building_id,
                "status": r.status,
                "query": r.query_text,
                "summary": r.final_summary,
                "confidence": r.confidence,
                "approval_required": r.approval_required,
                "approval_status": r.approval_status,
                "approved_by": r.approved_by,
                "llm_used": r.llm_used,
                "steps": json.loads(r.steps_json or "[]"),
                "evidence": json.loads(r.evidence_json or "[]"),
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/runs/{run_id}/approve")
async def approve_agent_run(
    run_id: str,
    payload: AgentApprovalRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator"])),
    db: Session = Depends(get_db),
):
    row = db.query(AgentRun).filter(AgentRun.run_id == run_id).first()
    if not row:
        raise HTTPException(status_code=404, detail=f"Agent run '{run_id}' not found.")
    row.approval_status = payload.decision
    row.approved_by = user.username
    if payload.decision == "approved" and row.status == "awaiting_approval":
        row.status = "completed"
        row.completed_at = datetime.now(timezone.utc)
    elif payload.decision == "rejected":
        row.status = "rejected"
        row.completed_at = datetime.now(timezone.utc)
    db.commit()
    record_audit_log(db, actor=user.username, actor_role=user.role, action=f"agent_approval_{payload.decision}", resource=run_id, details={"notes": payload.notes})
    await ws_hub.broadcast("agent", "agent_approval", {"run_id": run_id, "decision": payload.decision, "by": user.username})
    return {"run_id": run_id, "approval_status": row.approval_status, "status": row.status, "approved_by": row.approved_by}


@router.post("/runs/{run_id}/cancel")
async def cancel_agent_run(
    run_id: str,
    user: User = Depends(require_roles(["Administrator", "Energy Operator"])),
    db: Session = Depends(get_db),
):
    ok = nexus_orchestrator.cancel_run(db, run_id=run_id, actor=user.username, role=user.role)
    await ws_hub.broadcast("agent", "agent_cancelled", {"run_id": run_id, "cancelled": ok})
    return {"run_id": run_id, "cancelled": ok}


@router.get("/rag/search")
def rag_search(query: str = Query(min_length=2, max_length=500), top_k: int = Query(default=5, ge=1, le=15)):
    safe_q = sanitize_prompt_input(query, max_length=500)
    hits = nexus_orchestrator.tools.rag.retrieve(safe_q, top_k=top_k)
    return {"query": safe_q, "results": hits}
