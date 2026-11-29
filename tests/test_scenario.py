"""
Unit Tests for Energy Scenario Simulator Engine (FEATURE 1)
Verifies 0% reduction identity, schedule window boundaries, exact savings calculations,
input parameter validation, and minimum baseload capping.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "GitHub_WebApp")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
import numpy as np
import pandas as pd

from src.scenario import (
    is_hour_in_window,
    validate_scenario_inputs,
    apply_single_adjustment,
    simulate_energy_scenario
)


@pytest.fixture
def sample_hourly_baseline():
    """Constructs a deterministic 48-hour synthetic load profile (two full 24h cycles)."""
    date_range = pd.date_range("2024-01-01 00:00:00", periods=48, freq="h")
    # Daytime bell curve (peak ~100 kW at 14:00, night ~20 kW at 03:00)
    hours = date_range.hour.values
    diurnal = 20.0 + 80.0 * np.maximum(0.0, np.sin(np.pi * (hours - 6) / 14.0))
    return pd.Series(diurnal, index=date_range, name="total_power_kwh")


def test_zero_reduction_returns_baseline_unchanged(sample_hourly_baseline):
    """An adjustment with a 0% reduction returns the baseline unchanged."""
    baseline = sample_hourly_baseline
    adj = [{"start_hour": 8, "end_hour": 18, "reduction_pct": 0.0}]
    res = simulate_energy_scenario(baseline, adj)

    pd.testing.assert_series_equal(res["scenario_series"], baseline)
    assert res["kwh_saved"] == 0.0
    assert res["pct_saved"] == 0.0
    assert res["total_cost_saved_inr"] == 0.0


def test_schedule_change_only_affects_window(sample_hourly_baseline):
    """A schedule change only affects hours inside the specified window."""
    baseline = sample_hourly_baseline
    start_h, end_h = 10, 16

    res = simulate_energy_scenario(
        baseline,
        [{"start_hour": start_h, "end_hour": end_h, "reduction_pct": 50.0}]
    )
    scenario = res["scenario_series"]

    hours = baseline.index.hour
    for i in range(len(baseline)):
        h = hours[i]
        if start_h <= h <= end_h:
            assert np.isclose(scenario.iloc[i], baseline.iloc[i] * 0.5)
        else:
            assert np.isclose(scenario.iloc[i], baseline.iloc[i])


def test_savings_equal_baseline_minus_scenario(sample_hourly_baseline):
    """Savings equal baseline total minus scenario total."""
    baseline = sample_hourly_baseline
    adj = [
        {"start_hour": 22, "end_hour": 6, "reduction_pct": 30.0},
        {"start_hour": 12, "end_hour": 16, "reduction_pct": 20.0}
    ]
    res = simulate_energy_scenario(baseline, adj, tariff_per_kwh=10.0, demand_charge_per_kw=200.0)

    expected_kwh_saved = float(baseline.sum() - res["scenario_series"].sum())
    assert np.isclose(res["kwh_saved"], expected_kwh_saved, atol=1e-2)
    assert np.isclose(res["energy_cost_saved_inr"], expected_kwh_saved * 10.0, atol=1e-2)
    assert res["total_cost_saved_inr"] >= res["energy_cost_saved_inr"]


def test_negative_or_out_of_range_inputs_raise_value_error(sample_hourly_baseline):
    """Negative or out-of-range inputs raise a clear ValueError."""
    baseline = sample_hourly_baseline

    # Negative reduction
    with pytest.raises(ValueError):
        validate_scenario_inputs(start_hour=0, end_hour=23, reduction_pct=-10.0)

    # Reduction > 100%
    with pytest.raises(ValueError):
        validate_scenario_inputs(start_hour=0, end_hour=23, reduction_pct=150.0)

    # Invalid hour (< 0 or > 23)
    with pytest.raises(ValueError):
        validate_scenario_inputs(start_hour=-1, end_hour=12, reduction_pct=20.0)

    with pytest.raises(ValueError):
        validate_scenario_inputs(start_hour=0, end_hour=24, reduction_pct=20.0)

    # Negative tariff
    with pytest.raises(ValueError):
        simulate_energy_scenario(baseline, [], tariff_per_kwh=-5.0)

    # Negative demand charge
    with pytest.raises(ValueError):
        simulate_energy_scenario(baseline, [], demand_charge_per_kw=-100.0)

    # Negative baseline values
    negative_baseline = baseline.copy()
    negative_baseline.iloc[0] = -5.0
    with pytest.raises(ValueError):
        simulate_energy_scenario(negative_baseline, [])


def test_capping_and_warning_on_excessive_reduction(sample_hourly_baseline):
    """If adjustment attempts to reduce below minimum allowable baseload, cap it and flag warning."""
    baseline = sample_hourly_baseline
    min_baseload = 15.0

    res = simulate_energy_scenario(
        baseline,
        [{"start_hour": 0, "end_hour": 5, "reduction_pct": 90.0}],
        min_allowable_load=min_baseload
    )

    assert (res["scenario_series"] >= min_baseload).all()
    assert res["is_capped_warning"] is True
