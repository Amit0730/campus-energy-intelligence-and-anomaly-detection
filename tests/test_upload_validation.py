"""
Unit Tests for Data Upload Validation Pipeline (FEATURE 2 / Step 1)
Verifies schema enforcement, negative kWh detection and counts,
duplicate detection and deduplication, and < 14 day warnings.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "GitHub_WebApp")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
import numpy as np
import pandas as pd

from src.upload_validation import (
    normalize_column_names,
    check_required_columns,
    check_timestamps,
    check_kwh_values,
    check_duplicates,
    check_data_duration,
    validate_meter_dataframe,
    clean_and_prepare_uploaded_data
)


@pytest.fixture
def valid_meter_df():
    """Generates a valid 15-day hourly meter dataframe for two buildings."""
    dates = pd.date_range("2024-01-01 00:00:00", periods=360, freq="h")
    records = []
    for b_id in ["Building_A", "Building_B"]:
        for d in dates:
            records.append({
                "timestamp": str(d),
                "building_id": b_id,
                "kwh": float(25.0 + 10.0 * np.sin(d.hour / 24.0 * 2 * np.pi)),
                "temperature_c": 22.5
            })
    return pd.DataFrame(records)


def test_valid_file_passes_all_checks(valid_meter_df):
    """A valid file passes all checks."""
    report = validate_meter_dataframe(valid_meter_df)
    assert report["is_valid"] is True
    assert report["overall_status"] == "PASS"
    assert all(c["status"] == "PASS" for c in report["checks"])


def test_missing_required_column_fails(valid_meter_df):
    """A file missing a required column fails with a message naming the column."""
    df_missing_kwh = valid_meter_df.drop(columns=["kwh"])
    report_kwh = validate_meter_dataframe(df_missing_kwh)
    assert report_kwh["is_valid"] is False
    assert report_kwh["overall_status"] == "FAIL"

    req_check = [c for c in report_kwh["checks"] if c["check"] == "Required Columns"][0]
    assert req_check["status"] == "FAIL"
    assert "kwh" in req_check["message"]

    df_missing_bldg = valid_meter_df.drop(columns=["building_id"])
    report_bldg = validate_meter_dataframe(df_missing_bldg)
    assert report_bldg["is_valid"] is False
    req_check_b = [c for c in report_bldg["checks"] if c["check"] == "Required Columns"][0]
    assert "building_id" in req_check_b["message"]


def test_negative_kwh_values_reported_with_correct_count(valid_meter_df):
    """Negative kwh values are reported with the correct count."""
    df_with_negatives = valid_meter_df.copy()
    df_with_negatives.loc[0, "kwh"] = -12.5
    df_with_negatives.loc[5, "kwh"] = -4.0
    df_with_negatives.loc[12, "kwh"] = -0.01
    df_with_negatives.loc[50, "kwh"] = -88.0

    report = validate_meter_dataframe(df_with_negatives)
    assert report["is_valid"] is False
    assert report["overall_status"] == "FAIL"

    kwh_check = [c for c in report["checks"] if c["check"] == "Energy Values (kWh)"][0]
    assert kwh_check["status"] == "FAIL"
    assert "4 negative value(s)" in kwh_check["message"]
    assert kwh_check["details"]["negative_count"] == 4


def test_duplicate_timestamps_detected_and_deduplicated(valid_meter_df):
    """Duplicate timestamps are detected and the first occurrence is kept after deduplication."""
    df_with_dups = valid_meter_df.copy()
    dup_row = df_with_dups.iloc[0:1].copy()
    dup_row["kwh"] = 999.0
    df_with_dups = pd.concat([df_with_dups, dup_row], ignore_index=True)

    report = validate_meter_dataframe(df_with_dups)
    dup_check = [c for c in report["checks"] if c["check"] == "Duplicate Records"][0]
    assert dup_check["status"] == "WARNING"
    assert dup_check["details"]["duplicate_count"] == 1

    cleaned = clean_and_prepare_uploaded_data(df_with_dups, deduplicate=True)
    first_row_kwh = cleaned.iloc[0]["total_power_kwh"]
    assert first_row_kwh != 999.0
    assert len(cleaned) == len(valid_meter_df)


def test_fewer_than_14_days_triggers_warning():
    """A building with fewer than 14 days triggers the warning."""
    dates = pd.date_range("2024-01-01 00:00:00", periods=120, freq="h")
    df_short = pd.DataFrame({
        "timestamp": dates,
        "building_id": "Short_Facility",
        "kwh": 40.0
    })

    report = validate_meter_dataframe(df_short)
    dur_check = [c for c in report["checks"] if c["check"] == "Data Duration"][0]
    assert dur_check["status"] == "WARNING"
    assert "Short_Facility" in dur_check["message"]
    assert "< 14 days" in dur_check["message"]
