"""Forecast error attribution, daily aggregation, and top-N error ranking."""

from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

DEFAULT_TOP_N = 10
WEATHER_STD_THRESHOLD = 2.0

CAUSE_CALENDAR = "Holiday / Academic Calendar"
CAUSE_WEATHER = "Extreme Weather Deviation"
CAUSE_ANOMALY = "Detected Anomaly / Fault"
CAUSE_UNEXPLAINED = "Unexplained / Operational Variance"
ALL_CAUSES: List[str] = [CAUSE_CALENDAR, CAUSE_WEATHER, CAUSE_ANOMALY, CAUSE_UNEXPLAINED]


def classify_cause(is_holiday: bool, temp_deviation: float, has_anomaly: bool) -> str:
    """Classify a single forecast error strictly in order: Calendar > Weather > Anomaly > Unexplained."""
    if bool(is_holiday):
        return CAUSE_CALENDAR
    if abs(float(temp_deviation)) > WEATHER_STD_THRESHOLD:
        return CAUSE_WEATHER
    if bool(has_anomaly):
        return CAUSE_ANOMALY
    return CAUSE_UNEXPLAINED


def compute_monthly_temperature_stats(df: pd.DataFrame) -> Dict[int, Tuple[float, float]]:
    """Compute (mean, std) outdoor temperature by calendar month."""
    ts = pd.to_datetime(df["timestamp"])
    stats_map: Dict[int, Tuple[float, float]] = {}
    for month, grp in df.groupby(ts.dt.month):
        mu = float(grp["temperature_c"].mean())
        sd = float(grp["temperature_c"].std(ddof=0))
        stats_map[int(month)] = (mu, sd if sd > 1e-6 else 1.0)
    return stats_map


def aggregate_daily_forecasts(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate hourly actuals, predictions, weather, and flags to daily rows."""
    work = df.copy()
    work["date"] = pd.to_datetime(work["timestamp"]).dt.normalize()
    agg_spec = {
        "total_power_kwh": "sum",
        "predicted_kwh": "sum",
        "temperature_c": "mean",
    }
    if "is_holiday" in work.columns:
        agg_spec["is_holiday"] = "max"
    if "is_anomaly" in work.columns:
        agg_spec["is_anomaly"] = "max"
    daily = work.groupby("date", as_index=False).agg(agg_spec)
    if "is_holiday" not in daily.columns:
        daily["is_holiday"] = 0
    if "is_anomaly" not in daily.columns:
        daily["is_anomaly"] = 0
    return daily


def calculate_error_shares(daily_with_causes: pd.DataFrame) -> Dict[str, float]:
    """Return normalized error contribution shares summing to 1.0 across ALL_CAUSES."""
    shares = {cause: 0.0 for cause in ALL_CAUSES}
    total_err = float(daily_with_causes["abs_error"].sum())
    if total_err <= 0:
        shares[CAUSE_UNEXPLAINED] = 1.0
        return shares
    for cause, grp in daily_with_causes.groupby("cause"):
        shares[cause] = float(grp["abs_error"].sum() / total_err)
    return shares


def rank_forecast_errors(
    df: pd.DataFrame,
    monthly_stats: Optional[Dict[int, Tuple[float, float]]] = None,
    top_n: int = DEFAULT_TOP_N,
) -> Dict[str, object]:
    """Rank worst daily forecast errors and attribute causes."""
    if df is None or df.empty:
        raise ValueError("Input DataFrame is empty")
    if "total_power_kwh" not in df.columns:
        raise ValueError("Actual column 'total_power_kwh' not found")
    if "predicted_kwh" not in df.columns:
        raise ValueError("Prediction column 'predicted_kwh' not found")

    daily = aggregate_daily_forecasts(df)
    if monthly_stats is None:
        monthly_stats = compute_monthly_temperature_stats(df)

    abs_err = np.abs(daily["total_power_kwh"] - daily["predicted_kwh"])
    pct_err = np.where(daily["total_power_kwh"] > 0, abs_err / daily["total_power_kwh"] * 100.0, abs_err)
    daily["abs_error"] = abs_err
    daily["error"] = np.round(pct_err, 4)

    causes = []
    for _, row in daily.iterrows():
        m = int(pd.Timestamp(row["date"]).month)
        mu, sd = monthly_stats.get(m, (20.0, 5.0))
        sd = sd if sd > 1e-6 else 1.0
        temp_z = (float(row["temperature_c"]) - mu) / sd
        causes.append(classify_cause(bool(row["is_holiday"]), temp_z, bool(row["is_anomaly"])))
    daily["cause"] = causes

    shares = calculate_error_shares(daily)
    top_errors = (
        daily.sort_values("error", ascending=False)
        .head(top_n)
        .rename(columns={"total_power_kwh": "actual_kwh"})[["date", "actual_kwh", "predicted_kwh", "error", "cause"]]
        .reset_index(drop=True)
    )
    return {"cause_shares": shares, "top_errors": top_errors}
