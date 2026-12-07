"""Tariff, rooftop solar offset, carbon intensity, and power-quality analytics."""

from typing import Dict, Tuple
import numpy as np
import pandas as pd

# Standard Indian commercial/campus Time-of-Use (ToU) electricity tariff slabs (INR/kWh)
TOU_RATES_INR: Dict[str, float] = {
    "Off-Peak (22:00-06:00)": 6.20,
    "Normal (06:00-17:00)": 8.50,
    "Peak (17:00-22:00)": 11.40,
}

# Contracted demand penalty rate per excess kVA per month (INR)
DEMAND_CHARGE_INR_PER_KVA = 350.0


def classify_tariff_tier(hours: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Map hour-of-day (0-23) to ToU tariff tier label and unit rate (INR/kWh)."""
    h = np.asarray(hours, dtype=int)
    tiers = np.where(
        (h >= 17) & (h < 22),
        "Peak (17:00-22:00)",
        np.where(
            (h >= 6) & (h < 17),
            "Normal (06:00-17:00)",
            "Off-Peak (22:00-06:00)",
        ),
    )
    rates = np.where(
        (h >= 17) & (h < 22),
        TOU_RATES_INR["Peak (17:00-22:00)"],
        np.where(
            (h >= 6) & (h < 17),
            TOU_RATES_INR["Normal (06:00-17:00)"],
            TOU_RATES_INR["Off-Peak (22:00-06:00)"],
        ),
    )
    return tiers, rates


def compute_grid_carbon_intensity(hours: np.ndarray, solar_wm2: np.ndarray) -> np.ndarray:
    """Estimate hourly grid emission factor (kg CO2/kWh).

    Grid carbon intensity drops modestly around midday solar generation hours
    and rises during evening fossil-peaker dispatch (18:00-22:00).
    """
    h = np.asarray(hours, dtype=float)
    solar_norm = np.clip(np.asarray(solar_wm2, dtype=float) / 950.0, 0.0, 1.0)
    evening_peak = np.exp(-0.5 * ((h - 20.0) / 2.2) ** 2)
    intensity = 0.82 - 0.14 * solar_norm + 0.10 * evening_peak
    return np.round(np.clip(intensity, 0.62, 0.96), 4)


def enrich_energy_telemetry(
    df: pd.DataFrame,
    building_profiles: Dict[str, dict],
) -> pd.DataFrame:
    """Attach solar PV generation, net grid load, ToU billing, carbon, and power quality columns."""
    out = df.copy()
    hours = out["hour"].to_numpy()
    solar_wm2 = out["solar_radiation_wm2"].to_numpy()
    temp_c = out["temperature_c"].to_numpy()

    # 1. Rooftop solar PV generation (with thermal derating above 25 C)
    rooftop_kwp = out["building_id"].map(
        {k: float(v.get("rooftop_solar_kwp", 0.0)) for k, v in building_profiles.items()}
    ).fillna(0.0).to_numpy()
    temp_derate = np.clip(1.0 - 0.004 * np.maximum(0.0, temp_c - 25.0), 0.82, 1.0)
    pr = 0.82  # Performance ratio (inverter + wiring + soiling losses)
    solar_kwh = rooftop_kwp * (solar_wm2 / 1000.0) * pr * temp_derate
    out["solar_generation_kwh"] = np.round(np.maximum(0.0, solar_kwh), 2)

    total_kwh = out["total_power_kwh"].to_numpy()
    net_grid = np.maximum(0.0, total_kwh - out["solar_generation_kwh"].to_numpy())
    out["net_grid_kwh"] = np.round(net_grid, 2)
    out["solar_offset_pct"] = np.round(
        np.where(total_kwh > 0, 100.0 * np.minimum(total_kwh, out["solar_generation_kwh"]) / total_kwh, 0.0),
        2,
    )

    # 2. Time-of-Use tariff and billing
    tiers, rates = classify_tariff_tier(hours)
    out["tariff_tier"] = tiers
    out["tariff_rate_inr"] = np.round(rates, 2)
    out["gross_energy_cost_inr"] = np.round(total_kwh * rates, 2)
    out["net_energy_cost_inr"] = np.round(net_grid * rates, 2)
    out["solar_savings_inr"] = np.round(out["gross_energy_cost_inr"] - out["net_energy_cost_inr"], 2)

    # 3. Dynamic grid carbon intensity and emissions
    carbon_factor = compute_grid_carbon_intensity(hours, solar_wm2)
    out["carbon_intensity_kg_kwh"] = carbon_factor
    out["gross_co2_kg"] = np.round(total_kwh * carbon_factor, 2)
    out["net_co2_kg"] = np.round(net_grid * carbon_factor, 2)

    # 4. Electrical power quality & contracted demand (kVA)
    cmd_kva = out["building_id"].map(
        {k: float(v.get("cmd_limit_kva", 250.0)) for k, v in building_profiles.items()}
    ).fillna(250.0).to_numpy()
    out["cmd_limit_kva"] = cmd_kva

    # Power factor degrades slightly during HVAC peaks and significantly during overload/phase faults
    anom_type = out.get("anomaly_type", pd.Series("Normal", index=out.index)).astype(str).to_numpy()
    hvac_share = np.divide(
        out["hvac_power_kwh"].to_numpy(),
        np.maximum(total_kwh, 1.0),
    )
    rng = np.random.default_rng(101)
    pf = 0.965 - 0.045 * np.clip(hvac_share, 0.0, 1.0) + rng.normal(0.0, 0.008, size=len(out))
    pf = np.where(anom_type == "Heavy Equipment Overload", pf - rng.uniform(0.08, 0.14, size=len(out)), pf)
    pf = np.where(anom_type == "Power Phase Loss / Sensor Fault", pf - rng.uniform(0.10, 0.18, size=len(out)), pf)
    pf = np.clip(pf, 0.72, 0.995)
    out["power_factor"] = np.round(pf, 3)

    apparent_kva = net_grid / np.maximum(pf, 0.5)
    out["apparent_power_kva"] = np.round(apparent_kva, 2)
    out["cmd_breach_flag"] = (apparent_kva > cmd_kva).astype(int)

    # 3-phase nominal line voltage (415V) with sag during phase loss anomalies
    voltage = 415.0 + rng.normal(0.0, 3.2, size=len(out))
    voltage = np.where(anom_type == "Power Phase Loss / Sensor Fault", voltage - rng.uniform(22.0, 42.0, size=len(out)), voltage)
    out["voltage_v"] = np.round(np.clip(voltage, 355.0, 435.0), 1)

    sensor_status = np.where(
        anom_type == "Power Phase Loss / Sensor Fault",
        "Phase Sag",
        np.where(
            anom_type == "Heavy Equipment Overload",
            "Overload Alert",
            np.where(pf < 0.85, "Low PF Warning", "OK"),
        ),
    )
    out["sensor_status"] = sensor_status
    return out


def summarize_monthly_billing(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate hourly telemetry into monthly building energy, solar offset, ToU cost, and demand penalties."""
    work = df.copy()
    work["year_month"] = pd.to_datetime(work["timestamp"]).dt.to_period("M").astype(str)
    grouped = work.groupby(["year_month", "building_id"], as_index=False).agg(
        gross_kwh=("total_power_kwh", "sum"),
        solar_kwh=("solar_generation_kwh", "sum"),
        net_grid_kwh=("net_grid_kwh", "sum"),
        gross_cost_inr=("gross_energy_cost_inr", "sum"),
        net_cost_inr=("net_energy_cost_inr", "sum"),
        solar_savings_inr=("solar_savings_inr", "sum"),
        peak_kva=("apparent_power_kva", "max"),
        cmd_limit_kva=("cmd_limit_kva", "first"),
        cmd_breach_hours=("cmd_breach_flag", "sum"),
        avg_power_factor=("power_factor", "mean"),
        net_co2_kg=("net_co2_kg", "sum"),
    )
    grouped["excess_kva"] = np.maximum(0.0, grouped["peak_kva"] - grouped["cmd_limit_kva"])
    grouped["demand_penalty_inr"] = np.round(grouped["excess_kva"] * DEMAND_CHARGE_INR_PER_KVA, 2)
    grouped["total_bill_inr"] = np.round(grouped["net_cost_inr"] + grouped["demand_penalty_inr"], 2)
    grouped["solar_offset_pct"] = np.round(
        np.where(grouped["gross_kwh"] > 0, 100.0 * grouped["solar_kwh"] / grouped["gross_kwh"], 0.0),
        2,
    )
    return grouped.sort_values(["year_month", "building_id"]).reset_index(drop=True)
