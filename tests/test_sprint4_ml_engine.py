"""Sprint 4 Tests: 8 NEXUS ML Engines, No Day-Ahead Future Leakage, CQR Coverage, Sentinel Recall & BDG2 Honesty."""

import json
import os
from pathlib import Path
from fastapi.testclient import TestClient
import pandas as pd
import pytest

from backend.main import create_app
from ml_engine.forecasting.forecaster import DAY_AHEAD_FEATURES, build_causal_day_ahead_features
from ml_engine.service import ml_engine_service


def test_day_ahead_features_contain_zero_same_day_leakage():
    for col in DAY_AHEAD_FEATURES:
        assert "1h" not in col and "2h" not in col and "6h" not in col
        assert col not in ("total_power_kwh", "net_grid_kwh", "hvac_power_kwh", "lighting_power_kwh", "equipment_power_kwh")


def test_ml_benchmark_targets_and_honest_bdg2():
    summary = ml_engine_service.get_benchmark_summary()
    top = summary["forecast_leaderboard"][0]
    # Improved over legacy 9.031 kWh day-ahead MAE under identical chronological split
    assert top["Test MAE"] < 9.031

    cqr = summary["cqr_summary"]
    assert 0.75 <= cqr["empirical_coverage"] <= 0.88
    assert cqr["mean_half_width_kwh"] < 15.0

    # Sentinel must show major improvement on gradual lighting faults & overall recall
    sent = summary["sentinel_evaluation"]["point_level"]
    assert sent["Recall"] >= 0.85
    assert sent["Precision"] >= 0.90

    # Honest BDG2 reports both scale-inflated pooled R2 and true Macro Per-Building R2
    bdg2_res = summary["bdg2_honest_day_ahead"]["results"]
    assert all("Macro_Per_Building_R2" in r and "Pooled_R2_Scale_Inflated" in r for r in bdg2_res)
    lgb_row = [r for r in bdg2_res if "LightGBM" in r["Model"]][0]
    assert lgb_row["Macro_Per_Building_R2"] < lgb_row["Pooled_R2_Scale_Inflated"]


def test_ml_endpoints_and_reproducibility():
    app = create_app()
    with TestClient(app) as client:
        r1 = client.post("/api/v1/ml/forecast", json={"building_id": "Research_Data_Center", "horizon_hours": 24})
        r2 = client.post("/api/v1/ml/forecast", json={"building_id": "Research_Data_Center", "horizon_hours": 24})
        assert r1.status_code == 200
        assert r1.json()["hourly"] == r2.json()["hourly"]

        anom = client.get("/api/v1/ml/anomalies/detect/Academic_Block_1")
        assert anom.status_code == 200
        assert "causal_warning" in anom.json()["diagnosis"]

        hr = client.get("/api/v1/ml/health-and-risk")
        assert hr.status_code == 200
        assert hr.json()["equipment_health"][0]["rul_available"] is False
        assert len(hr.json()["campus_risk"]) == 8
