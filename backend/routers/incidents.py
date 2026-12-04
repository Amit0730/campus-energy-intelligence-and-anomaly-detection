"""Incident Lifecycle (9-State FSM + Reopen) & Predictive Maintenance Ticket Endpoints."""

from datetime import datetime, timezone
import json
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import Incident, MaintenanceTicket, User
from backend.schemas import IncidentTransitionRequest
from backend.security import record_audit_log, require_roles
from backend.ws_hub import ws_hub

router = APIRouter(tags=["Incidents & Predictive Maintenance"])

INCIDENT_STATES = (
    "Detected",
    "Investigating",
    "Diagnosed",
    "Awaiting Approval",
    "Scheduled",
    "In Progress",
    "Resolved",
    "Verified",
    "Closed",
)

ALLOWED_TRANSITIONS = {
    "Detected": {"Investigating", "Diagnosed", "Closed"},
    "Investigating": {"Diagnosed", "Awaiting Approval", "Resolved", "Closed"},
    "Diagnosed": {"Awaiting Approval", "Scheduled", "In Progress", "Resolved"},
    "Awaiting Approval": {"Scheduled", "Investigating", "Closed"},
    "Scheduled": {"In Progress", "Investigating"},
    "In Progress": {"Resolved", "Investigating"},
    "Resolved": {"Verified", "Investigating"},
    "Verified": {"Closed", "Investigating"},
    "Closed": {"Investigating"},  # Supports reopening when anomalies recur!
}


class TicketUpdateRequest(BaseModel):
    status: str
    assigned_to: Optional[str] = None
    notes: Optional[str] = None


@router.get("/incidents")
def list_incidents(
    building_id: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    source_dataset: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=300),
    db: Session = Depends(get_db),
):
    q = db.query(Incident)
    if source_dataset:
        q = q.filter(Incident.source_dataset == source_dataset)
    if building_id and building_id != "all":
        q = q.filter(Incident.building_id == building_id)
    if state and state != "all":
        q = q.filter(Incident.state == state)
    if severity and severity != "all":
        q = q.filter(Incident.severity == severity)
    rows = q.order_by(Incident.detected_at.desc()).limit(limit).all()
    return {
        "states": INCIDENT_STATES,
        "count": len(rows),
        "incidents": [
            {
                "incident_id": r.incident_id,
                "building_id": r.building_id,
                "equipment_id": r.equipment_id,
                "state": r.state,
                "severity": r.severity,
                "confidence": r.confidence,
                "detected_at": r.detected_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
                "reopen_count": r.reopen_count,
                "title": r.title,
                "root_cause_hypotheses": json.loads(r.root_cause_hypotheses_json or "[]"),
                "supporting_evidence": json.loads(r.supporting_evidence_json or "{}"),
                "estimated_energy_loss_kwh": r.estimated_energy_loss_kwh,
                "financial_impact_inr": r.financial_impact_inr,
                "recommended_action": r.recommended_action,
                "assigned_operator": r.assigned_operator,
                "resolution_notes": r.resolution_notes,
                "human_feedback": r.human_feedback,
                "source_dataset": r.source_dataset,
            }
            for r in rows
        ],
    }


@router.post("/incidents/{incident_id}/transition")
async def transition_incident(
    incident_id: str,
    payload: IncidentTransitionRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Maintenance Engineer"])),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.incident_id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found.")

    allowed = ALLOWED_TRANSITIONS.get(inc.state, set())
    if payload.target_state != inc.state and payload.target_state not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid state transition '{inc.state}' -> '{payload.target_state}'. Allowed: {sorted(allowed)}",
        )

    if inc.state in ("Resolved", "Verified", "Closed") and payload.target_state == "Investigating":
        inc.reopen_count += 1

    inc.state = payload.target_state
    if payload.notes:
        inc.resolution_notes = payload.notes
    if payload.assigned_operator:
        inc.assigned_operator = payload.assigned_operator
    if payload.human_feedback:
        inc.human_feedback = payload.human_feedback

    # Auto-create non-duplicate maintenance ticket when Diagnosed or Scheduled
    created_ticket = None
    if payload.target_state in ("Diagnosed", "Scheduled") and inc.equipment_id:
        existing_tk = db.query(MaintenanceTicket).filter(MaintenanceTicket.incident_id == inc.incident_id).first()
        if not existing_tk:
            t_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"
            tk = MaintenanceTicket(
                ticket_id=t_id,
                incident_id=inc.incident_id,
                building_id=inc.building_id,
                equipment_id=inc.equipment_id,
                priority="Critical" if inc.severity == "Critical" else ("High" if inc.severity == "High" else "Medium"),
                status="Open",
                title=f"Maintenance: {inc.title[:120]}",
                description=inc.recommended_action or inc.title,
                estimated_cost_inr=round(inc.financial_impact_inr * 0.25, 2),
                expected_savings_inr=round(inc.financial_impact_inr, 2),
                assigned_to=payload.assigned_operator or "engineer",
            )
            db.add(tk)
            created_ticket = t_id

    db.commit()
    record_audit_log(
        db,
        actor=user.username,
        actor_role=user.role,
        action="incident_transition",
        resource=incident_id,
        details={"new_state": inc.state, "reopen_count": inc.reopen_count, "ticket": created_ticket},
    )
    await ws_hub.broadcast("incidents", "incident_updated", {"incident_id": incident_id, "state": inc.state, "reopen_count": inc.reopen_count})
    return {"incident_id": inc.incident_id, "state": inc.state, "reopen_count": inc.reopen_count, "created_ticket": created_ticket}


@router.get("/maintenance/tickets")
def list_tickets(status: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(MaintenanceTicket)
    if status and status != "all":
        q = q.filter(MaintenanceTicket.status == status)
    rows = q.order_by(MaintenanceTicket.created_at.desc()).all()
    return {
        "count": len(rows),
        "tickets": [
            {
                "ticket_id": r.ticket_id,
                "incident_id": r.incident_id,
                "building_id": r.building_id,
                "equipment_id": r.equipment_id,
                "priority": r.priority,
                "status": r.status,
                "title": r.title,
                "description": r.description,
                "estimated_cost_inr": r.estimated_cost_inr,
                "expected_savings_inr": r.expected_savings_inr,
                "assigned_to": r.assigned_to,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.patch("/maintenance/tickets/{ticket_id}")
def update_ticket(
    ticket_id: str,
    payload: TicketUpdateRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Maintenance Engineer"])),
    db: Session = Depends(get_db),
):
    tk = db.query(MaintenanceTicket).filter(MaintenanceTicket.ticket_id == ticket_id).first()
    if not tk:
        raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")
    tk.status = payload.status
    if payload.assigned_to:
        tk.assigned_to = payload.assigned_to
    if payload.notes:
        tk.description = f"{tk.description}\n[{user.username}]: {payload.notes}"
    db.commit()
    record_audit_log(db, actor=user.username, actor_role=user.role, action="ticket_update", resource=ticket_id, details={"status": tk.status})
    return {"ticket_id": tk.ticket_id, "status": tk.status, "assigned_to": tk.assigned_to}
