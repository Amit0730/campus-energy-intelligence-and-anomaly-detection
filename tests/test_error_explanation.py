"""
Unit tests for the forecast error explanation module.
Verifies cause classification rules, strict rule priority ordering,
error share sum normalization to 1.0, and error ranking.
"""

import sys
import os
import math
import pytest
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "GitHub_WebApp")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.error_explanation import (
    DEFAULT_TOP_N,
    WEATHER_STD_THRESHOLD,
    CAUSE_CALENDAR,
    CAUSE_WEATHER,
    CAUSE_ANOMALY,
    CAUSE_UNEXPLAINED,
    ALL_CAUSES,
    classify_cause,
    calculate_error_shares,
    compute_monthly_temperature_stats,
    aggregate_daily_forecasts,
    rank_forecast_errors,
)


def test_calendar_effect_rule():
    """Verifies that a holiday/academic break is classified as calendar effect."""
    result = classify_cause(
        is_holiday=True,
        temp_deviation=0.5,
        has_anomaly=False,
    )
    assert result == CAUSE_CALENDAR


def test_weather_driven_rule():
    """Verifies that temperature > 2 std dev is classified as weather-driven."""
    result = classify_cause(
        is_holiday=False,
        temp_deviation=2.5,
        has_anomaly=False,
    )
    assert result == CAUSE_WEATHER


def test_anomaly_driven_rule():
    """Verifies that detected anomaly with normal temp is classified as anomaly-driven."""
    result = classify_cause(
        is_holiday=False,
        temp_deviation=1.0,
        has_anomaly=True,
    )
    assert result == CAUSE_ANOMALY


def test_unexplained_rule():
    """Verifies that non-holiday, normal temp, non-anomalous day is unexplained."""
    result = classify_cause(
        is_holiday=False,
        temp_deviation=0.8,
        has_anomaly=False,
    )
    assert result == CAUSE_UNEXPLAINED


def test_rule_priority_holiday_over_anomaly():
    """Verifies that holiday takes precedence over anomaly flag."""
    result = classify_cause(
        is_holiday=True,
        temp_deviation=0.0,
        has_anomaly=True,
    )
    assert result == CAUSE_CALENDAR


def test_rule_priority_holiday_over_weather():
    """Verifies that holiday takes precedence over weather deviation."""
    result = classify_cause(
        is_holiday=True,
        temp_deviation=3.5,
        has_anomaly=False,
    )
    assert result == CAUSE_CALENDAR


def test_rule_priority_weather_over_anomaly():
    """Verifies that weather deviation takes precedence over anomaly detection."""
    result = classify_cause(
        is_holiday=False,
        temp_deviation=3.0,
        has_anomaly=True,
    )
    assert result == CAUSE_WEATHER


def test_error_shares_sum_to_one():
    """Verifies that cause error shares sum to 1.0 within floating point tolerance."""
    dates = pd.date_range("2024-01-01", periods=8, freq="D")
    df = pd.DataFrame({
        "timestamp": dates,
        "total_power_kwh": [100.0, 120.0, 110.0, 130.0, 140.0, 105.0, 115.0, 125.0],
        "predicted_kwh": [80.0, 140.0, 90.0, 150.0, 120.0, 100.0, 95.0, 145.0],
        "temperature_c": [20.0, 21.0, 35.0, 20.0, 22.0, 20.0, 21.0, 20.0],
        "is_holiday": [1, 0, 0, 0, 0, 0, 0, 0],
        "is_anomaly": [0, 0, 0, 1, 0, 0, 1, 0],
    })

    monthly_stats = {1: (20.0, 3.0)}
    result = rank_forecast_errors(
        df=df,
        monthly_stats=monthly_stats,
    )

    shares = result["cause_shares"]
    assert set(shares.keys()) == set(ALL_CAUSES)
    total_share = sum(shares.values())
    assert math.isclose(total_share, 1.0, rel_tol=1e-5, abs_tol=1e-5)


def test_top_10_ranking():
    """Verifies that top N errors are ranked descending by absolute percentage error."""
    dates = pd.date_range("2024-01-01", periods=15, freq="D")
    actuals = [100.0] * 15
    preds = [100.0 + (i * 5.0) for i in range(15)]
    df = pd.DataFrame({
        "timestamp": dates,
        "total_power_kwh": actuals,
        "predicted_kwh": preds,
        "temperature_c": [20.0] * 15,
        "is_holiday": [0] * 15,
        "is_anomaly": [0] * 15,
    })

    result = rank_forecast_errors(df=df, top_n=10)
    top_table = result["top_errors"]
    assert len(top_table) == 10

    expected_cols = ["date", "actual_kwh", "predicted_kwh", "error", "cause"]
    assert list(top_table.columns) == expected_cols

    errors = top_table["error"].tolist()
    assert errors == sorted(errors, reverse=True)


def test_empty_dataframe_raises_value_error():
    """Verifies that empty input dataframe raises user-friendly ValueError."""
    with pytest.raises(ValueError, match="Input DataFrame is empty"):
        rank_forecast_errors(pd.DataFrame())


def test_missing_column_raises_value_error():
    """Verifies that missing actual or predicted column raises ValueError."""
    df = pd.DataFrame({"total_power_kwh": [10.0, 20.0]})
    with pytest.raises(ValueError, match="Prediction column 'predicted_kwh' not found"):
        rank_forecast_errors(df)
