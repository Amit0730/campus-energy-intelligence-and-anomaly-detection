"""Model 7 — NEXUS Risk: Transparent Multi-Factor Operational Risk Scorer."""

from typing import Any, Dict, List
import numpy as np
from sqlalchemy.orm import Session

from backend.db_models import Building, Equipment, Incident, TelemetryLive


def compute_campus_risk_assessment(db: Session) -> List[Dict[str, Any]]:
    """Compute transparent heuristic risk scores across electrical, anomaly, uncertainty, and degradation dimensions."""
    buildings = db.query(Building).order_by(Building.building_id.asc()).all()
    out: List[Dict[str, Any]] = []

    for b in buildings:
        latest = db.query(TelemetryLive).filter(TelemetryLive.building_id == b.building_id).order_by(TelemetryLive.id.desc()).first()
        eqs = db.query(Equipment).filter(Equipment.building_id == b.building_id).all()
        open_incs = db.query(Incident).filter(Incident.building_id == b.building_id, Incident.state.notin_(["Closed", "Resolved"])).all()

        load_kw = float(latest.active_power_kw) if latest else float(b.connected_load_kw) * 0.45
        pf = float(latest.power_factor) if latest else 0.94
        apparent_kva = load_kw / max(pf, 0.5)
        overload_ratio = apparent_kva / max(b.cmd_limit_kva, 1.0)
        overload_risk = min(100.0, max(0.0, (overload_ratio - 0.5) * 140.0))

        min_health = min((e.health_score for e in eqs), default=95.0)
        degradation_risk = min(100.0, max(0.0, (100.0 - min_health) * 2.5))

        incident_risk = min(100.0, len(open_incs) * 22.0)
        pf_risk = min(100.0, max(0.0, (0.92 - pf) * 600.0))
        uncertainty_risk = 28.0 if b.building_id == "Research_Data_Center" else 16.0

        composite = round(
            float(
                np.clip(
                    0.30 * overload_risk
                    + 0.25 * incident_risk
                    + 0.20 * degradation_risk
                    + 0.15 * pf_risk
                    + 0.10 * uncertainty_risk,
                    0.0,
                    100.0,
                )
            ),
            1,
        )
        tier = "Critical" if composite >= 70.0 else ("Elevated" if composite >= 40.0 else "Normal")
        out.append(
            {
                "building_id": b.building_id,
                "building_name": b.name,
                "risk_score": composite,
                "risk_tier": tier,
                "scoring_method": "transparent_heuristic_weighted_index",
                "components": {
                    "electrical_cmd_overload": round(overload_risk, 1),
                    "recurring_incidents": round(incident_risk, 1),
                    "equipment_degradation": round(degradation_risk, 1),
                    "power_quality_pf": round(pf_risk, 1),
                    "forecast_uncertainty": round(uncertainty_risk, 1),
                },
                "current_apparent_kva": round(apparent_kva, 2),
                "cmd_limit_kva": b.cmd_limit_kva,
            }
        )

    out.sort(key=lambda r: r["risk_score"], reverse=True)
    return out
