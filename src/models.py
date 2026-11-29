"""
Supervised Learning Model Implementations, Forecasting & Anomaly Helpers
Supports both the 6-model benchmark zoo and legacy forecasting/anomaly wrappers.
"""

import time
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import IsolationForest, RandomForestRegressor, StackingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler, StandardScaler
from statsmodels.tsa.statespace.sarimax import SARIMAX
import lightgbm as lgb
import xgboost as xgb


class PersistenceBaseline(BaseEstimator, RegressorMixin):
    """Persistence / Lag-24 baseline predictor."""

    def __init__(self, lag_feature_name: str = "power_lag_24h"):
        self.lag_feature_name = lag_feature_name
        self.feature_names_in_ = None
        self.lag_idx_ = None
        self.fallback_mean_ = 0.0

    def fit(self, X, y):
        if hasattr(X, "columns"):
            self.feature_names_in_ = list(X.columns)
            if self.lag_feature_name in self.feature_names_in_:
                self.lag_idx_ = self.feature_names_in_.index(self.lag_feature_name)
        self.fallback_mean_ = float(np.mean(y))
        return self

    def predict(self, X):
        X_mat = X.values if hasattr(X, "values") else np.asarray(X)
        if self.lag_idx_ is not None and self.lag_idx_ < X_mat.shape[1]:
            preds = X_mat[:, self.lag_idx_].astype(float).copy()
            nan_mask = np.isnan(preds)
            preds[nan_mask] = self.fallback_mean_
            return preds
        return np.full(len(X_mat), self.fallback_mean_)


