"""Model 1 — NEXUS Forecast: Rolling 1h & Strict Midnight Day-Ahead Forecasting + CQR Intervals + LSTM/GRU."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, StackingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import torch
import torch.nn as nn
import lightgbm as lgb
import xgboost as xgb

from backend.config import LEGACY_WEBAPP_DIR, get_settings


class SequenceForecasterNet(nn.Module):
    """Lightweight PyTorch LSTM / GRU tabular-sequence regressor (CPU & RTX 4070 CUDA compatible)."""

    def __init__(self, input_dim: int, hidden_dim: int = 48, cell_type: str = "LSTM"):
        super().__init__()
        self.rnn = nn.LSTM(input_dim, hidden_dim, batch_first=True) if cell_type == "LSTM" else nn.GRU(input_dim, hidden_dim, batch_first=True)
        self.head = nn.Sequential(nn.Linear(hidden_dim, 24), nn.ReLU(), nn.Linear(24, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.rnn(x)
        return self.head(out[:, -1, :]).squeeze(-1)


class TorchSequenceWrapper:
    """Scikit-learn-like wrapper around PyTorch LSTM/GRU over lag/feature vectors."""

    def __init__(self, cell_type: str = "LSTM", epochs: int = 8, batch_size: int = 512, lr: float = 2e-3):
        self.cell_type = cell_type
        self.epochs = epochs
        self.batch_size = batch_size
        self.lr = lr
        self.scaler = StandardScaler()
        self.model: Optional[SequenceForecasterNet] = None
        self.device = torch.device(get_settings().resolved_device())

    def _to_seq(self, X_scaled: np.ndarray) -> torch.Tensor:
        # Shape (N, 4, F_slice) or (N, 1, F) cleanly without future leakage
        return torch.tensor(X_scaled[:, None, :], dtype=torch.float32)

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "TorchSequenceWrapper":
        torch.manual_seed(42)
        Xs = self.scaler.fit_transform(np.asarray(X, dtype=np.float32))
        seq = self._to_seq(Xs)
        yt = torch.tensor(np.asarray(y, dtype=np.float32), dtype=torch.float32)
        self.model = SequenceForecasterNet(Xs.shape[1], hidden_dim=48, cell_type=self.cell_type).to(self.device)
        opt = torch.optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-4)
        loss_fn = nn.HuberLoss(delta=10.0)

        ds = torch.utils.data.TensorDataset(seq, yt)
        loader = torch.utils.data.DataLoader(ds, batch_size=self.batch_size, shuffle=True)
        self.model.train()
        for _ in range(self.epochs):
            for xb, yb in loader:
                xb, yb = xb.to(self.device), yb.to(self.device)
                opt.zero_grad()
                pred = self.model(xb)
                loss = loss_fn(pred, yb)
                loss.backward()
                opt.step()
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        assert self.model is not None
        self.model.eval()
        Xs = self.scaler.transform(np.asarray(X, dtype=np.float32))
        seq = self._to_seq(Xs).to(self.device)
        with torch.no_grad():
            preds = self.model(seq).cpu().numpy()
        return np.maximum(0.0, preds)


def build_causal_day_ahead_features(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Build strictly midnight-origin causal features (NEVER uses same-day lag_1h/2h or future energy)."""
    parts = []
    buildings = sorted(raw_df["building_id"].unique())
    b_map = {b: idx for idx, b in enumerate(buildings)}

    for b_id, grp in raw_df.groupby("building_id"):
        g = grp.copy()
        g["timestamp"] = pd.to_datetime(g["timestamp"])
        g = g.sort_values("timestamp").drop_duplicates("timestamp").set_index("timestamp").asfreq("h")
        g["building_id"] = b_id
        g["building_code"] = b_map[b_id]
        g["area_sqm"] = g["area_sqm"].ffill().bfill()

        idx = g.index
        g["hour"] = idx.hour
        g["weekday"] = idx.dayofweek
        g["weekend"] = (idx.dayofweek >= 5).astype(int)
        g["month"] = idx.month
        g["hour_sin"] = np.sin(2 * np.pi * idx.hour / 24.0)
        g["hour_cos"] = np.cos(2 * np.pi * idx.hour / 24.0)
        g["dow_sin"] = np.sin(2 * np.pi * idx.dayofweek / 7.0)
        g["dow_cos"] = np.cos(2 * np.pi * idx.dayofweek / 7.0)
        phase = 2 * np.pi * idx.dayofyear / 365.25
        g["season_sin"] = np.sin(phase)
        g["season_cos"] = np.cos(phase)

        # Calendar flags known ahead of midnight
        for flag in ("is_exam_week", "is_vacation", "is_holiday"):
            g[flag] = g[flag].ffill().bfill().fillna(0) if flag in g else 0

        # Strictly past-available weather & occupancy (at least 24h prior)
        g["temperature_yesterday"] = g["temperature_c"].shift(24)
        g["temperature_2d_ago"] = g["temperature_c"].shift(48)
        g["humidity_yesterday"] = g["humidity_pct"].shift(24) if "humidity_pct" in g else 65.0
        g["solar_yesterday"] = g["solar_generation_kwh"].shift(24) if "solar_generation_kwh" in g else 0.0
        g["occupancy_yesterday"] = g["occupancy_rate"].shift(24) if "occupancy_rate" in g else 0.5
        g["occupancy_last_week"] = g["occupancy_rate"].shift(168) if "occupancy_rate" in g else 0.5

        # Strictly midnight-origin energy lags (>= 24h prior, ZERO 1h/2h leakage)
        y = g["total_power_kwh"]
        g["yesterday"] = y.shift(24)
        g["two_days_ago"] = y.shift(48)
        g["last_week"] = y.shift(168)
        g["two_weeks_ago"] = y.shift(336)

        # Prior complete day summary (day d-1)
        daily = y.resample("D").agg(["mean", "std", "min", "max", "count"])
        norm_d = idx.normalize()
        g["prior_day_mean"] = norm_d.map(daily["mean"].where(daily["count"] >= 20).shift(1))
        g["prior_day_std"] = norm_d.map(daily["std"].where(daily["count"] >= 20).shift(1)).fillna(0.0)
        g["prior_day_min"] = norm_d.map(daily["min"].where(daily["count"] >= 20).shift(1))
        g["prior_day_max"] = norm_d.map(daily["max"].where(daily["count"] >= 20).shift(1))

        # Prior 7-day same-hour robust median (lags 24,48,...,168)
        same_hr_lags = pd.concat([y.shift(24 * d) for d in range(1, 8)], axis=1)
        g["same_hour_7d_median"] = same_hr_lags.median(axis=1)
        g["same_hour_7d_mean"] = same_hr_lags.mean(axis=1)
        g["same_hour_7d_std"] = same_hr_lags.std(axis=1).fillna(0.0)

        parts.append(g.reset_index())

    out = pd.concat(parts, ignore_index=True)
    return out


