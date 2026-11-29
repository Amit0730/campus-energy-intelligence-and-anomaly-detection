"""
Unit tests for the risk score sensitivity analysis module.
Verifies identical component score contracts, weight renormalization sum to 1.0,
baseline rank bounds, and strict dominant building rank invariant.
"""

import sys
import os
import math
import pytest
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "GitHub_WebApp")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.sensitivity import (
    DEFAULT_WEIGHTS,
    LABEL_STABLE,
    LABEL_MODERATE,
    LABEL_SENSITIVE,
    get_stability_label,
    renormalize_weights,
    generate_weight_variations,
    compute_building_scores,
    analyze_risk_sensitivity,
)


def test_identical_components_equal_score_and_zero_range():
    """Verifies that identical component values yield equal scores and 0 rank range."""
    equal_weights = {
        "anomaly_rate": 1.0 / 3.0,
        "peak_exceedance": 1.0 / 3.0,
        "baseload_ratio": 1.0 / 3.0,
    }
    df = pd.DataFrame({
        "building": ["Building_A", "Building_B", "Building_C"],
        "anomaly_rate": [50.0, 50.0, 50.0],
        "peak_exceedance": [50.0, 50.0, 50.0],
        "baseload_ratio": [50.0, 50.0, 50.0],
    })

    result = analyze_risk_sensitivity(df, base_weights=equal_weights)
    table = result["summary_table"]

    assert len(table) == 3
    for _, row in table.iterrows():
        assert row["rank_range"] == 0
        assert row["best_rank"] == row["worst_rank"]
        assert row["stability_label"] == LABEL_STABLE


def test_renormalized_weights_sum_to_one():
    """Verifies that renormalized weights always sum to 1.0 within float tolerance."""
    weights = {"w1": 0.5, "w2": 0.3, "w3": 0.2}
    factors = [0.1, 0.5, 1.0, 1.5, 2.0, 10.0]

    for key in weights:
        for factor in factors:
            renorm = renormalize_weights(weights, key, factor)
            total = sum(renorm.values())
            assert math.isclose(total, 1.0, rel_tol=1e-6, abs_tol=1e-6)
            for v in renorm.values():
                assert v >= 0.0


def test_baseline_rank_within_best_and_worst():
    """Verifies that baseline rank is bounded between best and worst rank."""
    df = pd.DataFrame({
        "building": ["Facility_Alpha", "Facility_Beta", "Facility_Gamma", "Facility_Delta"],
        "anomaly_rate": [80.0, 30.0, 60.0, 10.0],
        "peak_exceedance": [20.0, 90.0, 40.0, 70.0],
        "baseload_ratio": [50.0, 40.0, 85.0, 30.0],
    })

    result = analyze_risk_sensitivity(df)
    table = result["summary_table"]

    for _, row in table.iterrows():
        assert row["best_rank"] <= row["baseline_rank"]
        assert row["baseline_rank"] <= row["worst_rank"]
        assert row["rank_range"] == row["worst_rank"] - row["best_rank"]


def test_dominant_building_rank_one_in_every_variation():
    """Verifies that a building dominating on every component remains rank 1 throughout."""
    df = pd.DataFrame({
        "building": ["Dominant_Building", "Building_Low_1", "Building_Low_2"],
        "anomaly_rate": [95.0, 20.0, 15.0],
        "peak_exceedance": [90.0, 25.0, 10.0],
        "baseload_ratio": [85.0, 30.0, 20.0],
    })

    result = analyze_risk_sensitivity(df)
    table = result["summary_table"]

    dom_row = table[table["building"] == "Dominant_Building"].iloc[0]
    assert dom_row["baseline_rank"] == 1
    assert dom_row["best_rank"] == 1
    assert dom_row["worst_rank"] == 1
    assert dom_row["rank_range"] == 0
    assert dom_row["stability_label"] == LABEL_STABLE


def test_stability_labels():
    """Verifies the stability threshold labels."""
    assert get_stability_label(0) == LABEL_STABLE
    assert get_stability_label(1) == LABEL_STABLE
    assert get_stability_label(2) == LABEL_MODERATE
    assert get_stability_label(3) == LABEL_MODERATE
    assert get_stability_label(4) == LABEL_SENSITIVE
    assert get_stability_label(6) == LABEL_SENSITIVE


def test_empty_dataframe_raises():
    """Verifies that empty DataFrame raises ValueError."""
    with pytest.raises(ValueError, match="Input components DataFrame is empty"):
        analyze_risk_sensitivity(pd.DataFrame())


def test_missing_building_column_raises():
    """Verifies that missing building column raises ValueError."""
    df = pd.DataFrame({"anomaly_rate": [10.0]})
    with pytest.raises(ValueError, match="Building column 'building' not found"):
        analyze_risk_sensitivity(df)
