"""Data quality audit, train/test distribution drift analysis, and feature dictionary."""

from typing import Dict, List
import numpy as np
import pandas as pd
from scipy import stats


FEATURE_DICTIONARY: List[Dict[str, str]] = [
    {"Feature": "timestamp", "Category": "Index", "Unit": "YYYY-MM-DD HH:MM", "Description": "Hourly meter interval timestamp"},
    {"Feature": "building_id", "Category": "Metadata", "Unit": "categorical", "Description": "Unique campus facility identifier"},
    {"Feature": "building_type", "Category": "Metadata", "Unit": "categorical", "Description": "Facility functional category (Academic, Library, Residential, Research, etc.)"},
    {"Feature": "area_sqm", "Category": "Metadata", "Unit": "m^2", "Description": "Gross conditioned floor area used for EUI normalization"},
    {"Feature": "total_power_kwh", "Category": "Target / Meter", "Unit": "kWh", "Description": "Gross hourly building electricity consumption"},
    {"Feature": "hvac_power_kwh", "Category": "Sub-Metering", "Unit": "kWh", "Description": "HVAC chiller, AHU, and ventilation hourly electricity draw"},
    {"Feature": "lighting_power_kwh", "Category": "Sub-Metering", "Unit": "kWh", "Description": "Interior and facade lighting sub-meter load"},
    {"Feature": "equipment_power_kwh", "Category": "Sub-Metering", "Unit": "kWh", "Description": "Plug loads, IT racks, lab instruments, and kitchen equipment"},
    {"Feature": "solar_generation_kwh", "Category": "Solar & Grid", "Unit": "kWh", "Description": "On-site rooftop PV output after thermal derating"},
    {"Feature": "net_grid_kwh", "Category": "Solar & Grid", "Unit": "kWh", "Description": "Net utility grid import after rooftop solar self-consumption"},
    {"Feature": "solar_offset_pct", "Category": "Solar & Grid", "Unit": "%", "Description": "Share of building load offset by on-site rooftop PV"},
    {"Feature": "tariff_tier", "Category": "Tariff & Cost", "Unit": "categorical", "Description": "Time-of-Use pricing slab (Off-Peak, Normal, Peak)"},
    {"Feature": "tariff_rate_inr", "Category": "Tariff & Cost", "Unit": "INR/kWh", "Description": "Applicable ToU unit electricity tariff rate"},
    {"Feature": "net_energy_cost_inr", "Category": "Tariff & Cost", "Unit": "INR", "Description": "Net hourly utility energy charge after solar offset"},
    {"Feature": "carbon_intensity_kg_kwh", "Category": "Carbon", "Unit": "kg CO2/kWh", "Description": "Dynamic hourly grid emission factor"},
    {"Feature": "net_co2_kg", "Category": "Carbon", "Unit": "kg CO2", "Description": "Net hourly carbon emissions from grid electricity import"},
    {"Feature": "power_factor", "Category": "Power Quality", "Unit": "ratio (0-1)", "Description": "Ratio of real power (kW) to apparent power (kVA)"},
    {"Feature": "apparent_power_kva", "Category": "Power Quality", "Unit": "kVA", "Description": "Apparent electrical demand used for Contracted Maximum Demand (CMD) checks"},
    {"Feature": "voltage_v", "Category": "Power Quality", "Unit": "Volts", "Description": "Nominal 415V three-phase line voltage"},
    {"Feature": "sensor_status", "Category": "Power Quality", "Unit": "categorical", "Description": "Meter telemetry health status (OK, Low PF Warning, Overload Alert, Phase Sag)"},
    {"Feature": "temperature_c", "Category": "Weather", "Unit": "deg C", "Description": "Outdoor dry-bulb ambient air temperature"},
    {"Feature": "humidity_pct", "Category": "Weather", "Unit": "%", "Description": "Outdoor relative humidity"},
    {"Feature": "solar_radiation_wm2", "Category": "Weather", "Unit": "W/m^2", "Description": "Global horizontal solar irradiance"},
    {"Feature": "wind_speed_ms", "Category": "Weather", "Unit": "m/s", "Description": "Surface wind speed affecting convective envelope heat loss"},
    {"Feature": "cooling_degree_hours", "Category": "Thermal Index", "Unit": "deg C-hr", "Description": "max(0, temperature_c - 22.0) cooling thermal load driver"},
    {"Feature": "heating_degree_hours", "Category": "Thermal Index", "Unit": "deg C-hr", "Description": "max(0, 16.0 - temperature_c) heating thermal load driver"},
    {"Feature": "heat_index_c", "Category": "Thermal Index", "Unit": "deg C", "Description": "Rothfusz non-linear apparent temperature combining temp & humidity"},
    {"Feature": "occupancy_rate", "Category": "Calendar & Occ", "Unit": "ratio (0-1)", "Description": "Estimated normalized building occupancy"},
    {"Feature": "is_exam_week", "Category": "Calendar & Occ", "Unit": "binary", "Description": "Indicator for campus mid-term or end-term examination window"},
    {"Feature": "is_vacation", "Category": "Calendar & Occ", "Unit": "binary", "Description": "Indicator for summer or winter academic recess"},
    {"Feature": "is_holiday", "Category": "Calendar & Occ", "Unit": "binary", "Description": "Indicator for official campus holiday"},
    {"Feature": "power_lag_24h", "Category": "Autoregressive", "Unit": "kWh", "Description": "Same-hour electricity consumption 24 hours prior"},
    {"Feature": "power_lag_168h", "Category": "Autoregressive", "Unit": "kWh", "Description": "Same-hour electricity consumption 7 days (168h) prior"},
    {"Feature": "power_rolling_mean_24h", "Category": "Rolling Stats", "Unit": "kWh", "Description": "Trailing 24-hour mean electricity demand (strictly past-looking)"},
    {"Feature": "power_rolling_std_168h", "Category": "Rolling Stats", "Unit": "kWh", "Description": "Trailing 7-day demand volatility (standard deviation)"},
]