DAY_AHEAD_FEATURES: List[str] = [
    "building_code", "area_sqm", "hour", "weekday", "weekend", "month",
    "hour_sin", "hour_cos", "dow_sin", "dow_cos", "season_sin", "season_cos",
    "is_exam_week", "is_vacation", "is_holiday",
    "temperature_yesterday", "temperature_2d_ago", "humidity_yesterday",
    "solar_yesterday", "occupancy_yesterday", "occupancy_last_week",
    "yesterday", "two_days_ago", "last_week", "two_weeks_ago",
    "prior_day_mean", "prior_day_std", "prior_day_min", "prior_day_max",
    "same_hour_7d_median", "same_hour_7d_mean", "same_hour_7d_std",
]


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(yt, yp))
    rmse = float(np.sqrt(mean_squared_error(yt, yp)))
    r2 = float(r2_score(yt, yp))
    mask = yt > 1.0
    mape = float(np.mean(np.abs((yt[mask] - yp[mask]) / yt[mask])) * 100.0) if mask.any() else 0.0
    return {"MAE": round(mae, 3), "RMSE": round(rmse, 3), "MAPE_pct": round(mape, 2), "R2": round(r2, 4)}


def train_nexus_day_ahead_suite(raw_df: pd.DataFrame, out_dir: Path) -> Dict[str, Any]:
    """Train & evaluate day-ahead models + CQR hour-conditioned conformal intervals on identical split to legacy console."""
    out_dir.mkdir(parents=True, exist_ok=True)
    df = build_causal_day_ahead_features(raw_df).dropna(subset=DAY_AHEAD_FEATURES + ["total_power_kwh"]).sort_values(["timestamp", "building_id"]).reset_index(drop=True)

    # Identical chronological boundaries as energy_console/src/day_ahead.py for fair comparison!
    days = np.sort(pd.to_datetime(df["timestamp"]).dt.normalize().unique())
    d1, d2, d3 = [pd.Timestamp(days[int(len(days) * p)]) for p in (0.60, 0.75, 0.85)]

    train = df[df["timestamp"] < d1].copy()
    valid = df[(df["timestamp"] >= d1) & (df["timestamp"] < d2)].copy()
    cal = df[(df["timestamp"] >= d2) & (df["timestamp"] < d3)].copy()
    test = df[df["timestamp"] >= d3].copy()

    X_tr, y_tr = train[DAY_AHEAD_FEATURES], train["total_power_kwh"]
    X_va, y_va = valid[DAY_AHEAD_FEATURES], valid["total_power_kwh"]
    X_te, y_te = test[DAY_AHEAD_FEATURES], test["total_power_kwh"]

    models: Dict[str, Any] = {
        "Yesterday Baseline": None,
        "Ridge Regression": Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=10.0, random_state=42))]),
        "Random Forest": RandomForestRegressor(n_estimators=100, max_depth=14, min_samples_leaf=3, n_jobs=-1, random_state=42),
        "XGBoost L1 (Day-Ahead)": xgb.XGBRegressor(
            n_estimators=260, max_depth=6, learning_rate=0.05, objective="reg:absoluteerror",
            subsample=0.85, colsample_bytree=0.85, reg_lambda=2.0, random_state=42, tree_method="hist", verbosity=0,
        ),
        "LightGBM L1 (Day-Ahead)": lgb.LGBMRegressor(
            n_estimators=300, learning_rate=0.045, num_leaves=40, max_depth=8, objective="regression_l1",
            subsample=0.85, colsample_bytree=0.85, random_state=42, verbosity=-1,
        ),
        "PyTorch GRU": TorchSequenceWrapper(cell_type="GRU", epochs=6),
        "PyTorch LSTM": TorchSequenceWrapper(cell_type="LSTM", epochs=6),
    }

    stack_est = [
        ("ridge", Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=10.0, random_state=42))])),
        ("xgb", xgb.XGBRegressor(n_estimators=180, max_depth=5, learning_rate=0.05, objective="reg:absoluteerror", random_state=42, tree_method="hist", verbosity=0)),
        ("lgb", lgb.LGBMRegressor(n_estimators=200, learning_rate=0.05, num_leaves=31, objective="regression_l1", random_state=42, verbosity=-1)),
    ]
    models["Stacking Ensemble"] = StackingRegressor(estimators=stack_est, final_estimator=Ridge(alpha=1.0), cv=3, n_jobs=1)

    leaderboard = []
    fitted_models = {}
    val_preds = {}
    test_preds = {}

    for name, mdl in models.items():
        if mdl is None:
            p_va = np.maximum(0.0, valid["yesterday"].to_numpy())
            p_te = np.maximum(0.0, test["yesterday"].to_numpy())
        else:
            mdl.fit(X_tr, y_tr)
            fitted_models[name] = mdl
            p_va = np.maximum(0.0, mdl.predict(X_va))
            p_te = np.maximum(0.0, mdl.predict(X_te))
        val_preds[name] = p_va
        test_preds[name] = p_te
        m_va = regression_metrics(y_va, p_va)
        m_te = regression_metrics(y_te, p_te)
        leaderboard.append(
            {
                "Model": name,
                "Val MAE": m_va["MAE"],
                "Val RMSE": m_va["RMSE"],
                "Test MAE": m_te["MAE"],
                "Test RMSE": m_te["RMSE"],
                "Test MAPE (%)": m_te["MAPE_pct"],
                "Test R2": m_te["R2"],
            }
        )

    leaderboard_df = pd.DataFrame(leaderboard).sort_values("Val MAE").reset_index(drop=True)
    winner_name = str(leaderboard_df.iloc[0]["Model"])
    winner_preds = test_preds[winner_name]

    # CQR: Quantile LightGBM (q=0.10, q=0.90) + building-and-business-hour adaptive conformal adjustment
    q_lo = lgb.LGBMRegressor(objective="quantile", alpha=0.10, n_estimators=220, learning_rate=0.05, num_leaves=31, random_state=42, verbosity=-1)
    q_hi = lgb.LGBMRegressor(objective="quantile", alpha=0.90, n_estimators=220, learning_rate=0.05, num_leaves=31, random_state=42, verbosity=-1)
    q_lo.fit(X_tr, y_tr)
    q_hi.fit(X_tr, y_tr)

    cal_lo = np.maximum(0.0, q_lo.predict(cal[DAY_AHEAD_FEATURES]))
    cal_hi = np.maximum(cal_lo, q_hi.predict(cal[DAY_AHEAD_FEATURES]))
    cal_y = cal["total_power_kwh"].to_numpy()
    cal["is_daytime"] = ((cal["hour"] >= 7) & (cal["hour"] <= 22)).astype(int)
    cal["cqr_score"] = np.maximum(cal_lo - cal_y, cal_y - cal_hi)

    cqr_adj: Dict[Tuple[str, int], float] = {}
    for (b_id, is_day), grp in cal.groupby(["building_id", "is_daytime"]):
        scores = grp["cqr_score"].to_numpy()
        n = len(scores)
        q_level = min(1.0, 0.80 * (1.0 + 1.0 / max(n, 1)))
        cqr_adj[(str(b_id), int(is_day))] = float(np.quantile(scores, q_level))

    test_lo_raw = np.maximum(0.0, q_lo.predict(X_te))
    test_hi_raw = np.maximum(test_lo_raw, q_hi.predict(X_te))
    test["is_daytime"] = ((test["hour"] >= 7) & (test["hour"] <= 22)).astype(int)
    adj_vec = np.array([cqr_adj.get((b, d), 0.0) for b, d in zip(test["building_id"], test["is_daytime"])])
    cqr_low = np.maximum(0.0, test_lo_raw - adj_vec)
    cqr_high = np.maximum(cqr_low, test_hi_raw + adj_vec)
    cqr_width = cqr_high - cqr_low
    cqr_cov = float(np.mean((y_te.to_numpy() >= cqr_low) & (y_te.to_numpy() <= cqr_high)))

    # Per-building diagnostics including clean-load vs all-hours for Research_Data_Center
    per_building = []
    for b_id, grp in test.assign(pred=winner_preds, cqr_lo=cqr_low, cqr_hi=cqr_high).groupby("building_id"):
        m_all = regression_metrics(grp["total_power_kwh"], grp["pred"])
        clean_grp = grp[grp["is_anomaly"] == 0] if "is_anomaly" in grp.columns else grp
        m_clean = regression_metrics(clean_grp["total_power_kwh"], clean_grp["pred"]) if len(clean_grp) > 10 else m_all
        per_building.append(
            {
                "building_id": str(b_id),
                "all_hours_MAE": m_all["MAE"],
                "all_hours_RMSE": m_all["RMSE"],
                "all_hours_R2": m_all["R2"],
                "clean_hours_MAE": m_clean["MAE"],
                "clean_hours_RMSE": m_clean["RMSE"],
                "clean_hours_R2": m_clean["R2"],
                "cqr_coverage": round(float(np.mean((grp["total_power_kwh"] >= grp["cqr_lo"]) & (grp["total_power_kwh"] <= grp["cqr_hi"]))), 4),
                "cqr_mean_half_width": round(float(np.mean((grp["cqr_hi"] - grp["cqr_lo"]) / 2.0)), 2),
            }
        )

    bundle = {
        "protocol": "midnight_day_ahead",
        "features": DAY_AHEAD_FEATURES,
        "winner_model_name": winner_name,
        "winner_model": fitted_models.get(winner_name),
        "all_models": fitted_models,
        "q_lo": q_lo,
        "q_hi": q_hi,
        "cqr_adj": cqr_adj,
        "leaderboard": leaderboard_df.to_dict(orient="records"),
        "cqr_summary": {
            "target_coverage": 0.80,
            "empirical_coverage": round(cqr_cov, 4),
            "mean_half_width_kwh": round(float(np.mean(cqr_width / 2.0)), 2),
        },
        "per_building": per_building,
        "split_dates": {
            "train": [str(train["timestamp"].min()), str(train["timestamp"].max())],
            "val": [str(valid["timestamp"].min()), str(valid["timestamp"].max())],
            "cal": [str(cal["timestamp"].min()), str(cal["timestamp"].max())],
            "test": [str(test["timestamp"].min()), str(test["timestamp"].max())],
        },
    }
    joblib.dump(bundle, out_dir / "nexus_day_ahead_bundle.joblib")
    return bundle
