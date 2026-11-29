"""Model 8 — NEXUS Adaptive: PSI/KS Drift Monitor, Optuna Challenger Training, MLflow Registry & Rollback."""

from datetime import datetime, timezone
import json
from typing import Any, Dict, List
import uuid
import lightgbm as lgb
import mlflow
import numpy as np
import optuna
import pandas as pd
from scipy import stats
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db_models import ModelRegistryEntry
from backend.security import record_audit_log
from ml_engine.forecasting.forecaster import DAY_AHEAD_FEATURES, build_causal_day_ahead_features, regression_metrics

optuna.logging.set_verbosity(optuna.logging.WARNING)


def compute_psi(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    ref = ref[np.isfinite(ref)]
    cur = cur[np.isfinite(cur)]
    if len(ref) < 20 or len(cur) < 20:
        return 0.0
    edges = np.unique(np.quantile(ref, np.linspace(0.0, 1.0, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    rc = np.clip(np.histogram(ref, bins=edges)[0] / len(ref), 1e-4, None)
    cc = np.clip(np.histogram(cur, bins=edges)[0] / len(cur), 1e-4, None)
    return round(float(np.sum((cc - rc) * np.log(cc / rc))), 4)


def compute_seasonal_and_feature_drift(raw_df: pd.DataFrame) -> Dict[str, Any]:
    """Audit feature & seasonal distribution shift between chronological train and test windows."""
    df = raw_df.sort_values("timestamp")
    cut = int(len(df) * 0.85)
    tr, te = df.iloc[:cut], df.iloc[cut:]
    cols = [c for c in ["total_power_kwh", "temperature_c", "humidity_pct", "solar_generation_kwh", "occupancy_rate", "power_factor"] if c in df.columns]
    report = []
    for col in cols:
        a = tr[col].dropna().to_numpy(dtype=float)
        b = te[col].dropna().to_numpy(dtype=float)
        psi = compute_psi(a, b)
        ks_stat, ks_p = stats.ks_2samp(a, b)
        status = "Significant Drift" if psi >= 0.25 else ("Moderate Shift" if psi >= 0.10 else "Stable")
        report.append(
            {
                "feature": col,
                "train_mean": round(float(np.mean(a)), 3),
                "test_mean": round(float(np.mean(b)), 3),
                "psi": psi,
                "ks_stat": round(float(ks_stat), 4),
                "ks_pvalue": round(float(ks_p), 4),
                "status": status,
            }
        )
    return {"features": report, "significant_drift_count": sum(1 for r in report if r["psi"] >= 0.25)}


def train_optuna_challenger_and_evaluate(
    db: Session,
    raw_df: pd.DataFrame,
    actor: str = "researcher",
    role: str = "Researcher",
    n_trials: int = 4,
) -> Dict[str, Any]:
    """Train a LightGBM challenger with Bayesian Optuna HPO, log to MLflow, and gate promotion strictly."""
    settings = get_settings()
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment("campus_nexus_day_ahead_challengers")

    feat_df = build_causal_day_ahead_features(raw_df).dropna(subset=DAY_AHEAD_FEATURES + ["total_power_kwh"]).sort_values("timestamp")
    days = np.sort(pd.to_datetime(feat_df["timestamp"]).dt.normalize().unique())
    d1, d2 = pd.Timestamp(days[int(len(days) * 0.60)]), pd.Timestamp(days[int(len(days) * 0.85)])
    train = feat_df[feat_df["timestamp"] < d1]
    val = feat_df[(feat_df["timestamp"] >= d1) & (feat_df["timestamp"] < d2)]
    test = feat_df[feat_df["timestamp"] >= d2]

    X_tr, y_tr = train[DAY_AHEAD_FEATURES], train["total_power_kwh"]
    X_va, y_va = val[DAY_AHEAD_FEATURES], val["total_power_kwh"]
    X_te, y_te = test[DAY_AHEAD_FEATURES], test["total_power_kwh"]

    def objective(trial: optuna.Trial) -> float:
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 140, 320),
            "learning_rate": trial.suggest_float("learning_rate", 0.025, 0.08),
            "num_leaves": trial.suggest_int("num_leaves", 20, 56),
            "max_depth": trial.suggest_int("max_depth", 5, 10),
            "objective": "regression_l1",
            "random_state": 42,
            "verbosity": -1,
        }
        mdl = lgb.LGBMRegressor(**params).fit(X_tr, y_tr)
        preds = np.maximum(0.0, mdl.predict(X_va))
        return float(np.mean(np.abs(y_va - preds)))

    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=42))
    study.optimize(objective, n_trials=n_trials)
    best_params = {**study.best_params, "objective": "regression_l1", "random_state": 42, "verbosity": -1}

    challenger = lgb.LGBMRegressor(**best_params).fit(X_tr, y_tr)
    val_metrics = regression_metrics(y_va, np.maximum(0.0, challenger.predict(X_va)))
    test_metrics = regression_metrics(y_te, np.maximum(0.0, challenger.predict(X_te)))

    # Compare against current champion for NEXUS_Forecast_DayAhead
    champion = (
        db.query(ModelRegistryEntry)
        .filter(ModelRegistryEntry.family == "NEXUS_Forecast_DayAhead", ModelRegistryEntry.stage == "champion")
        .order_by(ModelRegistryEntry.created_at.desc())
        .first()
    )
    champ_mae = json.loads(champion.metrics_json).get("MAE", 999.0) if champion else 999.0
    passed_gate = float(test_metrics["MAE"]) <= float(champ_mae)

    model_id = f"challenger-lgbm-{uuid.uuid4().hex[:8]}"
    ver = f"2.{db.query(ModelRegistryEntry).count() + 1}.0"
    artifact = settings.model_registry_dir / f"{model_id}.json"
    challenger.booster_.save_model(str(artifact))

    with mlflow.start_run(run_name=model_id):
        mlflow.log_params(best_params)
        mlflow.log_metrics({"val_mae": val_metrics["MAE"], "test_mae": test_metrics["MAE"], "test_rmse": test_metrics["RMSE"], "test_r2": test_metrics["R2"]})

    entry = ModelRegistryEntry(
        model_id=model_id,
        family="NEXUS_Forecast_DayAhead",
        version=ver,
        stage="candidate",  # Never auto-replaces champion without explicit evaluation/promotion gate
        dataset_version="synthetic-8bldg-2024-2025",
        metrics_json=json.dumps(test_metrics),
        config_json=json.dumps(best_params),
        artifact_path=str(artifact),
    )
    db.add(entry)
    db.commit()
    record_audit_log(db, actor=actor, actor_role=role, action="mlops_train_challenger", resource=model_id, details={"passed_gate": passed_gate, "test_metrics": test_metrics})

    return {
        "model_id": model_id,
        "version": ver,
        "stage": "candidate",
        "champion_mae": champ_mae,
        "challenger_metrics": test_metrics,
        "passed_promotion_gate": passed_gate,
        "auto_promoted": False,
        "note": "Challenger stored as 'candidate'; requires explicit promotion via /api/v1/mlops/models/{id}/promote after passing validation.",
    }


def promote_or_rollback_model(db: Session, model_id: str, action: str, actor: str, role: str) -> Dict[str, Any]:
    target = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.model_id == model_id).first()
    if not target:
        raise ValueError(f"Model '{model_id}' not found.")

    if action == "promote":
        prev_champs = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.family == target.family, ModelRegistryEntry.stage == "champion").all()
        for prev in prev_champs:
            prev.stage = "archived"
        target.stage = "champion"
        target.promoted_by = actor
    elif action == "rollback":
        target.stage = "rolled_back"
        archived = (
            db.query(ModelRegistryEntry)
            .filter(ModelRegistryEntry.family == target.family, ModelRegistryEntry.stage == "archived")
            .order_by(ModelRegistryEntry.created_at.desc())
            .first()
        )
        if archived:
            archived.stage = "champion"
            archived.promoted_by = f"rollback_by_{actor}"
    else:
        raise ValueError("Unsupported registry action.")

    db.commit()
    record_audit_log(db, actor=actor, actor_role=role, action=f"mlops_{action}", resource=model_id)
    return {"model_id": target.model_id, "family": target.family, "stage": target.stage}
