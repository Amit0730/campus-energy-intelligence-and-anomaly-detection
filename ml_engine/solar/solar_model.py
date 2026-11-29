"""Model 6 — NEXUS Solar: Physical PV Baseline vs Regression ML Solar Forecasting."""

from typing import Any, Dict
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import lightgbm as lgb


def physical_solar_model(
    solar_wm2: np.ndarray,
    temp_c: np.ndarray,
    capacity_kwp: np.ndarray,
    performance_ratio: float = 0.82,
) -> np.ndarray:
    """Physics-based PV estimate with Ross cell-temperature derating above 25 C."""
    irr = np.maximum(0.0, np.asarray(solar_wm2, dtype=float))
    t_cell = np.asarray(temp_c, dtype=float) + 0.025 * irr
    derate = np.clip(1.0 - 0.004 * np.maximum(0.0, t_cell - 25.0), 0.78, 1.0)
    return np.maximum(0.0, np.asarray(capacity_kwp, dtype=float) * (irr / 1000.0) * performance_ratio * derate)


def benchmark_solar_models(raw_df: pd.DataFrame, building_profiles: Dict[str, dict]) -> Dict[str, Any]:
    """Benchmark physical PV baseline against Ridge and LightGBM chronologically."""
    df = raw_df.sort_values(["timestamp", "building_id"]).copy()
    df["capacity_kwp"] = df["building_id"].map({k: float(v.get("rooftop_solar_kwp", 80.0)) for k, v in building_profiles.items()}).fillna(80.0)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24.0)
    df["month_sin"] = np.sin(2 * np.pi * (df["month"] - 1) / 12.0)
    df["physical_pred_kwh"] = physical_solar_model(df["solar_radiation_wm2"], df["temperature_c"], df["capacity_kwp"])

    split = int(len(df) * 0.80)
    train, test = df.iloc[:split], df.iloc[split:]
    feats = ["solar_radiation_wm2", "temperature_c", "humidity_pct", "wind_speed_ms", "capacity_kwp", "hour_sin", "hour_cos", "month_sin"]

    ridge = Ridge(alpha=5.0).fit(train[feats], train["solar_generation_kwh"])
    lgbm = lgb.LGBMRegressor(n_estimators=160, learning_rate=0.05, num_leaves=31, random_state=42, verbosity=-1).fit(train[feats], train["solar_generation_kwh"])

    yt = test["solar_generation_kwh"].to_numpy()
    preds = {
        "Physical PV Baseline": test["physical_pred_kwh"].to_numpy(),
        "Ridge Solar": np.maximum(0.0, ridge.predict(test[feats])),
        "LightGBM Solar": np.maximum(0.0, lgbm.predict(test[feats])),
    }

    rows = []
    for name, yp in preds.items():
        rows.append(
            {
                "Model": name,
                "Test MAE (kWh)": round(float(mean_absolute_error(yt, yp)), 3),
                "Test RMSE (kWh)": round(float(np.sqrt(mean_squared_error(yt, yp))), 3),
                "Test R2": round(float(r2_score(yt, yp)), 4),
            }
        )
    return {"comparison": rows, "test_records": len(test)}
