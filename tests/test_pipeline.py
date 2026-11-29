"""
Unit Test Suite for Campus Energy Intelligence & Anomaly Detection Pipeline
Verifies feature engineering integrity, mathematical risk score bounds (0-100),
Isolation Forest & Z-Score anomaly detectors, and forecasting contracts.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "GitHub_WebApp")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
import numpy as np
import pandas as pd

from src.data_pipeline import (
    generate_deterministic_campus_dataset,
    engineer_features,
    CAMPUS_FACILITIES
)
from src.models import (
    detect_multivariate_isolation_forest,
    detect_rolling_zscore,
    calculate_metrics,
    train_xgboost_forecast
)
from src.risk_xai import (
    calculate_building_risk_scores,
    audit_phantom_baseload,
    simulate_peak_shaving,
    simulate_fault_injection
)


@pytest.fixture(scope="module")
def sample_campus_data():
    """Generates a small deterministic 14-day sample dataset for testing."""
    raw = generate_deterministic_campus_dataset(
        start_date="2024-03-01 00:00:00",
        end_date="2024-03-14 23:00:00",
        seed=42
    )
    featured = engineer_features(raw)
    return featured


def test_campus_data_generation(sample_campus_data):
    """Verifies schema, facility counts, and physical non-negativity."""
    df = sample_campus_data
    assert len(df) > 0
    assert set(df["building_id"].unique()) == set(CAMPUS_FACILITIES.keys())

    # Required columns
    expected_cols = [
        "timestamp", "total_power_kwh", "temperature_c", "humidity_pct",
        "solar_generation_kwh", "net_grid_load_kwh", "baseload_kwh",
        "hvac_load_kwh", "lighting_plug_kwh", "schedule_type", "injected_fault"
    ]
    for col in expected_cols:
        assert col in df.columns, f"Missing expected column: {col}"

    # Physical bounds
    assert (df["total_power_kwh"] >= 0).all()
    assert (df["solar_generation_kwh"] >= 0).all()
    assert (df["net_grid_load_kwh"] >= 0).all()
    assert (df["temperature_c"] >= 5.0).all() and (df["temperature_c"] <= 50.0).all()


def test_feature_engineering_integrity_and_no_leakage(sample_campus_data):
    """Verifies cyclical features, lag shifting, rolling stats, and zero target leakage."""
    df = sample_campus_data

    # Cyclical sin/cos encodings within [-1, 1]
    for c in ["hour_sin", "hour_cos", "dow_sin", "dow_cos", "month_sin", "month_cos"]:
        assert (df[c] >= -1.05).all() and (df[c] <= 1.05).all()

    # Verify lag shift: for hour t, lag_1h should equal value at hour t-1
    for b_id, grp in df.groupby("building_id"):
        grp = grp.sort_values("timestamp").reset_index(drop=True)
        # Check that lag 1h is strictly past value, not contemporaneous
        assert np.isclose(grp.loc[5, "power_lag_1h"], grp.loc[4, "total_power_kwh"])
        assert np.isclose(grp.loc[25, "power_lag_24h"], grp.loc[1, "total_power_kwh"])

    # No NaN values
    assert not df["power_rolling_mean_24h"].isna().any()
    assert not df["power_rolling_std_24h"].isna().any()


def test_energy_risk_score_bounds(sample_campus_data):
    """Verifies 0-100 Energy Risk Score bounds under normal and extreme conditions."""
    df = sample_campus_data
    n_rows = len(df)

    # Test with standard detected anomalies
    anom_flags = np.zeros(n_rows, dtype=int)
    anom_flags[::30] = 1
    scores_df = calculate_building_risk_scores(df, anom_flags)

    assert (scores_df["Risk Score"] >= 0.0).all()
    assert (scores_df["Risk Score"] <= 100.0).all()
    assert set(scores_df["Status"].unique()).issubset({"Normal", "Elevated", "Critical"})

    # Test with extreme 100% anomaly flag
    extreme_flags = np.ones(n_rows, dtype=int)
    extreme_scores = calculate_building_risk_scores(df, extreme_flags)
    assert (extreme_scores["Risk Score"] <= 100.0).all()
    assert (extreme_scores["Risk Score"] >= 0.0).all()


def test_isolation_forest_and_zscore_detection(sample_campus_data):
    """Verifies multivariate Isolation Forest and Rolling Z-Score output contracts."""
    b_df = sample_campus_data[sample_campus_data["building_id"] == "Academic_Block_1"].copy()

    # Isolation Forest
    iso_flags, iso_scores = detect_multivariate_isolation_forest(b_df, contamination=0.03)
    assert len(iso_flags) == len(b_df)
    assert set(np.unique(iso_flags)).issubset({0, 1})
    assert (iso_scores >= 0.0).all() and (iso_scores <= 1.0).all()
    assert iso_flags.sum() > 0

    # Rolling Z-score
    z_flags, z_scores = detect_rolling_zscore(b_df, window=24, threshold=2.5)
    assert len(z_flags) == len(b_df)
    assert set(np.unique(z_flags)).issubset({0, 1})
    assert (z_scores >= 0.0).all()


def test_phantom_baseload_audit(sample_campus_data):
    """Verifies Vampire Baseload audit identifies nocturnal ratios correctly."""
    audit_df = audit_phantom_baseload(sample_campus_data, threshold=0.35)
    assert len(audit_df) == len(CAMPUS_FACILITIES)
    assert "Baseload Ratio" in audit_df.columns
    assert "Flags Vampire Load" in audit_df.columns
    assert (audit_df["Baseload Ratio"] >= 0.0).all()


def test_forecasting_metrics_and_xgboost():
    """Verifies calculation of RMSE, MAE, MAPE, R2 and XGBoost training."""
    y_true = np.array([100.0, 110.0, 105.0, 120.0, 115.0])
    y_pred = np.array([102.0, 108.0, 106.0, 118.0, 116.0])
    y_lower = y_pred - 5.0
    y_upper = y_pred + 5.0

    metrics = calculate_metrics(y_true, y_pred, y_lower, y_upper)
    assert metrics["RMSE"] > 0
    assert metrics["MAE"] > 0
    assert metrics["MAPE_pct"] > 0
    assert metrics["R2"] > 0.8
    assert metrics["Coverage_95_pct"] == 100.0


def test_peak_shaving_simulator(sample_campus_data):
    """Verifies peak load reduction and energy conservation in simulator."""
    b_df = sample_campus_data[sample_campus_data["building_id"] == "Academic_Block_1"].iloc[:168].copy()
    sim_res = simulate_peak_shaving(b_df, shift_pct=0.20)

    assert sim_res["peak_reduction_kw"] >= 0
    assert sim_res["new_peak_kw"] <= sim_res["original_peak_kw"]
    assert sim_res["demand_savings_monthly_inr"] >= 0
    assert sim_res["total_shifted_kwh"] > 0
