"""Data Upload Validation Pipeline for hourly building electricity meter CSVs."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ("timestamp", "building_id", "kwh")


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize whitespace and lowercase column names while preserving values."""
    out = df.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]
    return out


def check_required_columns(df: pd.DataFrame) -> Dict[str, Any]:
    """Check presence of timestamp, building_id, and kwh columns."""
    norm = normalize_column_names(df)
    missing = [c for c in REQUIRED_COLUMNS if c not in norm.columns]
    if missing:
        return {
            "check": "Required Columns",
            "status": "FAIL",
            "message": f"Missing required column(s): {', '.join(missing)}",
            "details": {"missing_columns": missing},
        }
    return {
        "check": "Required Columns",
        "status": "PASS",
        "message": "All required columns (timestamp, building_id, kwh) present.",
        "details": {"missing_columns": []},
    }


def check_timestamps(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate parseable timestamps."""
    norm = normalize_column_names(df)
    if "timestamp" not in norm.columns:
        return {"check": "Timestamps", "status": "FAIL", "message": "Missing timestamp column.", "details": {}}
    parsed = pd.to_datetime(norm["timestamp"], errors="coerce")
    bad = int(parsed.isna().sum())
    if bad > 0:
        return {"check": "Timestamps", "status": "FAIL", "message": f"Found {bad} unparseable timestamp(s).", "details": {"invalid_count": bad}}
    return {"check": "Timestamps", "status": "PASS", "message": "All timestamps parsed cleanly.", "details": {"invalid_count": 0}}


def check_kwh_values(df: pd.DataFrame) -> Dict[str, Any]:
    """Check kWh values are numeric, finite, and non-negative."""
    norm = normalize_column_names(df)
    if "kwh" not in norm.columns:
        return {"check": "Energy Values (kWh)", "status": "FAIL", "message": "Missing kwh column.", "details": {"negative_count": 0}}
    vals = pd.to_numeric(norm["kwh"], errors="coerce")
    neg_count = int((vals < 0).sum())
    nan_count = int((~np.isfinite(vals)).sum())
    if neg_count > 0 or nan_count > 0:
        return {
            "check": "Energy Values (kWh)",
            "status": "FAIL",
            "message": f"Detected {neg_count} negative value(s) and {nan_count} non-finite value(s) in kwh.",
            "details": {"negative_count": neg_count, "nan_count": nan_count},
        }
    return {"check": "Energy Values (kWh)", "status": "PASS", "message": "All kWh values are valid and non-negative.", "details": {"negative_count": 0, "nan_count": 0}}


def check_duplicates(df: pd.DataFrame) -> Dict[str, Any]:
    """Check duplicate (building_id, timestamp) records."""
    norm = normalize_column_names(df)
    if not {"building_id", "timestamp"}.issubset(norm.columns):
        return {"check": "Duplicate Records", "status": "PASS", "message": "Skipped duplicate check.", "details": {"duplicate_count": 0}}
    dup_count = int(norm.duplicated(subset=["building_id", "timestamp"]).sum())
    if dup_count > 0:
        return {
            "check": "Duplicate Records",
            "status": "WARNING",
            "message": f"Found {dup_count} duplicate (building_id, timestamp) record(s).",
            "details": {"duplicate_count": dup_count},
        }
    return {"check": "Duplicate Records", "status": "PASS", "message": "No duplicate building/timestamp records.", "details": {"duplicate_count": 0}}


def check_data_duration(df: pd.DataFrame, min_days: int = 14) -> Dict[str, Any]:
    """Warn if any building has fewer than min_days of hourly history."""
    norm = normalize_column_names(df)
    if not {"building_id", "timestamp"}.issubset(norm.columns):
        return {"check": "Data Duration", "status": "PASS", "message": "Skipped duration check.", "details": {}}
    norm["timestamp"] = pd.to_datetime(norm["timestamp"], errors="coerce")
    short_buildings = []
    for b_id, grp in norm.groupby("building_id"):
        ts = grp["timestamp"].dropna()
        span_days = (ts.max() - ts.min()).total_seconds() / 86400.0 if len(ts) > 1 else 0.0
        if span_days < min_days:
            short_buildings.append(f"{b_id} ({span_days:.1f} days < {min_days} days)")
    if short_buildings:
        return {
            "check": "Data Duration",
            "status": "WARNING",
            "message": f"Short duration (< {min_days} days) for: {', '.join(short_buildings)}.",
            "details": {"short_buildings": short_buildings},
        }
    return {"check": "Data Duration", "status": "PASS", "message": f"All buildings span >= {min_days} days.", "details": {"short_buildings": []}}


def validate_meter_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    """Run all upload schema, range, duplicate, and duration checks."""
    checks: List[Dict[str, Any]] = [
        check_required_columns(df),
        check_timestamps(df),
        check_kwh_values(df),
        check_duplicates(df),
        check_data_duration(df),
    ]
    statuses = [c["status"] for c in checks]
    has_fail = "FAIL" in statuses
    overall = "FAIL" if has_fail else ("WARNING" if "WARNING" in statuses else "PASS")
    return {"is_valid": not has_fail, "overall_status": overall, "checks": checks}


def clean_and_prepare_uploaded_data(df: pd.DataFrame, deduplicate: bool = True) -> pd.DataFrame:
    """Normalize uploaded meter DataFrame into canonical total_power_kwh format."""
    out = normalize_column_names(df)
    out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce")
    out["total_power_kwh"] = pd.to_numeric(out["kwh"], errors="coerce")
    if deduplicate and {"building_id", "timestamp"}.issubset(out.columns):
        out = out.drop_duplicates(subset=["building_id", "timestamp"], keep="first")
    return out.sort_values(["building_id", "timestamp"]).reset_index(drop=True)
