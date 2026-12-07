"""Live hourly weather forecast fetcher via Open-Meteo with deterministic offline fallback."""

from typing import Tuple
import numpy as np
import pandas as pd
import requests


DEFAULT_CAMPUS_LAT = 28.6139
DEFAULT_CAMPUS_LON = 77.2090


def fetch_open_meteo_24h(
    lat: float = DEFAULT_CAMPUS_LAT,
    lon: float = DEFAULT_CAMPUS_LON,
    timeout: int = 6,
) -> Tuple[pd.DataFrame, str]:
    """Fetch next 24 hours of hourly weather telemetry from Open-Meteo.

    Returns (DataFrame, source_label). Falls back to seasonal baseline if offline.
    """
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&hourly=temperature_2m,relative_humidity_2m,shortwave_radiation,wind_speed_10m"
        "&forecast_days=2&timezone=auto"
    )
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
        hourly = resp.json()["hourly"]
        df = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(hourly["time"]),
                "temperature_c": pd.to_numeric(hourly["temperature_2m"], errors="coerce"),
                "humidity_pct": pd.to_numeric(hourly["relative_humidity_2m"], errors="coerce"),
                "solar_radiation_wm2": pd.to_numeric(hourly["shortwave_radiation"], errors="coerce"),
                "wind_speed_ms": np.round(pd.to_numeric(hourly["wind_speed_10m"], errors="coerce") / 3.6, 2),
            }
        ).dropna().head(24).reset_index(drop=True)
        if len(df) == 24:
            return df, "Live Open-Meteo API"
    except Exception:
        pass

    # Deterministic synthetic fallback so the UI stays functional offline
    now = pd.Timestamp.now().floor("h")
    ts = pd.date_range(now + pd.Timedelta(hours=1), periods=24, freq="h")
    h = ts.hour.to_numpy()
    temp = 24.0 + 5.5 * np.sin(2 * np.pi * (h - 9) / 24)
    humidity = 62.0 - 0.7 * (temp - 24.0)
    solar = 820.0 * np.maximum(0.0, np.sin(np.pi * (h - 6) / 12)) * ((h >= 6) & (h <= 18))
    wind = 2.8 + 0.6 * np.sin(2 * np.pi * h / 24)
    fallback = pd.DataFrame(
        {
            "timestamp": ts,
            "temperature_c": np.round(temp, 2),
            "humidity_pct": np.round(humidity, 2),
            "solar_radiation_wm2": np.round(solar, 2),
            "wind_speed_ms": np.round(wind, 2),
        }
    )
    return fallback, "Offline Climatology Fallback"
