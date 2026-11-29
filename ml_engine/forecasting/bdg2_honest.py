"""Honest Scale-Aware BDG2 Benchmark separating Rolling 1h vs Midnight Day-Ahead & Macro Per-Building Metrics."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb
import xgboost as xgb

from ml_engine.forecasting.forecaster import DAY_AHEAD_FEATURES, build_causal_day_ahead_features, regression_metrics


def run_honest_bdg2_evaluation(bdg2_df: pd.DataFrame) -> Dict[str, Any]:
    """Evaluate BDG2 Fox Campus strictly under Midnight Day-Ahead protocol with Macro Per-Building R2."""
    feat_df = build_causal_day_ahead_features(bdg2_df).dropna(subset=DAY_AHEAD_FEATURES + ["total_power_kwh"]).sort_values(["timestamp", "building_id"])
    train = feat_df[feat_df["timestamp"] < pd.Timestamp("2017-01-01")].copy()
    test = feat_df[feat_df["timestamp"] >= pd.Timestamp("2017-01-01")].copy()

    X_tr, y_tr = train[DAY_AHEAD_FEATURES], train["total_power_kwh"]
    X_te, y_te = test[DAY_AHEAD_FEATURES], test["total_power_kwh"]

    zoo = {
        "Yesterday Baseline": None,
        "Ridge Regression": Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=10.0))]),
        "XGBoost L1": xgb.XGBRegressor(n_estimators=180, max_depth=5, learning_rate=0.05, objective="reg:absoluteerror", random_state=42, tree_method="hist", verbosity=0),
        "LightGBM L1": lgb.LGBMRegressor(n_estimators=200, learning_rate=0.05, num_leaves=31, objective="regression_l1", random_state=42, verbosity=-1),
    }

    rows: List[Dict[str, Any]] = []
    for name, mdl in zoo.items():
        if mdl is None:
            preds = np.maximum(0.0, test["yesterday"].to_numpy())
        else:
            mdl.fit(X_tr, y_tr)
            preds = np.maximum(0.0, mdl.predict(X_te))
        pooled = regression_metrics(y_te, preds)
        pb_r2 = []
        pb_mae = []
        for _, grp in test.assign(pred=preds).groupby("building_id"):
            m = regression_metrics(grp["total_power_kwh"], grp["pred"])
            pb_r2.append(m["R2"])
            pb_mae.append(m["MAE"])
        rows.append(
            {
                "Model": name,
                "Pooled_R2_Scale_Inflated": pooled["R2"],
                "Macro_Per_Building_R2": round(float(np.mean(pb_r2)), 4),
                "Macro_Per_Building_MAE": round(float(np.mean(pb_mae)), 3),
                "Pooled_MAE": pooled["MAE"],
                "Pooled_RMSE": pooled["RMSE"],
            }
        )

    return {
        "protocol": "midnight_day_ahead_zero_1h_leakage",
        "audit_note": (
            "Legacy pooled R2 > 0.99 was inflated by inter-building scale variance (41 kWh Lorena vs 933 kWh Otilia) "
            "plus 1h lag features. Macro_Per_Building_R2 reports true within-building predictive skill under 24h origin."
        ),
        "results": rows,
        "test_records": int(len(test)),
    }
