"""End-to-end tests for enriched campus energy telemetry, BDG2 real data, and web apps."""

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

WEBAPP_ROOT = Path(__file__).resolve().parents[1]
if str(WEBAPP_ROOT) not in sys.path:
    sys.path.insert(0, str(WEBAPP_ROOT))

from src.bdg2_data import BOBCAT_SOLAR_BUILDINGS, FOX_CAMPUS_BUILDINGS, load_bdg2_artifacts
from src.data_generator import (
    BUILDING_PROFILES,
    generate_building_metadata_df,
    generate_campus_dataset,
    generate_campus_events_df,
)
from src.data_quality import (
    compute_dataset_quality_audit,
    compute_psi,
    compute_train_test_drift,
    get_feature_dictionary_df,
)
from src.live_weather import fetch_open_meteo_24h
from src.pipeline import load_pipeline_artifacts
from src.preprocessing import engineer_features, get_available_feature_columns
from src.tariff_engine import classify_tariff_tier, summarize_monthly_billing


def test_enriched_synthetic_dataset_contracts():
    """Verify 8-building schema, solar PV offset, ToU tariffs, and power quality bounds."""
    df = generate_campus_dataset(
        start_date="2024-03-01 00:00:00",
        end_date="2024-03-07 23:00:00",
        seed=42,
    )
    assert set(df["building_id"].unique()) == set(BUILDING_PROFILES.keys())
    assert len(BUILDING_PROFILES) == 8

    required = {
        "solar_generation_kwh",
        "net_grid_kwh",
        "solar_offset_pct",
        "tariff_tier",
        "tariff_rate_inr",
        "gross_energy_cost_inr",
        "net_energy_cost_inr",
        "solar_savings_inr",
        "carbon_intensity_kg_kwh",
        "power_factor",
        "apparent_power_kva",
        "voltage_v",
        "sensor_status",
    }
    assert required.issubset(df.columns)
    assert (df["solar_generation_kwh"] >= 0).all()
    assert (df["net_grid_kwh"] >= 0).all()
    assert (df["power_factor"].between(0.7, 1.0)).all()
    assert (df["apparent_power_kva"] >= 0).all()

    # Net grid matches max(0, total - solar) within rounding
    expected_net = np.maximum(0.0, df["total_power_kwh"] - df["solar_generation_kwh"])
    assert np.allclose(df["net_grid_kwh"], expected_net, atol=0.03)

    # No target leakage in predictor feature columns
    feat_df = engineer_features(df)
    feats, target = get_available_feature_columns(feat_df)
    assert target == "total_power_kwh"
    assert "net_grid_kwh" not in feats
    assert "apparent_power_kva" not in feats
    assert "gross_energy_cost_inr" not in feats


def test_tariff_tiers_and_monthly_billing():
    """Verify Time-of-Use tariff tier classification and monthly billing aggregation."""
    tiers, rates = classify_tariff_tier(np.array([2, 10, 19]))
    assert list(tiers) == [
        "Off-Peak (22:00-06:00)",
        "Normal (06:00-17:00)",
        "Peak (17:00-22:00)",
    ]
    assert list(rates) == [6.20, 8.50, 11.40]

    df = generate_campus_dataset("2024-04-01 00:00:00", "2024-04-03 23:00:00", seed=7)
    monthly = summarize_monthly_billing(df)
    assert len(monthly) == len(BUILDING_PROFILES)
    assert (monthly["total_bill_inr"] >= monthly["net_cost_inr"]).all()
    assert (monthly["solar_offset_pct"].between(0.0, 100.0)).all()


def test_metadata_events_and_quality_audit():
    """Verify building metadata, academic events, feature dictionary, and PSI drift logic."""
    meta = generate_building_metadata_df()
    events = generate_campus_events_df()
    fdict = get_feature_dictionary_df()
    assert len(meta) == 8
    assert len(events) >= 10
    assert len(fdict) >= 30

    df = generate_campus_dataset("2024-05-01 00:00:00", "2024-05-10 23:00:00", seed=11)
    audit = compute_dataset_quality_audit(df)
    assert len(audit) == 8
    assert (audit["Completeness (%)"] == 100.0).all()

    same = np.random.default_rng(1).normal(50, 5, 500)
    shifted = np.random.default_rng(2).normal(80, 5, 500)
    assert compute_psi(same, same) == 0.0
    assert compute_psi(same, shifted) > 0.25

    drift = compute_train_test_drift(df.iloc[:1000], df.iloc[1000:], ["total_power_kwh", "temperature_c"])
    assert set(drift["Feature"]) == {"total_power_kwh", "temperature_c"}