def get_feature_dictionary_df() -> pd.DataFrame:
    """Return the documented schema and feature dictionary DataFrame."""
    return pd.DataFrame(FEATURE_DICTIONARY)


def compute_psi(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    """Calculate Population Stability Index (PSI) between reference and current samples."""
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    ref = ref[np.isfinite(ref)]
    cur = cur[np.isfinite(cur)]
    if len(ref) < 20 or len(cur) < 20:
        return 0.0
    quantiles = np.linspace(0.0, 1.0, bins + 1)
    edges = np.unique(np.quantile(ref, quantiles))
    if len(edges) < 3:
        return 0.0
    edges[0] = -np.inf
    edges[-1] = np.inf
    ref_counts = np.histogram(ref, bins=edges)[0] / len(ref)
    cur_counts = np.histogram(cur, bins=edges)[0] / len(cur)
    eps = 1e-4
    ref_pct = np.clip(ref_counts, eps, None)
    cur_pct = np.clip(cur_counts, eps, None)
    psi = np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct))
    return round(float(psi), 4)


def compute_dataset_quality_audit(df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-building data completeness, health, and telemetry summary."""
    rows = []
    for building_id, g in df.groupby("building_id"):
        g_sorted = g.sort_values("timestamp")
        ts = pd.to_datetime(g_sorted["timestamp"])
        expected_hours = int((ts.max() - ts.min()).total_seconds() // 3600) + 1 if len(ts) > 1 else len(ts)
        completeness = 100.0 * len(g) / max(expected_hours, 1)
        row = {
            "Building": building_id.replace("_", " "),
            "Records": int(len(g)),
            "Completeness (%)": round(min(100.0, completeness), 2),
            "Missing Values": int(g.isna().sum().sum()),
            "Duplicate Timestamps": int(ts.duplicated().sum()),
            "Zero-Load Hours": int((g["total_power_kwh"] <= 0).sum()),
            "Ground-Truth Anomalies": int(g["is_anomaly"].sum()) if "is_anomaly" in g else 0,
        }
        if "power_factor" in g:
            row["Avg Power Factor"] = round(float(g["power_factor"].mean()), 3)
            row["Low PF Hours (<0.85)"] = int((g["power_factor"] < 0.85).sum())
        if "cmd_breach_flag" in g:
            row["CMD Breach Hours"] = int(g["cmd_breach_flag"].sum())
        if "solar_offset_pct" in g:
            row["Avg Solar Offset (%)"] = round(float(g["solar_offset_pct"].mean()), 1)
        rows.append(row)
    return pd.DataFrame(rows).sort_values("Building").reset_index(drop=True)


def compute_train_test_drift(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    features: List[str],
) -> pd.DataFrame:
    """Evaluate feature distribution drift between chronological train and test splits."""
    rows = []
    for feat in features:
        if feat not in train_df.columns or feat not in test_df.columns:
            continue
        tr = pd.to_numeric(train_df[feat], errors="coerce").dropna().to_numpy()
        te = pd.to_numeric(test_df[feat], errors="coerce").dropna().to_numpy()
        if len(tr) < 10 or len(te) < 10:
            continue
        ks_stat, ks_p = stats.ks_2samp(tr, te)
        psi = compute_psi(tr, te)
        status = "Significant Drift" if psi >= 0.25 else ("Moderate Shift" if psi >= 0.10 else "Stable")
        rows.append(
            {
                "Feature": feat,
                "Train Mean": round(float(np.mean(tr)), 3),
                "Test Mean": round(float(np.mean(te)), 3),
                "Train Std": round(float(np.std(tr)), 3),
                "Test Std": round(float(np.std(te)), 3),
                "PSI": psi,
                "KS Stat": round(float(ks_stat), 4),
                "KS p-value": round(float(ks_p), 4),
                "Drift Status": status,
            }
        )
    return pd.DataFrame(rows).sort_values("PSI", ascending=False).reset_index(drop=True)
