"""MLOps, Drift Monitoring, Model Registry & Challenger Promotion/Rollback (/api/v1/mlops)."""

import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import ModelRegistryEntry, User
from backend.security import require_roles
from ml_engine.adaptive.drift_mlops import (
    compute_seasonal_and_feature_drift,
    promote_or_rollback_model,
    train_optuna_challenger_and_evaluate,
)
from ml_engine.service import ml_engine_service

router = APIRouter(prefix="/mlops", tags=["MLOps, Registry & Drift"])


class RegistryActionRequest(BaseModel):
    action: str  # "promote" | "rollback"


@router.get("/models")
def list_registered_models(db: Session = Depends(get_db)):
    rows = db.query(ModelRegistryEntry).order_by(ModelRegistryEntry.created_at.desc()).all()
    return {
        "models": [
            {
                "model_id": r.model_id,
                "family": r.family,
                "version": r.version,
                "stage": r.stage,
                "dataset_version": r.dataset_version,
                "metrics": json.loads(r.metrics_json or "{}"),
                "config": json.loads(r.config_json or "{}"),
                "artifact_path": r.artifact_path,
                "promoted_by": r.promoted_by,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/drift")
def get_drift_report():
    raw = ml_engine_service._raw_df()
    return compute_seasonal_and_feature_drift(raw)


@router.post("/challenger/train")
def train_challenger(
    n_trials: int = 3,
    user: User = Depends(require_roles(["Administrator", "Researcher"])),
    db: Session = Depends(get_db),
):
    raw = ml_engine_service._raw_df()
    return train_optuna_challenger_and_evaluate(db, raw, actor=user.username, role=user.role, n_trials=min(max(n_trials, 1), 10))


@router.post("/models/{model_id}/stage")
def update_model_stage(
    model_id: str,
    payload: RegistryActionRequest,
    user: User = Depends(require_roles(["Administrator", "Researcher"])),
    db: Session = Depends(get_db),
):
    try:
        return promote_or_rollback_model(db, model_id=model_id, action=payload.action, actor=user.username, role=user.role)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
