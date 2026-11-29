"""Real-Time Telemetry, Virtual IoT & Device Registry Endpoints (/api/v1/telemetry)."""

from datetime import datetime, timezone
from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import Building, TelemetryLive, User
from backend.schemas import TelemetryIngestRequest
from backend.security import record_audit_log, require_roles
from telemetry.adapters import list_supported_adapters
from telemetry.service import telemetry_service

router = APIRouter(prefix="/telemetry", tags=["Real-Time Telemetry & IoT"])


class StreamControlRequest(BaseModel):
    mode: Literal["simulated_iot", "replay_historical"] = "simulated_iot"
    simulation_speed: float = Field(default=1.0, ge=0.25, le=60.0)
    fault_building_id: Optional[str] = None
    fault_type: Optional[Literal["hvac_runaway", "phase_sag", "lighting_creep"]] = None


class DeviceRegisterRequest(BaseModel):
    meter_id: str = Field(min_length=3, max_length=64)
    building_id: str = Field(min_length=3, max_length=64)
    protocol: Literal["mqtt", "modbus_tcp", "bacnet_ip", "smart_meter_rest"] = "mqtt"


@router.get("/live")
def get_live_telemetry(
    building_id: Optional[str] = Query(default=None),
    limit: int = Query(default=40, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(TelemetryLive)
    if building_id and building_id != "all":
        q = q.filter(TelemetryLive.building_id == building_id)
    rows = q.order_by(TelemetryLive.id.desc()).limit(limit).all()
    return {
        "stats": telemetry_service.stats,
        "stream_mode": telemetry_service.meters.mode,
        "simulation_speed": telemetry_service.meters.simulation_speed,
        "count": len(rows),
        "readings": [
            {
                "event_id": r.event_id,
                "timestamp": r.timestamp.isoformat(),
                "building_id": r.building_id,
                "meter_id": r.meter_id,
                "data_source": r.data_source,
                "schema_version": r.schema_version,
                "total_power_kwh": r.total_power_kwh,
                "active_power_kw": r.active_power_kw,
                "voltage_v": r.voltage_v,
                "current_a": r.current_a,
                "power_factor": r.power_factor,
                "solar_generation_kwh": r.solar_generation_kwh,
                "hvac_power_kwh": r.hvac_power_kwh,
                "lighting_power_kwh": r.lighting_power_kwh,
                "equipment_power_kwh": r.equipment_power_kwh,
                "temperature_c": r.temperature_c,
                "humidity_pct": r.humidity_pct,
                "occupancy_rate": r.occupancy_rate,
                "battery_soc_pct": r.battery_soc_pct,
                "quality_status": r.quality_status,
            }
            for r in rows
        ],
    }


@router.post("/ingest")
async def ingest_telemetry(
    payload: TelemetryIngestRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Maintenance Engineer"])),
    db: Session = Depends(get_db),
):
    b = db.query(Building).filter(Building.building_id == payload.building_id).first()
    if not b:
        raise HTTPException(status_code=404, detail=f"Unknown building_id '{payload.building_id}'.")
    raw = payload.model_dump()
    raw["meter_id"] = b.meter_id
    raw["timestamp"] = (payload.timestamp or datetime.now(timezone.utc)).isoformat()
    res = await telemetry_service.ingest_packet(raw)
    if res["status"] == "rejected":
        raise HTTPException(status_code=422, detail={"message": "Telemetry validation failed", "errors": res["errors"]})
    record_audit_log(db, actor=user.username, actor_role=user.role, action="telemetry_ingest", resource=payload.building_id, details=res)
    return res


@router.post("/tick")
async def trigger_telemetry_tick(
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Researcher"])),
    db: Session = Depends(get_db),
):
    result = await telemetry_service.emit_tick(use_mqtt=False)
    record_audit_log(db, actor=user.username, actor_role=user.role, action="telemetry_manual_tick", resource="virtual_meters", details=result)
    return result


@router.post("/control")
def configure_stream(
    payload: StreamControlRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator"])),
    db: Session = Depends(get_db),
):
    telemetry_service.meters.mode = payload.mode
    telemetry_service.meters.simulation_speed = payload.simulation_speed
    if payload.fault_building_id and payload.fault_type:
        telemetry_service.meters.set_fault_injection(payload.fault_building_id, payload.fault_type)
    else:
        telemetry_service.meters.clear_fault_injection()
    record_audit_log(db, actor=user.username, actor_role=user.role, action="telemetry_control", resource="virtual_meters", details=payload.model_dump())
    return {"mode": telemetry_service.meters.mode, "simulation_speed": telemetry_service.meters.simulation_speed, "fault_active": bool(payload.fault_building_id and payload.fault_type)}


@router.get("/devices")
def list_devices():
    if not telemetry_service._registered_devices:
        telemetry_service._init_device_registry()
    return {"devices": list(telemetry_service._registered_devices.values()), "adapters": list_supported_adapters()}


@router.post("/devices/register")
def register_device(
    payload: DeviceRegisterRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator"])),
    db: Session = Depends(get_db),
):
    device = telemetry_service.register_device(payload.meter_id, payload.building_id, payload.protocol)
    record_audit_log(db, actor=user.username, actor_role=user.role, action="device_register", resource=payload.meter_id, details=device)
    return device
