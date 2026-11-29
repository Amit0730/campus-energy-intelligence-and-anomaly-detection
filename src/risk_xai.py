"""Legacy risk scoring, phantom baseload audit, peak shaving, and fault simulation."""

from typing import Any, Dict, Union
import numpy as np
import pandas as pd

from src.data_pipeline import CAMPUS_FACILITIES


def calculate_building_risk_scores(df: pd.DataFrame, anom_flags: Union[np.ndarray, pd.Series]) -> pd.DataFrame:
    """Compute bounded 0-100 Energy Risk Index per campus facility."""
    work = df.copy()
    work["_anom_flag"] = np.asarray(anom_flags, dtype=int)
    rows = []
    for building_id, grp in work.groupby("building_id"):
        profile = CAMPUS_FACILITIES.get(building_id, {})
        anom_rate_pct = float(grp["_anom_flag"].mean() * 100.0)
        anom_component = min(100.0, anom_rate_pct * 8.0)

        p99 = float(np.percentile(grp["total_power_kwh"], 99))
        conn_load = float(profile.get("connected_load_kw", max(p99, 100.0)))
        peak_ratio = p99 / max(conn_load, 1.0)
        peak_component = min(100.0, max(0.0, peak_ratio * 100.0))

        hours = pd.to_datetime(grp["timestamp"]).dt.hour
        night = grp[(hours >= 0) & (hours <= 4)]["total_power_kwh"]
        day = grp[(hours >= 10) & (hours <= 16)]["total_power_kwh"]
        day_mean = float(day.mean()) if len(day) and day.mean() > 0 else float(grp["total_power_kwh"].mean())
        night_mean = float(night.mean()) if len(night) else float(grp["total_power_kwh"].min())
        baseload_ratio = night_mean / max(day_mean, 1.0)
        baseload_component = min(100.0, max(0.0, baseload_ratio * 100.0))

        risk_score = float(np.clip(0.40 * anom_component + 0.35 * peak_component + 0.25 * baseload_component, 0.0, 100.0))
        status = "Critical" if risk_score >= 70.0 else ("Elevated" if risk_score >= 40.0 else "Normal")

        rows.append(
            {
                "building_id": building_id,
                "Building": building_id.replace("_", " "),
                "Type": str(grp["building_type"].iloc[0]) if "building_type" in grp.columns else profile.get("type", "Academic"),
                "Area (m²)": int(grp["area_sqm"].iloc[0]) if "area_sqm" in grp.columns else int(profile.get("area_sqm", 10000)),
                "P99 Peak (kW)": round(p99, 2),
                "Baseload Ratio": round(baseload_ratio, 3),
                "Risk Score": round(risk_score, 1),
                "Status": status,
            }
        )
    return pd.DataFrame(rows).sort_values("Risk Score", ascending=False).reset_index(drop=True)


def audit_phantom_baseload(df: pd.DataFrame, threshold: float = 0.35) -> pd.DataFrame:
    """Audit overnight baseload (00:00-04:00) relative to daytime peak (10:00-16:00) per building."""
    rows = []
    for building_id, grp in df.groupby("building_id"):
        hours = pd.to_datetime(grp["timestamp"]).dt.hour
        night = grp[(hours >= 0) & (hours <= 4)]["total_power_kwh"]
        day = grp[(hours >= 10) & (hours <= 16)]["total_power_kwh"]
        night_mean = float(night.mean()) if len(night) else float(grp["total_power_kwh"].min())
        day_peak = float(day.max()) if len(day) and day.max() > 0 else float(grp["total_power_kwh"].max())
        ratio = night_mean / max(day_peak, 1e-6)
        rows.append(
            {
                "building_id": building_id,
                "Building": building_id.replace("_", " "),
                "Night Baseload (kWh)": round(night_mean, 2),
                "Daytime Peak (kWh)": round(day_peak, 2),
                "Baseload Ratio": round(ratio, 3),
                "Flags Vampire Load": bool(ratio > threshold),
            }
        )
    return pd.DataFrame(rows).sort_values("Baseload Ratio", ascending=False).reset_index(drop=True)


def simulate_peak_shaving(
    b_df: pd.DataFrame,
    shift_pct: float = 0.20,
    peak_start: int = 14,
    peak_end: int = 17,
    offpeak_start: int = 1,
    offpeak_end: int = 4,
    demand_charge_per_kw: float = 350.0,
) -> Dict[str, float]:
    """Simulate shifting flexible peak-hour load into off-peak night hours."""
    work = b_df.copy()
    hours = pd.to_datetime(work["timestamp"]).dt.hour
    power = work["total_power_kwh"].to_numpy(dtype=float).copy()
    original_peak = float(np.max(power))

    peak_mask = (hours >= peak_start) & (hours <= peak_end)
    offpeak_mask = (hours >= offpeak_start) & (hours <= offpeak_end)
    shiftable = power[peak_mask] * float(np.clip(shift_pct, 0.0, 0.8))
    total_shifted = float(np.sum(shiftable))
    power[peak_mask] -= shiftable
    if offpeak_mask.any():
        power[offpeak_mask] += total_shifted / int(offpeak_mask.sum())

    new_peak = float(np.max(power))
    peak_red = max(0.0, original_peak - new_peak)
    return {
        "original_peak_kw": round(original_peak, 2),
        "new_peak_kw": round(new_peak, 2),
        "peak_reduction_kw": round(peak_red, 2),
        "demand_savings_monthly_inr": round(peak_red * demand_charge_per_kw, 2),
        "total_shifted_kwh": round(total_shifted, 2),
    }


def simulate_fault_injection(
    b_df: pd.DataFrame,
    fault_type: str = "hvac_stuck",
    multiplier: float = 1.45,
) -> pd.DataFrame:
    """Inject a synthetic fault into a copy of building telemetry for risk testing."""
    out = b_df.copy()
    hours = pd.to_datetime(out["timestamp"]).dt.hour
    if fault_type == "hvac_stuck":
        mask = (hours >= 0) & (hours <= 5)
    else:
        mask = (hours >= 12) & (hours <= 16)
    out.loc[mask, "total_power_kwh"] = np.round(out.loc[mask, "total_power_kwh"] * multiplier, 2)
    out.loc[mask, "is_anomaly"] = 1
    return out


def calculate_energy_costs_and_carbon(df: pd.DataFrame, co2_factor: float = 0.71) -> Dict[str, float]:
    """Compute aggregate ToU energy cost and Scope-2 carbon footprint."""
    hours = pd.to_datetime(df["timestamp"]).dt.hour.to_numpy()
    rates = np.where((hours >= 17) & (hours <= 22), 11.4, np.where((hours >= 6) & (hours < 17), 8.5, 6.2))
    kwh = df["total_power_kwh"].to_numpy(dtype=float)
    return {
        "total_kwh": round(float(np.sum(kwh)), 2),
        "total_cost_inr": round(float(np.sum(kwh * rates)), 2),
        "total_co2_kg": round(float(np.sum(kwh) * co2_factor), 2),
    }
