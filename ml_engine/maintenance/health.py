"""Model 4 — NEXUS Health: Equipment Health Scoring, Degradation Trends & Change-Point Maintenance."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd
from scipy import stats
from sqlalchemy.orm import Session

from backend.db_models import Equipment, Incident


def evaluate_equipment_health(db: Session, hourly_df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Compute equipment health, residual/PF degradation slopes, and honest maintenance priorities."""
    equipments = db.query(Equipment).all()
    open_incidents = db.query(Incident).filter(Incident.state.notin_(["Closed", "Resolved"])).all()
    inc_by_eq: Dict[str, int] = {}
    for inc in open_incidents:
        if inc.equipment_id:
            inc_by_eq[inc.equipment_id] = inc_by_eq.get(inc.equipment_id, 0) + 1

    results: List[Dict[str, Any]] = []
    for eq in equipments:
        sub = hourly_df[hourly_df["building_id"] == eq.building_id].tail(336) if not hourly_df.empty else pd.DataFrame()
        slope_kw_per_day = 0.0
        pf_drift = 0.0
        cusum_alert = False
        if len(sub) >= 48:
            x = np.arange(len(sub), dtype=float) / 24.0
            if eq.category in ("Chiller", "AHU") and "hvac_power_kwh" in sub.columns:
                slope_kw_per_day = float(stats.linregress(x, sub["hvac_power_kwh"].to_numpy(dtype=float)).slope)
            elif eq.category == "LightingPanel" and "lighting_power_kwh" in sub.columns:
                slope_kw_per_day = float(stats.linregress(x, sub["lighting_power_kwh"].to_numpy(dtype=float)).slope)
            else:
                slope_kw_per_day = float(stats.linregress(x, sub["total_power_kwh"].to_numpy(dtype=float)).slope)

            if "power_factor" in sub.columns:
                pf_series = sub["power_factor"].to_numpy(dtype=float)
                pf_drift = float(stats.linregress(x, pf_series).slope)
                # Simple CUSUM check on PF drop
                s = 0.0
                for v in pf_series:
                    s = max(0.0, 0.8 * s + (0.93 - v))
                    if s > 0.45:
                        cusum_alert = True
                        break

        inc_count = inc_by_eq.get(eq.equipment_id, 0)
        priority_score = min(
            100.0,
            max(0.0, (100.0 - eq.health_score) * 1.4 + inc_count * 15.0 + (12.0 if cusum_alert else 0.0) + max(0.0, slope_kw_per_day) * 2.0),
        )
        results.append(
            {
                "equipment_id": eq.equipment_id,
                "building_id": eq.building_id,
                "name": eq.name,
                "category": eq.category,
                "health_score": round(float(eq.health_score), 1),
                "status": eq.status,
                "degradation_slope_kw_per_day": round(slope_kw_per_day, 3),
                "pf_slope_per_day": round(pf_drift, 4),
                "changepoint_alert": cusum_alert,
                "open_incidents": inc_count,
                "maintenance_priority_score": round(priority_score, 1),
                "rul_available": False,
                "rul_note": "Run-to-failure labeled maintenance history is unavailable; reporting degradation trend and priority score without fabricated RUL.",
            }
        )
    results.sort(key=lambda r: r["maintenance_priority_score"], reverse=True)
    return results