def calculate_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_lower: Optional[np.ndarray] = None,
    y_upper: Optional[np.ndarray] = None,
) -> Dict[str, float]:
    """Calculate regression evaluation metrics and optional prediction interval coverage."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)

    mask = y_t > 0.01
    y_t_safe = y_t[mask] if mask.any() else np.maximum(y_t, 1.0)
    y_p_safe = y_p[mask] if mask.any() else y_p

    rmse = float(np.sqrt(mean_squared_error(y_t, y_p)))
    mae = float(mean_absolute_error(y_t, y_p))
    r2 = float(r2_score(y_t, y_p))
    mape = float(np.mean(np.abs((y_t_safe - y_p_safe) / y_t_safe)) * 100.0)

    if len(y_t) > 1:
        dir_acc = float(np.mean(np.sign(np.diff(y_t)) == np.sign(np.diff(y_p))) * 100.0)
    else:
        dir_acc = 100.0

    result: Dict[str, float] = {
        "RMSE": round(rmse, 3),
        "MAE": round(mae, 3),
        "MAPE_pct": round(mape, 2),
        "R2": round(r2, 4),
        "R2_Score": round(r2, 4),
        "Directional_Accuracy_pct": round(dir_acc, 2),
    }

    if y_lower is not None and y_upper is not None:
        lo = np.asarray(y_lower, dtype=float)
        hi = np.asarray(y_upper, dtype=float)
        cov = float(np.mean((y_t >= lo) & (y_t <= hi)) * 100.0)
        result["Coverage_95_pct"] = round(cov, 2)

    return result


def get_model_zoo() -> Dict[str, Any]:
    """Return dictionary of benchmark regression models."""
    models: Dict[str, Any] = {
        "Persistence Baseline": PersistenceBaseline(),
        "Ridge Regression": Pipeline([("scaler", StandardScaler()), ("regressor", Ridge(alpha=10.0, random_state=42))]),
        "Random Forest": RandomForestRegressor(
            n_estimators=100, max_depth=16, min_samples_split=5, min_samples_leaf=2, n_jobs=-1, random_state=42
        ),
        "LightGBM Regressor": lgb.LGBMRegressor(
            n_estimators=200, learning_rate=0.05, num_leaves=31, max_depth=8, subsample=0.8, colsample_bytree=0.8, random_state=42, verbosity=-1
        ),
        "XGBoost Regressor": xgb.XGBRegressor(
            n_estimators=200, learning_rate=0.05, max_depth=6, subsample=0.85, colsample_bytree=0.85, random_state=42, tree_method="hist", verbosity=0
        ),
    }
    estimators = [
        ("ridge", Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=10.0, random_state=42))])),
        ("rf", RandomForestRegressor(n_estimators=60, max_depth=12, random_state=42, n_jobs=-1)),
        ("lgb", lgb.LGBMRegressor(n_estimators=120, learning_rate=0.05, num_leaves=31, random_state=42, n_jobs=2, verbosity=-1)),
        ("xgb", xgb.XGBRegressor(n_estimators=120, learning_rate=0.05, max_depth=5, random_state=42, n_jobs=2, tree_method="hist", verbosity=0)),
    ]
    models["Stacking Ensemble"] = StackingRegressor(estimators=estimators, final_estimator=Ridge(alpha=1.0), cv=3, n_jobs=1)
    return models


def train_and_evaluate_all(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> Tuple[Dict[str, Any], pd.DataFrame, Dict[str, np.ndarray]]:
    """Train and evaluate all benchmark models chronologically."""
    zoo = get_model_zoo()
    trained_models: Dict[str, Any] = {}
    test_predictions: Dict[str, np.ndarray] = {}
    comparison_records = []

    for name, model in zoo.items():
        start_t = time.time()
        model.fit(X_train, y_train)
        fit_time = round(time.time() - start_t, 2)
        trained_models[name] = model

        pred_train = model.predict(X_train)
        pred_val = model.predict(X_val)
        pred_test = model.predict(X_test)
        test_predictions[name] = pred_test

        train_m = calculate_metrics(y_train, pred_train)
        val_m = calculate_metrics(y_val, pred_val)
        test_m = calculate_metrics(y_test, pred_test)
        comparison_records.append(
            {
                "Model": name,
                "Train R2": train_m["R2_Score"],
                "Val R2": val_m["R2_Score"],
                "Test R2": test_m["R2_Score"],
                "Test RMSE (kWh)": test_m["RMSE"],
                "Test MAE (kWh)": test_m["MAE"],
                "Test MAPE (%)": test_m["MAPE_pct"],
                "Directional Acc (%)": test_m["Directional_Accuracy_pct"],
                "Train Time (s)": fit_time,
            }
        )

    comp_df = pd.DataFrame(comparison_records).sort_values("Test RMSE (kWh)").reset_index(drop=True)
    return trained_models, comp_df, test_predictions


def train_xgboost_forecast(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feat_cols: List[str],
    target_col: str = "total_power_kwh",
) -> Tuple[xgb.XGBRegressor, np.ndarray, np.ndarray, np.ndarray, Dict[str, float]]:
    """Train XGBoost forecaster and return model, point forecast, 95% intervals, and metrics."""
    available_cols = [c for c in feat_cols if c in train_df.columns and c in test_df.columns]
    X_tr = train_df[available_cols]
    y_tr = train_df[target_col].to_numpy(dtype=float)
    X_te = test_df[available_cols]
    y_te = test_df[target_col].to_numpy(dtype=float)

    model = xgb.XGBRegressor(
        n_estimators=160, learning_rate=0.05, max_depth=5, subsample=0.85, colsample_bytree=0.85, random_state=42, tree_method="hist", verbosity=0
    )
    model.fit(X_tr, y_tr)
    train_res = y_tr - model.predict(X_tr)
    sigma = float(np.std(train_res)) if len(train_res) > 1 else 1.0
    preds = np.maximum(0.0, model.predict(X_te))
    lower = np.maximum(0.0, preds - 1.96 * sigma)
    upper = preds + 1.96 * sigma
    metrics = calculate_metrics(y_te, preds, lower, upper)
    return model, preds, lower, upper, metrics


def train_sarima_forecast(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    target_col: str = "total_power_kwh",
) -> Tuple[Any, np.ndarray, np.ndarray, np.ndarray, Dict[str, float]]:
    """Fit a compact seasonal SARIMAX baseline (or diurnal fallback for short series) and forecast test_df."""
    y_tr = train_df[target_col].to_numpy(dtype=float)
    y_te = test_df[target_col].to_numpy(dtype=float)
    steps = len(y_te)
    tail_tr = y_tr[-min(len(y_tr), 24 * 28):]

    try:
        sarima = SARIMAX(tail_tr, order=(1, 0, 1), seasonal_order=(1, 0, 0, 24), enforce_stationarity=False, enforce_invertibility=False)
        fit_res = sarima.fit(disp=False, maxiter=30)
        fc = fit_res.get_forecast(steps=steps)
        preds = np.maximum(0.0, np.asarray(fc.predicted_mean, dtype=float))
        conf = np.asarray(fc.conf_int(alpha=0.05), dtype=float)
        lower = np.maximum(0.0, conf[:, 0])
        upper = np.maximum(preds, conf[:, 1])
        model_obj = fit_res
    except Exception:
        # Fallback: diurnal profile mean from training tail
        last_day = tail_tr[-24:] if len(tail_tr) >= 24 else tail_tr
        preds = np.resize(last_day, steps)
        sigma = float(np.std(tail_tr)) * 0.25
        lower = np.maximum(0.0, preds - 1.96 * sigma)
        upper = preds + 1.96 * sigma
        model_obj = None

    metrics = calculate_metrics(y_te, preds, lower, upper)
    return model_obj, preds, lower, upper, metrics


def detect_multivariate_isolation_forest(
    df: pd.DataFrame,
    contamination: float = 0.03,
) -> Tuple[np.ndarray, np.ndarray]:
    """Run Isolation Forest over multivariate energy/weather/time context and return (flags, [0,1] scores)."""
    candidate_cols = [c for c in ["total_power_kwh", "temperature_c", "occupancy_rate", "hour", "is_weekend", "cdd"] if c in df.columns]
    X = df[candidate_cols].astype(float).fillna(0.0)
    scaler = RobustScaler()
    X_scaled = scaler.fit_transform(X)
    iso = IsolationForest(n_estimators=120, contamination=float(np.clip(contamination, 0.005, 0.25)), random_state=42, n_jobs=-1)
    raw_preds = iso.fit_predict(X_scaled)
    raw_scores = -iso.decision_function(X_scaled)
    s_min, s_max = float(np.min(raw_scores)), float(np.max(raw_scores))
    norm_scores = (raw_scores - s_min) / (s_max - s_min) if s_max > s_min else np.zeros_like(raw_scores)
    flags = (raw_preds == -1).astype(int)
    return flags, np.round(np.clip(norm_scores, 0.0, 1.0), 4)


def detect_rolling_zscore(
    df: pd.DataFrame,
    window: int = 24,
    threshold: float = 2.5,
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute rolling z-score outlier flags and absolute z-scores."""
    series = df["total_power_kwh"].astype(float)
    roll_mean = series.rolling(window=window, min_periods=max(3, window // 4)).mean().bfill()
    roll_std = series.rolling(window=window, min_periods=max(3, window // 4)).std().bfill().replace(0.0, 1.0).fillna(1.0)
    z_scores = np.abs((series - roll_mean) / roll_std).to_numpy(dtype=float)
    flags = (z_scores >= threshold).astype(int)
    return flags, np.round(z_scores, 4)
