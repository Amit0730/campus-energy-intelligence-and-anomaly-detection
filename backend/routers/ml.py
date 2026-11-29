"""ML Intelligence Endpoints: Forecasts, Anomaly Sentinel, Diagnostics, Health, Solar, Risk (/api/v1/ml)."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import User
from backend.schemas import ForecastRequest
from backend.security import record_audit_log, require_roles
from ml_engine.service import ml_engine_service

router = APIRouter(prefix="/ml", tags=["NEXUS ML Intelligence Engine"])


@router.get("/benchmarks")
def get_ml_benchmarks():
    return ml_engine_service.get_benchmark_summary()


@router.post("/forecast")
def run_forecast(payload: ForecastRequest):
    try:
        return ml_engine_service.predict_building(
            building_id=payload.building_id,
            horizon_hours=payload.horizon_hours,
            model_name=payload.model_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/anomalies/detect/{building_id}")
def detect_anomalies_live(building_id: str, db: Session = Depends(get_db)):
    return ml_engine_service.detect_latest_for_building(db, building_id=building_id)


@router.get("/health-and-risk")
def equipment_health_and_risk(db: Session = Depends(get_db)):
    return ml_engine_service.health_and_risk(db)


@router.post("/train")
def retrain_nexus_models(
    user: User = Depends(require_roles(["Administrator", "Researcher"])),
    db: Session = Depends(get_db),
):
    summary = ml_engine_service.train_and_benchmark_all()
    record_audit_log(db, actor=user.username, actor_role=user.role, action="ml_retrain_all", resource="nexus_v2")
    return {"status": "completed", "forecast_winner": summary["forecast_winner"], "sentinel": summary["sentinel_evaluation"]["point_level"]}
