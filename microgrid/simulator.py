"""Smart Campus Microgrid State & Baseline Profile Builder."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd

from backend.analytics_store import AnalyticsStore


def build_microgrid_horizon_profile(
    horizon_hours: int = 24,
    solar_scale: float = 1.0,
) -> Dict[str, Any]:
    """Extract a realistic hourly campus aggregate load, solar PV, ToU tariff, and carbon profile."""
    store = AnalyticsStore()
    rows = store.query_hourly_slice("synthetic", building_id="all", limit=horizon_hours * 8)
    if not rows:
        hours = np.arange(horizon_hours) % 24
        base_load = 420.0 + 180.0 * np.sin(np.pi * np.clip(hours - 6, 0, 14) / 14.0)
        solar = np.where((hours >= 6) & (hours <= 18), 320.0 * np.sin(np.pi * (hours - 6) / 12.0), 0.0) * solar_scale
    else:
        df = pd.DataFrame(rows)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        agg = (
            df.groupby("timestamp", as_index=False)
            .agg(
                gross_kwh=("total_power_kwh", "sum"),
                solar_kwh=("solar_generation_kwh", "sum"),
                tariff_inr=("tariff_rate_inr", "mean"),
                carbon_kg=("carbon_intensity_kg_kwh", "mean"),
            )
            .sort_values("timestamp")
            .tail(horizon_hours)
        )
        hours = agg["timestamp"].dt.hour.to_numpy()
        base_load = agg["gross_kwh"].to_numpy(dtype=float)
        solar = agg["solar_kwh"].to_numpy(dtype=float) * float(solar_scale)

    tariffs = np.where((hours >= 17) & (hours < 22), 11.40, np.where((hours >= 6) & (hours < 17), 8.50, 6.20))
    carbon = np.where((hours >= 10) & (hours <= 16), 0.71, np.where((hours >= 18) & (hours <= 22), 0.90, 0.80))

    return {
        "horizon_hours": len(base_load),
        "hours": [int(h) for h in hours],
        "base_load_kw": [round(float(v), 2) for v in base_load],
        "solar_kw": [round(float(v), 2) for v in solar],
        "tariff_inr": [round(float(v), 2) for v in tariffs],
        "carbon_kg_kwh": [round(float(v), 4) for v in carbon],
    }
