"""Read-Only Bridge to Preserved Academic Artifacts in GitHub_WebApp/."""

from functools import lru_cache
import json
from typing import Any, Dict
import joblib
import pandas as pd

from backend.config import LEGACY_WEBAPP_DIR


@lru_cache
def load_preserved_academic_benchmarks() -> Dict[str, Any]:
    """Load preserved synthetic, BDG2, and day-ahead benchmark summaries without altering files."""
    data_dir = LEGACY_WEBAPP_DIR / "data"
    day_ahead_dir = LEGACY_WEBAPP_DIR / "energy_console" / "data" / "day_ahead"

    synthetic_metrics = json.loads((data_dir / "metrics_summary.json").read_text(encoding="utf8")) if (data_dir / "metrics_summary.json").exists() else {}
    bdg2_metrics = json.loads((data_dir / "bdg2" / "bdg2_benchmark_summary.json").read_text(encoding="utf8")) if (data_dir / "bdg2" / "bdg2_benchmark_summary.json").exists() else {}
    day_ahead_metrics = json.loads((day_ahead_dir / "experiment.json").read_text(encoding="utf8")) if (day_ahead_dir / "experiment.json").exists() else {}
    real_meter = json.loads((day_ahead_dir / "real_meter.json").read_text(encoding="utf8")) if (day_ahead_dir / "real_meter.json").exists() else {}

    per_bldg_syn = pd.read_csv(data_dir / "per_building_metrics.csv").to_dict(orient="records") if (data_dir / "per_building_metrics.csv").exists() else []
    per_bldg_bdg2 = pd.read_csv(data_dir / "bdg2" / "bdg2_per_building_metrics.csv").to_dict(orient="records") if (data_dir / "bdg2" / "bdg2_per_building_metrics.csv").exists() else []
    anom_breakdown = pd.read_csv(data_dir / "anomaly_type_breakdown.csv").to_dict(orient="records") if (data_dir / "anomaly_type_breakdown.csv").exists() else []
    drift_df = pd.read_csv(data_dir / "train_test_drift.csv").to_dict(orient="records") if (data_dir / "train_test_drift.csv").exists() else []
    quality_df = pd.read_csv(data_dir / "data_quality_audit.csv").to_dict(orient="records") if (data_dir / "data_quality_audit.csv").exists() else []
    shap_df = pd.read_csv(data_dir / "shap_feature_importance.csv").to_dict(orient="records") if (data_dir / "shap_feature_importance.csv").exists() else []

    return {
        "synthetic": synthetic_metrics,
        "bdg2": bdg2_metrics,
        "day_ahead": day_ahead_metrics,
        "real_meter": real_meter,
        "per_building_synthetic": per_bldg_syn,
        "per_building_bdg2": per_bldg_bdg2,
        "anomaly_breakdown": anom_breakdown,
        "drift": drift_df,
        "data_quality": quality_df,
        "shap_importance": shap_df,
    }


@lru_cache
def load_preserved_models() -> Dict[str, Any]:
    """Load the serialized joblib models from GitHub_WebApp/saved_models/ read-only."""
    models_path = LEGACY_WEBAPP_DIR / "saved_models" / "campus_energy_models.joblib"
    anom_path = LEGACY_WEBAPP_DIR / "saved_models" / "energy_anomaly_detector.joblib"
    result: Dict[str, Any] = {}
    if models_path.exists():
        result["forecast_bundle"] = joblib.load(models_path)
    if anom_path.exists():
        result["anomaly_detector"] = joblib.load(anom_path)
    return result
