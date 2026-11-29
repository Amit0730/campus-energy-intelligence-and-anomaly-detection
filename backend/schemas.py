"""Typed Pydantic Schemas for CAMPUS NEXUS Versioned REST API (/api/v1)."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str
    full_name: str
    expires_in_minutes: int


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: str = Field(min_length=5, max_length=128)
    full_name: str = Field(min_length=2, max_length=128)
    password: str = Field(min_length=6, max_length=128)
    role: Literal["Administrator", "Energy Operator", "Maintenance Engineer", "Researcher", "Viewer"]


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class BuildingOut(BaseModel):
    building_id: str
    name: str
    building_type: str
    zone_label: str
    meter_id: str
    commissioning_year: int
    area_sqm: float
    connected_load_kw: float
    chiller_tons: float
    rooftop_solar_kwp: float
    cmd_limit_kva: float
    ecbc_target_eui: float
    tariff_category: str
    primary_hours: str
    twin_x: float
    twin_z: float
    twin_floors: int
    is_conceptual_twin: bool


class EquipmentOut(BaseModel):
    equipment_id: str
    building_id: str
    name: str
    category: str
    rated_kw: float
    health_score: float
    degradation_rate: float
    status: str
    parent_equipment_id: Optional[str] = None
    last_serviced_at: Optional[datetime] = None


class TelemetryIngestRequest(BaseModel):
    building_id: str
    timestamp: Optional[datetime] = None
    total_power_kwh: float = Field(ge=0.0, le=50000.0)
    voltage_v: float = Field(default=415.0, ge=0.0, le=600.0)
    power_factor: float = Field(default=0.95, ge=0.1, le=1.0)
    solar_generation_kwh: float = Field(default=0.0, ge=0.0, le=20000.0)
    hvac_power_kwh: float = Field(default=0.0, ge=0.0, le=20000.0)
    lighting_power_kwh: float = Field(default=0.0, ge=0.0, le=10000.0)
    equipment_power_kwh: float = Field(default=0.0, ge=0.0, le=20000.0)
    temperature_c: float = Field(default=26.0, ge=-20.0, le=60.0)
    humidity_pct: float = Field(default=60.0, ge=0.0, le=100.0)
    occupancy_rate: float = Field(default=0.5, ge=0.0, le=1.0)
    battery_soc_pct: float = Field(default=55.0, ge=0.0, le=100.0)
    data_source: Literal["simulated_iot", "replay_historical", "authorized_meter"] = "simulated_iot"
    schema_version: str = "1.0"


class ForecastRequest(BaseModel):
    building_id: str = "Academic_Block_1"
    horizon_hours: Literal[1, 6, 24, 168] = 24
    protocol: Literal["rolling_1h", "midnight_day_ahead"] = "midnight_day_ahead"
    model_name: Optional[str] = None


class IncidentTransitionRequest(BaseModel):
    target_state: Literal[
        "Detected",
        "Investigating",
        "Diagnosed",
        "Awaiting Approval",
        "Scheduled",
        "In Progress",
        "Resolved",
        "Verified",
        "Closed",
    ]
    notes: str = Field(default="", max_length=2000)
    assigned_operator: Optional[str] = None
    human_feedback: Optional[Literal["Confirmed waste", "Scheduled activity", "Meter issue", "Expected load", "False positive"]] = None


class AgentRunRequest(BaseModel):
    mode: Literal[
        "observer",
        "investigation",
        "prediction",
        "simulation",
        "optimization",
        "autonomous",
        "learning",
    ] = "investigation"
    building_id: Optional[str] = "Academic_Block_1"
    query: str = Field(default="", max_length=2000)
    incident_id: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)


class AgentApprovalRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    notes: str = Field(default="", max_length=1000)


class OptimizationRequest(BaseModel):
    horizon_hours: int = Field(default=24, ge=6, le=168)
    objective: Literal["cost", "peak", "carbon", "multi_objective"] = "multi_objective"
    battery_capacity_kwh: float = Field(default=500.0, ge=50.0, le=5000.0)
    battery_max_power_kw: float = Field(default=150.0, ge=10.0, le=2000.0)
    min_soc_pct: float = Field(default=15.0, ge=5.0, le=50.0)
    max_soc_pct: float = Field(default=92.0, ge=50.0, le=100.0)
    initial_soc_pct: float = Field(default=50.0, ge=5.0, le=100.0)
    ev_demand_kwh: float = Field(default=180.0, ge=0.0, le=2000.0)
    solar_scale: float = Field(default=1.0, ge=0.0, le=3.0)
    grid_import_limit_kw: float = Field(default=1400.0, ge=50.0, le=5000.0)
    flexible_shift_pct: float = Field(default=0.18, ge=0.0, le=0.5)


class SimulationLabRequest(BaseModel):
    scenario_type: Literal[
        "extreme_heatwave",
        "cold_wave",
        "campus_festival",
        "examination_period",
        "solar_generation_failure",
        "grid_outage",
        "hvac_malfunction",
        "lighting_fault",
        "occupancy_surge",
        "transformer_limit",
        "tariff_change",
        "battery_failure",
        "meter_disconnection",
        "corrupted_telemetry",
    ]
    building_id: str = "Academic_Block_1"
    seed: int = Field(default=42, ge=0, le=999999)
    severity_multiplier: float = Field(default=1.0, ge=0.2, le=3.0)
    duration_hours: int = Field(default=24, ge=4, le=168)
    parameters: Dict[str, Any] = Field(default_factory=dict)


class EmergencyStopRequest(BaseModel):
    active: bool
    reason: str = Field(default="Manual operator emergency stop trigger", max_length=500)


class ReportGenerateRequest(BaseModel):
    report_type: Literal[
        "daily_intelligence",
        "weekly_monthly_consumption",
        "building_efficiency",
        "incident_investigation",
        "predictive_maintenance",
        "model_performance",
        "energy_optimization",
        "carbon_emissions",
        "financial_analysis",
        "simulation_experiment",
        "data_quality_drift",
        "system_reliability",
    ]
    format: Literal["pdf", "csv", "html"] = "html"
    building_id: Optional[str] = None
    experiment_id: Optional[str] = None