def test_pipeline_and_bdg2_artifacts_loaded():
    """Verify serialized pipeline artifacts and real BDG2 datasets load cleanly."""
    cwd = os.getcwd()
    try:
        os.chdir(WEBAPP_ROOT)
        artifacts = load_pipeline_artifacts("data", "saved_models")
        assert artifacts["featured_df"]["building_id"].nunique() == 8
        assert len(artifacts["featured_df"]) == 140352
        assert not artifacts["building_metadata_df"].empty
        assert not artifacts["monthly_billing_df"].empty
        assert not artifacts["per_building_metrics_df"].empty
        assert not artifacts["data_quality_df"].empty
        assert not artifacts["train_test_drift_df"].empty
        assert not artifacts["anomaly_type_df"].empty
        assert not artifacts["shap_dependence_df"].empty

        bdg2 = load_bdg2_artifacts("data/bdg2")
        assert bdg2
        assert set(bdg2["metadata_df"]["building_id"]) == set(FOX_CAMPUS_BUILDINGS)
        assert bdg2["solar_df"]["building_id"].nunique() >= 4
        assert set(bdg2["solar_df"]["building_id"].unique()).issubset(set(BOBCAT_SOLAR_BUILDINGS))
        assert len(bdg2["hourly_df"]) > 100000
        assert not bdg2["test_df"].empty
    finally:
        os.chdir(cwd)


def test_live_weather_fallback_shape():
    """Verify Open-Meteo helper returns 24 valid hourly forecast rows even offline."""
    df, source = fetch_open_meteo_24h(timeout=2)
    assert len(df) == 24
    assert {"timestamp", "temperature_c", "humidity_pct", "solar_radiation_wm2", "wind_speed_ms"}.issubset(df.columns)
    assert source in ("Live Open-Meteo API", "Offline Climatology Fallback")


def test_fastapi_console_endpoints():
    """Verify FastAPI energy_console endpoints including new /api/telemetry and BDG2 evidence."""
    from fastapi.testclient import TestClient

    from energy_console.server import app as api_app

    client = TestClient(api_app)
    r_index = client.get("/")
    assert r_index.status_code == 200
    assert "Data &amp; telemetry" in r_index.text

    r_over = client.get("/api/overview?days=14&building=all")
    assert r_over.status_code == 200
    over = r_over.json()
    assert len(over["buildings"]) == 8
    assert over["solar_total"] > 0

    r_tel = client.get("/api/telemetry?building=all&days=60")
    assert r_tel.status_code == 200
    tel = r_tel.json()
    assert len(tel["metadata"]) == 8
    assert len(tel["monthly_billing"]) > 0
    assert len(tel["quality"]) == 8
    assert len(tel["events"]) >= 10
    assert tel["total_solar_kwh"] > 0

    r_ev = client.get("/api/evidence?sensitivity=Standard")
    assert r_ev.status_code == 200
    ev = r_ev.json()
    assert ev["bdg2_campus"] is not None
    assert len(ev["bdg2_campus"]["buildings"]) == 8

    r_fc = client.get("/api/forecast?building=Research_Data_Center")
    assert r_fc.status_code == 200
    assert len(r_fc.json()["forecast"]) == 24


def test_streamlit_app_smoke_all_pages():
    """Verify every Streamlit page renders in both Synthetic and Real BDG2 modes without exceptions."""
    from streamlit.testing.v1 import AppTest

    cwd = os.getcwd()
    try:
        os.chdir(WEBAPP_ROOT)
        at = AppTest.from_file(str(WEBAPP_ROOT / "app.py"), default_timeout=25)
        at.run()
        assert not at.exception

        pages = [
            "Next 24 Hours",
            "Anomaly Detection & Wastage",
            "Data Explorer & Quality",
            "Demand Forecasting & Models",
            "Exploratory Data Analysis",
            "Building Benchmarks & EUI",
            "What-If Scenario Simulator",
            "History",
            "About Us",
        ]
        for page in pages:
            btn = [b for b in at.sidebar.button if b.key == f"nav_{page}"][0]
            btn.click().run()
            assert not at.exception, f"Exception on page {page}: {at.exception}"

        # Switch to Real BDG2 dataset mode and check Data Explorer, EDA, Forecasting, Benchmarks
        at.sidebar.radio(key="dataset_mode").set_value("Real BDG2 Campus (8 Buildings)").run()
        assert not at.exception
        for page in [
            "Data Explorer & Quality",
            "Demand Forecasting & Models",
            "Exploratory Data Analysis",
            "Building Benchmarks & EUI",
            "Anomaly Detection & Wastage",
            "History",
        ]:
            btn = [b for b in at.sidebar.button if b.key == f"nav_{page}"][0]
            btn.click().run()
            assert not at.exception, f"Exception in BDG2 mode on page {page}: {at.exception}"
    finally:
        os.chdir(cwd)
