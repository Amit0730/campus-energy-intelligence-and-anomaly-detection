"""Legacy-compatible deterministic campus dataset and feature pipeline."""

from typing import Dict
import numpy as np
import pandas as pd

from src.data_generator import BUILDING_PROFILES, generate_weather_series

CAMPUS_FACILITIES: Dict[str, dict] = BUILDING_PROFILES


def generate_deterministic_campus_dataset(
    start_date: str = "2024-01-01 00:00:00",
    end_date: str = "2024-12-31 23:00:00",
    seed: int = 42,
    anomaly_rate: float = 0.025,
) -> pd.DataFrame:
    """Generate deterministic multi-building hourly campus dataset with legacy sub-meter fields."""
    rng = np.random.default_rng(seed)
    date_range = pd.date_range(start=start_date, end=end_date, freq="h")
    weather_df = generate_weather_series(date_range, seed=seed)
    weather_df["temperature_c"] = np.clip(weather_df["temperature_c"], 5.0, 50.0)

    records = []
    for building_id, profile in CAMPUS_FACILITIES.items():
        b_df = weather_df.copy()
        b_df["building_id"] = building_id
        b_df["building_type"] = profile["type"]
        b_df["area_sqm"] = float(profile["area_sqm"])

        ts = b_df["timestamp"]
        h = ts.dt.hour.to_numpy()
        dow = ts.dt.dayofweek.to_numpy()
        doy = ts.dt.dayofyear.to_numpy()
        b_df["hour"] = h
        b_df["day_of_week"] = dow
        b_df["day_name"] = ts.dt.day_name()
        b_df["month"] = ts.dt.month
        b_df["is_weekend"] = (dow >= 5).astype(int)

        is_exam = (((doy >= 65) & (doy <= 75)) | ((doy >= 125) & (doy <= 140)) | ((doy >= 275) & (doy <= 285))).astype(int)
        is_vacation = (((doy >= 152) & (doy <= 201)) | (doy >= 354) | (doy <= 5)).astype(int)
        is_holiday = np.isin(doy, [26, 75, 105, 227, 275, 305, 359]).astype(int)
        b_df["is_exam_week"] = is_exam
        b_df["is_vacation"] = is_vacation
        b_df["is_holiday"] = is_holiday
        b_df["schedule_type"] = np.select(
            [is_holiday == 1, is_exam == 1, is_vacation == 1, b_df["is_weekend"].to_numpy() == 1],
            ["Holiday", "Exam", "Vacation", "Weekend"],
            default="Regular",
        )

        btype = profile["type"]
        if btype == "Academic":
            occ = np.where((h >= 8) & (h <= 17), 0.8 * np.sin(np.pi * (h - 8) / 9), 0.05)
        elif btype == "Library":
            occ = np.where((h >= 7) & (h <= 23), 0.45 + 0.4 * np.sin(np.pi * (h - 7) / 16), 0.08)
        elif btype == "Residential":
            occ = np.where((h >= 18) | (h <= 8), 0.85, 0.25)
        elif btype == "Commercial":
            occ = np.clip(
                np.exp(-0.5 * ((h - 8.0) / 1.0) ** 2) * 0.85
                + np.exp(-0.5 * ((h - 13.0) / 1.2) ** 2) * 0.95
                + np.exp(-0.5 * ((h - 20.0) / 1.2) ** 2) * 0.90,
                0.03,
                1.0,
            )
        elif btype == "Research":
            occ = np.where((h >= 9) & (h <= 20), 0.78, 0.56)
        elif btype == "Recreation":
            occ = np.clip(
                np.exp(-0.5 * ((h - 7.5) / 1.3) ** 2) * 0.65
                + np.exp(-0.5 * ((h - 18.5) / 1.8) ** 2) * 0.90,
                0.05,
                1.0,
            )
        else:
            occ = np.where((h >= 9) & (h <= 17), 0.75, 0.05)

        occ = np.where(b_df["is_weekend"].to_numpy() == 1, occ * profile["weekend_factor"] / max(profile["weekend_factor"], 1.0), occ)
        occ = np.clip(occ + rng.normal(0, 0.03, size=len(b_df)), 0.01, 1.0)
        b_df["occupancy_rate"] = np.round(occ, 3)

        cdd = np.maximum(0.0, b_df["temperature_c"].to_numpy() - 18.33)
        baseload = np.full(len(b_df), profile["base_load_kw"] * 0.65)
        hvac = profile["base_load_kw"] * profile["hvac_sensitivity"] + cdd * (profile["area_sqm"] / 1000.0) * 0.42 * (0.3 + 0.7 * occ)
        lighting_plug = (
            profile["base_load_kw"] * 0.45
            + occ * (profile["area_sqm"] / 1000.0) * 3.1
            + rng.normal(0, 1.0, size=len(b_df))
        )
        lighting_plug = np.maximum(1.0, lighting_plug)
        total = np.maximum(baseload, baseload + hvac + lighting_plug)

        solar_kwp = float(profile.get("rooftop_solar_kwp", 60.0))
        solar_gen = np.maximum(0.0, solar_kwp * (b_df["solar_radiation_wm2"].to_numpy() / 1000.0) * 0.82)

        b_df["baseload_kwh"] = np.round(baseload, 2)
        b_df["hvac_load_kwh"] = np.round(hvac, 2)
        b_df["lighting_plug_kwh"] = np.round(lighting_plug, 2)
        b_df["hvac_power_kwh"] = b_df["hvac_load_kwh"]
        b_df["lighting_power_kwh"] = np.round(lighting_plug * 0.45, 2)
        b_df["equipment_power_kwh"] = np.round(lighting_plug * 0.55, 2)
        b_df["total_power_kwh"] = np.round(total, 2)
        b_df["solar_generation_kwh"] = np.round(solar_gen, 2)
        b_df["net_grid_load_kwh"] = np.round(np.maximum(0.0, total - solar_gen), 2)
        b_df["is_anomaly"] = 0
        b_df["injected_fault"] = "None"
        b_df["anomaly_type"] = "Normal"

        n_anom = max(1, int(len(b_df) * anomaly_rate))
        anom_idx = rng.choice(len(b_df), size=n_anom, replace=False)
        for idx in anom_idx:
            surge = float(profile["base_load_kw"] * rng.uniform(1.8, 3.5))
            b_df.iat[idx, b_df.columns.get_loc("is_anomaly")] = 1
            b_df.iat[idx, b_df.columns.get_loc("injected_fault")] = "HVAC_Overload"
            b_df.iat[idx, b_df.columns.get_loc("anomaly_type")] = "Off-Hours HVAC Leakage"
            b_df.iat[idx, b_df.columns.get_loc("hvac_load_kwh")] += round(surge, 2)
            b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] += round(surge, 2)
            b_df.iat[idx, b_df.columns.get_loc("net_grid_load_kwh")] = round(
                max(0.0, b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] - b_df.iat[idx, b_df.columns.get_loc("solar_generation_kwh")]),
                2,
            )

        records.append(b_df)

    return pd.concat(records, ignore_index=True).sort_values(["timestamp", "building_id"]).reset_index(drop=True)


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute cyclical encodings, cooling degree days, and strictly past-shifted lags/rolling stats."""
    data = df.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"])
    data.sort_values(["building_id", "timestamp"], inplace=True)
    data.reset_index(drop=True, inplace=True)

    hour = data["timestamp"].dt.hour.to_numpy()
    dow = data["timestamp"].dt.dayofweek.to_numpy()
    month = data["timestamp"].dt.month.to_numpy()
    data["hour"] = hour
    data["day_of_week"] = dow
    data["month"] = month

    data["hour_sin"] = np.round(np.sin(2 * np.pi * hour / 24.0), 4)
    data["hour_cos"] = np.round(np.cos(2 * np.pi * hour / 24.0), 4)
    data["dow_sin"] = np.round(np.sin(2 * np.pi * dow / 7.0), 4)
    data["dow_cos"] = np.round(np.cos(2 * np.pi * dow / 7.0), 4)
    data["month_sin"] = np.round(np.sin(2 * np.pi * (month - 1) / 12.0), 4)
    data["month_cos"] = np.round(np.cos(2 * np.pi * (month - 1) / 12.0), 4)

    temp = data["temperature_c"].to_numpy()
    data["cdd"] = np.round(np.maximum(0.0, temp - 18.33), 3)
    data["cooling_degree_hours"] = np.round(np.maximum(0.0, temp - 22.0), 3)

    grouped = data.groupby("building_id")
    for lag in (1, 2, 24, 48, 168):
        data[f"power_lag_{lag}h"] = grouped["total_power_kwh"].shift(lag)

    shifted = grouped["total_power_kwh"].shift(1)
    data["power_rolling_mean_24h"] = shifted.groupby(data["building_id"]).transform(
        lambda s: s.rolling(24, min_periods=1).mean()
    )
    data["power_rolling_std_24h"] = shifted.groupby(data["building_id"]).transform(
        lambda s: s.rolling(24, min_periods=1).std().fillna(0.0)
    )

    lag_cols = [c for c in data.columns if "lag" in c or "rolling" in c]
    data[lag_cols] = data.groupby("building_id")[lag_cols].bfill().ffill().fillna(0.0)
    return data
