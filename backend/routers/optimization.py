"""Microgrid Optimization, Simulation Laboratory & Savings M&V Endpoints."""

import json
from typing import Literal, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import OptimizationSchedule, SavingsVerificationRecord, SimulationExperiment, User
from backend.schemas import OptimizationRequest, SimulationLabRequest
from backend.security import record_audit_log, require_roles
from backend.ws_hub import ws_hub
from nexus_ai.verification.mv_engine import compute_counterfactual_mv
from optimization.solver import solve_microgrid_milp
from simulation.laboratory import SCENARIO_CATALOG, run_simulation_experiment

router = APIRouter(tags=["Optimization, Simulation Lab & M&V"])


class MVRequest(BaseModel):
    building_id: str = "Academic_Block_1"
    intervention_name: str = "Night HVAC Setback & Load Shift"
    savings_category: Literal["predicted", "estimated", "simulated", "verified_metered"] = "simulated"
    simulated_reduction_pct: float = Field(default=8.0, ge=0.0, le=40.0)


@router.post("/optimization/microgrid")
async def run_microgrid_optimization(
    payload: OptimizationRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Researcher"])),
    db: Session = Depends(get_db),
):
    res = solve_microgrid_milp(**payload.model_dump())
    sched_id = f"OPT-{uuid.uuid4().hex[:10].upper()}"
    db.add(
        OptimizationSchedule(
            schedule_id=sched_id,
            objective=payload.objective,
            horizon_hours=payload.horizon_hours,
            status=res["status"],
            solver=res["solver"],
            cost_before_inr=float(res.get("cost_before_inr", 0.0)),
            cost_after_inr=float(res.get("cost_after_inr", 0.0)),
            peak_before_kw=float(res.get("peak_before_kw", 0.0)),
            peak_after_kw=float(res.get("peak_after_kw", 0.0)),
            carbon_reduction_kg=float(res.get("carbon_reduction_kg", 0.0)),
            verified=bool(res.get("verified", False)),
            schedule_json=json.dumps(res.get("schedule", [])),
            constraints_json=json.dumps(res.get("constraints_check", {"reason": res.get("reason", "")})),
        )
    )
    db.commit()
    record_audit_log(db, actor=user.username, actor_role=user.role, action="microgrid_optimize", resource=sched_id, details={"status": res["status"], "verified": res.get("verified")})
    await ws_hub.broadcast("optimization", "schedule_computed", {"schedule_id": sched_id, "status": res["status"], "cost_savings_inr": res.get("cost_savings_inr", 0.0)})
    return {"schedule_id": sched_id, **res}


@router.get("/optimization/schedules")
def list_schedules(limit: int = Query(default=15, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.query(OptimizationSchedule).order_by(OptimizationSchedule.created_at.desc()).limit(limit).all()
    return {
        "schedules": [
            {
                "schedule_id": r.schedule_id,
                "objective": r.objective,
                "horizon_hours": r.horizon_hours,
                "status": r.status,
                "solver": r.solver,
                "cost_before_inr": r.cost_before_inr,
                "cost_after_inr": r.cost_after_inr,
                "peak_before_kw": r.peak_before_kw,
                "peak_after_kw": r.peak_after_kw,
                "carbon_reduction_kg": r.carbon_reduction_kg,
                "verified": r.verified,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/simulations/catalog")
def simulation_catalog():
    return {"scenarios": [{"type": k, "description": v} for k, v in SCENARIO_CATALOG.items()]}


@router.post("/simulations/run")
def run_simulation(
    payload: SimulationLabRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Maintenance Engineer", "Researcher"])),
    db: Session = Depends(get_db),
):
    try:
        return run_simulation_experiment(
            db=db,
            scenario_type=payload.scenario_type,
            building_id=payload.building_id,
            seed=payload.seed,
            severity_multiplier=payload.severity_multiplier,
            duration_hours=payload.duration_hours,
            actor=user.username,
            role=user.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/simulations/experiments")
def list_experiments(limit: int = Query(default=25, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.query(SimulationExperiment).order_by(SimulationExperiment.created_at.desc()).limit(limit).all()
    return {
        "experiments": [
            {
                "experiment_id": r.experiment_id,
                "scenario_type": r.scenario_type,
                "building_id": r.building_id,
                "seed": r.seed,
                "parameters": json.loads(r.parameters_json),
                "baseline": json.loads(r.baseline_json),
                "unoptimized": json.loads(r.unoptimized_json),
                "optimized": json.loads(r.optimized_json),
                "agent_summary": json.loads(r.agent_summary_json),
                "created_by": r.created_by,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/verification/mv")
def verify_savings(
    payload: MVRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Researcher"])),
    db: Session = Depends(get_db),
):
    try:
        return compute_counterfactual_mv(
            db=db,
            building_id=payload.building_id,
            intervention_name=payload.intervention_name,
            savings_category=payload.savings_category,
            simulated_reduction_pct=payload.simulated_reduction_pct,
            actor=user.username,
            role=user.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/verification/records")
def list_mv_records(limit: int = Query(default=25, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.query(SavingsVerificationRecord).order_by(SavingsVerificationRecord.created_at.desc()).limit(limit).all()
    return {
        "records": [
            {
                "verification_id": r.verification_id,
                "intervention_name": r.intervention_name,
                "building_id": r.building_id,
                "savings_category": r.savings_category,
                "baseline_model": r.baseline_model,
                "baseline_kwh": r.baseline_kwh,
                "observed_kwh": r.observed_kwh,
                "savings_kwh": r.savings_kwh,
                "savings_inr": r.savings_inr,
                "uncertainty_pct": r.uncertainty_pct,
                "evaluation_period": r.evaluation_period,
                "limitations": r.limitations,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
