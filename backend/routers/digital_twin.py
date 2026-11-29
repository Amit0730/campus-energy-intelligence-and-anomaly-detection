"""3D Digital Twin Endpoints (/api/v1/digital-twin)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from digital_twin.twin_service import get_digital_twin_snapshot

router = APIRouter(prefix="/digital-twin", tags=["Campus 3D Digital Twin"])


@router.get("/snapshot")
def twin_snapshot(
    mode: str = Query(default="live", pattern="^(live|replay)$"),
    playback_offset_hours: int = Query(default=0, ge=0, le=167),
    db: Session = Depends(get_db),
):
    return get_digital_twin_snapshot(db, mode=mode, playback_offset_hours=playback_offset_hours)
