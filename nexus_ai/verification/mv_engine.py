"""IPMVP Counterfactual Energy Savings Measurement & Verification (M&V) Engine.

Strictly distinguishes:
- predicted: Forecast-model projection before action
- estimated: Engineering heuristic estimate prior to metering
- simulated: Counterfactual optimization / simulation laboratory result
- verified_metered: Post-intervention metered savings against weather/occupancy-adjusted baseline
"""

import json
from typing import Any, Dict, Literal
import uuid
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from backend.analytics_store import AnalyticsStore
from backend.db_models import SavingsVerificationRecord
from backend.security import record_audit_log

SAVINGS_CATEGORIES = ("predicted", "estimated", "simulated", "verified_metered")


def compute_counterfactual_mv(
    db: Session,
    building_id: str,
    intervention_name: str,
    savings_category: Literal["predicted", "estimated", "simulated", "verified_metered"] = "simulated",
    pre_days: int = 21,
    post_days: int = 7,
    tariff_inr: float = 8.5,
    simulated_reduction_pct: float = 0.0,
    actor: str = "operator",
    role: str = "Energy Operator",
) -> Dict[str, Any]:
    """Fit a weather+occupancy+schedule counterfactual baseline on pre-period and evaluate post-period."""
    store = AnalyticsStore()
    rows = store.query_hourly_slice("synthetic", building_id=building_id, limit=(pre_days + post_days) * 24)
    if len(rows) < 72:
        raise ValueError(f"Insufficient historical readings for M&V on {building_id}.")

    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    df["cdh"] = np.maximum(0.0, df["temperature_c"] - 22.0)
    df["hdh"] = np.maximum(0.0, 16.0 - df["temperature_c"])
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24.0)

    feats = ["temperature_c", "cdh", "hdh", "occupancy_rate", "hour_sin", "hour_cos", "is_weekend"]
    split = len(df) - min(len(df) // 3, post_days * 24)
    pre_df, post_df = df.iloc[:split], df.iloc[split:]

    baseline_model = make_pipeline(StandardScaler(), Ridge(alpha=5.0))
    baseline_model.fit(pre_df[feats], pre_df["total_power_kwh"])

    pre_resid = pre_df["total_power_kwh"].to_numpy() - baseline_model.predict(pre_df[feats])
    rmse_pre = float(np.sqrt(np.mean(pre_resid ** 2)))
    n_post = len(post_df)

    counterfactual_kwh = np.maximum(0.0, baseline_model.predict(post_df[feats]))
    observed_raw = post_df["total_power_kwh"].to_numpy(dtype=float)

    if savings_category in ("simulated", "predicted", "estimated") and simulated_reduction_pct > 0:
        observed_eval = counterfactual_kwh * (1.0 - min(max(simulated_reduction_pct, 0.0), 40.0) / 100.0)
        limitations = (
            f"Category='{savings_category}': counterfactual reduction ({simulated_reduction_pct:.1f}%) applied in simulation; "
            "NOT verified utility meter savings."
        )
    else:
        observed_eval = observed_raw
        limitations = (
            f"Category='{savings_category}': evaluated directly against actual post-period dataset readings "
            "(note: synthetic campus telemetry; real pilot requires physical meter intervals)."
        )

    baseline_sum = float(np.sum(counterfactual_kwh))
    observed_sum = float(np.sum(observed_eval))
    savings_kwh = baseline_sum - observed_sum
    savings_inr = savings_kwh * tariff_inr
    # Standard error of summed hourly predictions over n_post hours: 1.96 * rmse * sqrt(n_post)
    uncertainty_kwh = 1.96 * rmse_pre * np.sqrt(n_post)
    uncertainty_pct = round(100.0 * uncertainty_kwh / max(abs(baseline_sum), 1.0), 2)

    ver_id = f"MV-{uuid.uuid4().hex[:10].upper()}"
    period = f"{post_df['timestamp'].min():%Y-%m-%d} to {post_df['timestamp'].max():%Y-%m-%d} ({n_post}h)"
    rec = SavingsVerificationRecord(
        verification_id=ver_id,
        intervention_name=intervention_name,
        building_id=building_id,
        savings_category=savings_category,
        baseline_model="Weather+Occupancy+Schedule Ridge Counterfactual",
        baseline_kwh=round(baseline_sum, 2),
        observed_kwh=round(observed_sum, 2),
        savings_kwh=round(savings_kwh, 2),
        savings_inr=round(savings_inr, 2),
        uncertainty_pct=uncertainty_pct,
        evaluation_period=period,
        limitations=limitations,
    )
    db.add(rec)
    db.commit()
    record_audit_log(db, actor=actor, actor_role=role, action="mv_verification", resource=ver_id, details={"category": savings_category, "savings_kwh": rec.savings_kwh})

    return {
        "verification_id": ver_id,
        "intervention_name": intervention_name,
        "building_id": building_id,
        "savings_category": savings_category,
        "is_real_world_verified_savings": savings_category == "verified_metered",
        "baseline_model": rec.baseline_model,
        "counterfactual_baseline_kwh": rec.baseline_kwh,
        "observed_kwh": rec.observed_kwh,
        "savings_kwh": rec.savings_kwh,
        "savings_inr": rec.savings_inr,
        "uncertainty_95_kwh": round(float(uncertainty_kwh), 2),
        "uncertainty_pct": uncertainty_pct,
        "evaluation_period": period,
        "limitations": limitations,
    }
