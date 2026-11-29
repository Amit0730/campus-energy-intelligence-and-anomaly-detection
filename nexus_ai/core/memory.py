"""Short-Term Working Memory & Persistent Incident Memory for NEXUS AI."""

from collections import deque
from datetime import datetime, timezone
import json
from typing import Any, Deque, Dict, List
from sqlalchemy.orm import Session

from backend.db_models import Incident


class ShortTermMemory:
    """Bounded FIFO working memory of recent observations and tool outcomes per session."""

    def __init__(self, maxlen: int = 50):
        self._entries: Deque[Dict[str, Any]] = deque(maxlen=maxlen)

    def append(self, role: str, content: str, metadata: Dict[str, Any] | None = None) -> None:
        self._entries.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "role": role,
                "content": content,
                "metadata": metadata or {},
            }
        )

    def recent(self, limit: int = 10) -> List[Dict[str, Any]]:
        items = list(self._entries)
        return items[-limit:]


class PersistentIncidentMemory:
    """Queries and stores historical incidents and outcomes in SQLite/PostgreSQL."""

    def retrieve_similar_incidents(self, db: Session, building_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        rows = (
            db.query(Incident)
            .filter(Incident.building_id == building_id)
            .order_by(Incident.detected_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "incident_id": r.incident_id,
                "building_id": r.building_id,
                "state": r.state,
                "severity": r.severity,
                "title": r.title,
                "estimated_energy_loss_kwh": r.estimated_energy_loss_kwh,
                "recommended_action": r.recommended_action,
                "human_feedback": r.human_feedback,
                "resolution_notes": r.resolution_notes,
                "detected_at": r.detected_at.isoformat(),
            }
            for r in rows
        ]

    def store_outcome_note(self, db: Session, incident_id: str, outcome: Dict[str, Any]) -> None:
        inc = db.query(Incident).filter(Incident.incident_id == incident_id).first()
        if inc:
            inc.verification_json = json.dumps(outcome, default=str)
            db.commit()
