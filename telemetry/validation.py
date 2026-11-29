"""Telemetry Timestamp Normalization, Schema Versioning, Validation, Deduplication & Gap Handling."""

from datetime import datetime, timezone
import hashlib
import math
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field, field_validator


SUPPORTED_SCHEMA_VERSIONS = {"1.0"}


class TelemetryPacket(BaseModel):
    schema_version: str = "1.0"
    building_id: str
    meter_id: str
    timestamp: datetime
    data_source: str = "simulated_iot"
    total_power_kwh: float = Field(ge=0.0, le=50000.0)
    active_power_kw: float = Field(ge=0.0, le=50000.0)
    voltage_v: float = Field(ge=0.0, le=600.0)
    current_a: float = Field(ge=0.0, le=10000.0)
    power_factor: float = Field(ge=0.1, le=1.0)
    solar_generation_kwh: float = Field(ge=0.0, le=20000.0)
    hvac_power_kwh: float = Field(ge=0.0, le=20000.0)
    lighting_power_kwh: float = Field(ge=0.0, le=10000.0)
    equipment_power_kwh: float = Field(ge=0.0, le=20000.0)
    temperature_c: float = Field(ge=-20.0, le=60.0)
    humidity_pct: float = Field(ge=0.0, le=100.0)
    occupancy_rate: float = Field(ge=0.0, le=1.0)
    battery_soc_pct: float = Field(default=55.0, ge=0.0, le=100.0)

    @field_validator("schema_version")
    @classmethod
    def check_schema(cls, v: str) -> str:
        if v not in SUPPORTED_SCHEMA_VERSIONS:
            raise ValueError(f"Unsupported telemetry schema_version '{v}'.")
        return v

    @field_validator("timestamp", mode="before")
    @classmethod
    def normalize_ts(cls, v: Any) -> datetime:
        if isinstance(v, datetime):
            dt = v
        else:
            dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    @field_validator(
        "total_power_kwh",
        "active_power_kw",
        "voltage_v",
        "current_a",
        "power_factor",
        "solar_generation_kwh",
        "hvac_power_kwh",
        "lighting_power_kwh",
        "equipment_power_kwh",
        "temperature_c",
        "humidity_pct",
        "occupancy_rate",
        "battery_soc_pct",
    )
    @classmethod
    def check_finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Telemetry numeric field must be finite.")
        return round(float(v), 4)


def compute_event_id(building_id: str, meter_id: str, timestamp: datetime) -> str:
    ts_iso = timestamp.astimezone(timezone.utc).isoformat()
    digest = hashlib.sha256(f"{building_id}|{meter_id}|{ts_iso}".encode("utf-8")).hexdigest()
    return f"evt_{digest[:24]}"


def validate_and_normalize_packet(
    raw: Dict[str, Any],
    last_valid_by_building: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Tuple[Optional[TelemetryPacket], str, List[str]]:
    """Validate incoming telemetry dict, handling missing non-critical fields cleanly."""
    warnings: List[str] = []
    payload = dict(raw)
    b_id = str(payload.get("building_id", ""))
    last = (last_valid_by_building or {}).get(b_id, {})

    # Handle missing non-critical telemetry fields via explicit imputation flag
    imputed = False
    for field_name, default_val in [
        ("voltage_v", 415.0),
        ("power_factor", 0.95),
        ("temperature_c", 25.0),
        ("humidity_pct", 60.0),
        ("occupancy_rate", 0.5),
        ("solar_generation_kwh", 0.0),
        ("battery_soc_pct", 55.0),
    ]:
        if payload.get(field_name) is None:
            payload[field_name] = last.get(field_name, default_val)
            imputed = True
            warnings.append(f"Imputed missing '{field_name}' from prior valid state or baseline.")

    if payload.get("active_power_kw") is None and payload.get("total_power_kwh") is not None:
        payload["active_power_kw"] = payload["total_power_kwh"]
    if payload.get("current_a") is None and payload.get("active_power_kw") is not None:
        v = max(float(payload.get("voltage_v", 415.0)), 100.0)
        pf = max(float(payload.get("power_factor", 0.95)), 0.3)
        payload["current_a"] = round((float(payload["active_power_kw"]) * 1000.0) / (1.73205 * v * pf), 2)

    sub_total = (
        float(payload.get("hvac_power_kwh") or 0.0)
        + float(payload.get("lighting_power_kwh") or 0.0)
        + float(payload.get("equipment_power_kwh") or 0.0)
    )
    if payload.get("total_power_kwh") is None and sub_total > 0:
        payload["total_power_kwh"] = sub_total
        imputed = True

    if float(payload.get("hvac_power_kwh") or 0.0) == 0.0 and float(payload.get("total_power_kwh") or 0.0) > 0:
        tot = float(payload["total_power_kwh"])
        payload.setdefault("hvac_power_kwh", round(tot * 0.45, 2))
        payload.setdefault("lighting_power_kwh", round(tot * 0.20, 2))
        payload.setdefault("equipment_power_kwh", round(tot * 0.35, 2))

    try:
        pkt = TelemetryPacket(**payload)
        quality = "IMPUTED_VALID" if imputed else "VALID"
        return pkt, quality, warnings
    except Exception as exc:
        return None, "INVALID", [str(exc)]
