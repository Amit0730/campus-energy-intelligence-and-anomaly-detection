"""SQLAlchemy ORM Models for CAMPUS NEXUS Operational Persistence."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(128), unique=True)
    full_name: Mapped[str] = mapped_column(String(128))
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(32), default="Viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Building(Base):
    __tablename__ = "buildings"

    building_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    building_type: Mapped[str] = mapped_column(String(64))
    zone_label: Mapped[str] = mapped_column(String(128))
    meter_id: Mapped[str] = mapped_column(String(64), unique=True)
    commissioning_year: Mapped[int] = mapped_column(Integer)
    area_sqm: Mapped[float] = mapped_column(Float)
    connected_load_kw: Mapped[float] = mapped_column(Float)
    chiller_tons: Mapped[float] = mapped_column(Float)
    rooftop_solar_kwp: Mapped[float] = mapped_column(Float)
    cmd_limit_kva: Mapped[float] = mapped_column(Float)
    ecbc_target_eui: Mapped[float] = mapped_column(Float)
    tariff_category: Mapped[str] = mapped_column(String(64))
    primary_hours: Mapped[str] = mapped_column(String(32))
    twin_x: Mapped[float] = mapped_column(Float, default=0.0)
    twin_z: Mapped[float] = mapped_column(Float, default=0.0)
    twin_floors: Mapped[int] = mapped_column(Integer, default=3)
    is_conceptual_twin: Mapped[bool] = mapped_column(Boolean, default=True)


class Equipment(Base):
    __tablename__ = "equipment"

    equipment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    building_id: Mapped[str] = mapped_column(String(64), ForeignKey("buildings.building_id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(64))
    rated_kw: Mapped[float] = mapped_column(Float)
    health_score: Mapped[float] = mapped_column(Float, default=95.0)
    degradation_rate: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="Healthy")
    parent_equipment_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_serviced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TelemetryLive(Base):
    __tablename__ = "telemetry_live"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(96), unique=True, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    building_id: Mapped[str] = mapped_column(String(64), index=True)
    meter_id: Mapped[str] = mapped_column(String(64))
    data_source: Mapped[str] = mapped_column(String(32), default="simulated_iot")
    schema_version: Mapped[str] = mapped_column(String(16), default="1.0")
    total_power_kwh: Mapped[float] = mapped_column(Float)
    active_power_kw: Mapped[float] = mapped_column(Float)
    voltage_v: Mapped[float] = mapped_column(Float)
    current_a: Mapped[float] = mapped_column(Float)
    power_factor: Mapped[float] = mapped_column(Float)
    solar_generation_kwh: Mapped[float] = mapped_column(Float)
    hvac_power_kwh: Mapped[float] = mapped_column(Float)
    lighting_power_kwh: Mapped[float] = mapped_column(Float)
    equipment_power_kwh: Mapped[float] = mapped_column(Float)
    temperature_c: Mapped[float] = mapped_column(Float)
    humidity_pct: Mapped[float] = mapped_column(Float)
    occupancy_rate: Mapped[float] = mapped_column(Float)
    battery_soc_pct: Mapped[float] = mapped_column(Float, default=55.0)
    quality_status: Mapped[str] = mapped_column(String(32), default="VALID")


class Incident(Base):
    __tablename__ = "incidents"

    incident_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dedup_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    building_id: Mapped[str] = mapped_column(String(64), index=True)
    equipment_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    state: Mapped[str] = mapped_column(String(32), default="Detected", index=True)
    severity: Mapped[str] = mapped_column(String(16), default="Medium")
    confidence: Mapped[float] = mapped_column(Float, default=0.75)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    reopen_count: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(200))
    root_cause_hypotheses_json: Mapped[str] = mapped_column(Text, default="[]")
    supporting_evidence_json: Mapped[str] = mapped_column(Text, default="{}")
    estimated_energy_loss_kwh: Mapped[float] = mapped_column(Float, default=0.0)
    financial_impact_inr: Mapped[float] = mapped_column(Float, default=0.0)
    recommended_action: Mapped[str] = mapped_column(Text, default="")
    assigned_operator: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    resolution_notes: Mapped[str] = mapped_column(Text, default="")
    verification_json: Mapped[str] = mapped_column(Text, default="{}")
    human_feedback: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source_dataset: Mapped[str] = mapped_column(String(32), default="synthetic_iot")


class MaintenanceTicket(Base):
    __tablename__ = "maintenance_tickets"

    ticket_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[Optional[str]] = mapped_column(String(64), ForeignKey("incidents.incident_id"), nullable=True)
    building_id: Mapped[str] = mapped_column(String(64), index=True)
    equipment_id: Mapped[str] = mapped_column(String(64), index=True)
    priority: Mapped[str] = mapped_column(String(16), default="Medium")
    status: Mapped[str] = mapped_column(String(32), default="Open")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    estimated_cost_inr: Mapped[float] = mapped_column(Float, default=0.0)
    expected_savings_inr: Mapped[float] = mapped_column(Float, default=0.0)
    assigned_to: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AgentRun(Base):
    __tablename__ = "agent_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    mode: Mapped[str] = mapped_column(String(32), index=True)
    trigger_event: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="running")
    building_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    query_text: Mapped[str] = mapped_column(Text, default="")
    final_summary: Mapped[str] = mapped_column(Text, default="")
    steps_json: Mapped[str] = mapped_column(Text, default="[]")
    tool_calls_json: Mapped[str] = mapped_column(Text, default="[]")
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="not_required")
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    llm_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor: Mapped[str] = mapped_column(String(64))
    actor_role: Mapped[str] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(128), index=True)
    resource: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="success")
    details_json: Mapped[str] = mapped_column(Text, default="{}")


class ModelRegistryEntry(Base):
    __tablename__ = "model_registry"

    model_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    family: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[str] = mapped_column(String(32))
    stage: Mapped[str] = mapped_column(String(32), default="candidate")
    dataset_version: Mapped[str] = mapped_column(String(64))
    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    config_json: Mapped[str] = mapped_column(Text, default="{}")
    artifact_path: Mapped[str] = mapped_column(String(256))
    promoted_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OptimizationSchedule(Base):
    __tablename__ = "optimization_schedules"

    schedule_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    objective: Mapped[str] = mapped_column(String(64))
    horizon_hours: Mapped[int] = mapped_column(Integer, default=24)
    status: Mapped[str] = mapped_column(String(32))
    solver: Mapped[str] = mapped_column(String(64))
    cost_before_inr: Mapped[float] = mapped_column(Float)
    cost_after_inr: Mapped[float] = mapped_column(Float)
    peak_before_kw: Mapped[float] = mapped_column(Float)
    peak_after_kw: Mapped[float] = mapped_column(Float)
    carbon_reduction_kg: Mapped[float] = mapped_column(Float)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    schedule_json: Mapped[str] = mapped_column(Text)
    constraints_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationExperiment(Base):
    __tablename__ = "simulation_experiments"

    experiment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scenario_type: Mapped[str] = mapped_column(String(64), index=True)
    building_id: Mapped[str] = mapped_column(String(64))
    seed: Mapped[int] = mapped_column(Integer, default=42)
    parameters_json: Mapped[str] = mapped_column(Text)
    baseline_json: Mapped[str] = mapped_column(Text)
    unoptimized_json: Mapped[str] = mapped_column(Text)
    optimized_json: Mapped[str] = mapped_column(Text)
    agent_summary_json: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(64), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavingsVerificationRecord(Base):
    __tablename__ = "savings_verifications"

    verification_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    intervention_name: Mapped[str] = mapped_column(String(128))
    building_id: Mapped[str] = mapped_column(String(64))
    savings_category: Mapped[str] = mapped_column(String(32))  # predicted | estimated | simulated | verified_metered
    baseline_model: Mapped[str] = mapped_column(String(64))
    baseline_kwh: Mapped[float] = mapped_column(Float)
    observed_kwh: Mapped[float] = mapped_column(Float)
    savings_kwh: Mapped[float] = mapped_column(Float)
    savings_inr: Mapped[float] = mapped_column(Float)
    uncertainty_pct: Mapped[float] = mapped_column(Float)
    evaluation_period: Mapped[str] = mapped_column(String(64))
    limitations: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SystemState(Base):
    __tablename__ = "system_state"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
