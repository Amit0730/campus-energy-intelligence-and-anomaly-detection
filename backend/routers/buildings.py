"""Buildings & Equipment Asset Endpoints (/api/v1/buildings, /api/v1/equipment)."""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import Building, Equipment, User
from backend.schemas import BuildingOut, EquipmentOut
from backend.security import record_audit_log, require_roles

router = APIRouter(tags=["Buildings & Equipment"])


@router.get("/buildings", response_model=List[BuildingOut])
def list_buildings(
    building_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Building)
    if building_type:
        q = q.filter(Building.building_type == building_type)
    return q.order_by(Building.building_id.asc()).all()


@router.get("/buildings/{building_id}", response_model=BuildingOut)
def get_building(building_id: str, db: Session = Depends(get_db)):
    b = db.query(Building).filter(Building.building_id == building_id).first()
    if not b:
        raise HTTPException(status_code=404, detail=f"Building '{building_id}' not found.")
    return b


@router.get("/equipment", response_model=List[EquipmentOut])
def list_equipment(
    building_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Equipment)
    if building_id:
        q = q.filter(Equipment.building_id == building_id)
    if category:
        q = q.filter(Equipment.category == category)
    return q.order_by(Equipment.building_id.asc(), Equipment.equipment_id.asc()).all()


@router.post("/equipment/{equipment_id}/service", response_model=EquipmentOut)
def record_equipment_service(
    equipment_id: str,
    user: User = Depends(require_roles(["Administrator", "Maintenance Engineer", "Energy Operator"])),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.equipment_id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail=f"Equipment '{equipment_id}' not found.")
    eq.health_score = min(99.0, max(eq.health_score, 95.0))
    eq.degradation_rate = 0.02
    eq.status = "Healthy"
    eq.last_serviced_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(eq)
    record_audit_log(db, actor=user.username, actor_role=user.role, action="equipment_service", resource=equipment_id)
    return eq
