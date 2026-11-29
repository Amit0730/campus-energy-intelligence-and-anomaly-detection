"""Digital Twin State Builder: Live Binding, Time-Travel Playback & Conceptual Thermal RC Model."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.analytics_store import AnalyticsStore
from backend.db_models import Building, Equipment, Incident, TelemetryLive
from ml_engine.risk.risk_model import compute_campus_risk_assessment
from ml_engine.service import ml_engine_service


def get_digital_twin_snapshot(
    db: Session,
    mode: str = "live",
    playback_offset_hours: int = 0,
) -> Dict[str, Any]:
    """Return 3D conceptual campus layout, building energy, predicted load, solar, incidents, and carbon."""
    buildings = db.query(Building).order_by(Building.building_id.asc()).all()
    risks = {r["building_id"]: r for r in compute_campus_risk_assessment(db)}
    store = AnalyticsStore()

    # Load historical playback frame if mode == "replay"
    replay_map: Dict[str, Dict[str, Any]] = {}
    playback_ts = None
    if mode == "replay":
        rows = store.query_hourly_slice("synthetic", building_id="all", limit=168 * 8)
        if rows:
            df = pd.DataFrame(rows)
            times = sorted(df["timestamp"].unique())
            idx = max(0, min(len(times) - 1, len(times) - 1 - abs(playback_offset_hours)))
            playback_ts = str(times[idx])
            frame = df[df["timestamp"] == playback_ts]
            for _, r in frame.iterrows():
                replay_map[str(r["building_id"])] = r.to_dict()

    # Predictions summary per building (lightweight lookup from benchmark or latest)
    nodes: List[Dict[str, Any]] = []
    for b in buildings:
        latest = db.query(TelemetryLive).filter(TelemetryLive.building_id == b.building_id).order_by(TelemetryLive.id.desc()).first()
        eqs = db.query(Equipment).filter(Equipment.building_id == b.building_id).all()
        open_incs = db.query(Incident).filter(Incident.building_id == b.building_id, Incident.state.notin_(["Closed", "Resolved"])).all()

        if mode == "replay" and b.building_id in replay_map:
            rec = replay_map[b.building_id]
            current_kw = float(rec.get("total_power_kwh", 0.0))
            solar_kw = float(rec.get("solar_generation_kwh", 0.0))
            temp_c = float(rec.get("temperature_c", 25.0))
            occ = float(rec.get("occupancy_rate", 0.5))
            data_origin = "historical_replay_synthetic"
            ts_str = playback_ts or ""
        elif latest is not None:
            current_kw = float(latest.total_power_kwh)
            solar_kw = float(latest.solar_generation_kwh)
            temp_c = float(latest.temperature_c)
            occ = float(latest.occupancy_rate)
            data_origin = latest.data_source
            ts_str = latest.timestamp.isoformat()
        else:
            hist = store.query_hourly_slice("synthetic", building_id=b.building_id, limit=1)
            rec = hist[0] if hist else {}
            current_kw = float(rec.get("total_power_kwh", b.connected_load_kw * 0.4))
            solar_kw = float(rec.get("solar_generation_kwh", 0.0))
            temp_c = float(rec.get("temperature_c", 25.0))
            occ = float(rec.get("occupancy_rate", 0.5))
            data_origin = "historical_synthetic_baseline"
            ts_str = str(rec.get("timestamp", ""))

        # Physics RC thermal baseline estimate (simplified EnergyPlus/BOPTEST 1R1C envelope check)
        ua_kw_per_k = (b.area_sqm / 1000.0) * 0.45
        cop = 3.2
        predicted_kw = round(
            max(b.connected_load_kw * 0.12, (b.connected_load_kw * 0.18) + ua_kw_per_k * max(0.0, temp_c - 22.0) * (0.3 + 0.7 * occ) / (cop / 3.0) + occ * b.area_sqm * 0.003),
            2,
        )
        avg_health = round(float(np.mean([e.health_score for e in eqs])) if eqs else 95.0, 1)
        net_grid = max(0.0, current_kw - solar_kw)
        carbon_kg = round(net_grid * 0.82, 2)
        risk_info = risks.get(b.building_id, {"risk_score": 20.0, "risk_tier": "Normal"})
        efficiency_score = round(max(10.0, min(100.0, 100.0 - risk_info["risk_score"] * 0.6)), 1)

        nodes.append(
            {
                "building_id": b.building_id,
                "name": b.name,
                "building_type": b.building_type,
                "zone_label": b.zone_label,
                "conceptual_geometry": {
                    "x": b.twin_x,
                    "z": b.twin_z,
                    "floors": b.twin_floors,
                    "width": max(5.5, min(11.0, (b.area_sqm / 2500.0))),
                    "depth": max(5.0, min(9.5, (b.area_sqm / 2800.0))),
                    "is_conceptual_layout": True,
                },
                "metrics": {
                    "timestamp": ts_str,
                    "data_origin": data_origin,
                    "current_kw": round(current_kw, 2),
                    "predicted_kw": predicted_kw,
                    "solar_kw": round(solar_kw, 2),
                    "net_grid_kw": round(net_grid, 2),
                    "efficiency_score": efficiency_score,
                    "equipment_health": avg_health,
                    "active_incidents": len(open_incs),
                    "operational_status": "Critical" if len(open_incs) >= 2 or risk_info["risk_tier"] == "Critical" else ("Watch" if len(open_incs) == 1 or risk_info["risk_tier"] == "Elevated" else "Optimal"),
                    "carbon_kg_hr": carbon_kg,
                    "temperature_c": round(temp_c, 2),
                    "occupancy_rate": round(occ, 3),
                },
                "equipment_dependencies": [
                    {
                        "equipment_id": e.equipment_id,
                        "name": e.name,
                        "category": e.category,
                        "health_score": e.health_score,
                        "parent_equipment_id": e.parent_equipment_id,
                    }
                    for e in eqs
                ],
            }
        )

    return {
        "mode": mode,
        "playback_offset_hours": playback_offset_hours,
        "geometry_disclaimer": "Conceptual Campus Twin Layout: 3D spatial coordinates represent a conceptual engineering layout (actual architectural CAD/BIM footprints unavailable).",
        "physics_engine": "Simplified 1R1C Thermal Envelope & PV Derating Model (EnergyPlus/BOPTEST-compatible conceptual physics)",
        "campus_totals": {
            "total_load_kw": round(sum(n["metrics"]["current_kw"] for n in nodes), 2),
            "total_solar_kw": round(sum(n["metrics"]["solar_kw"] for n in nodes), 2),
            "total_net_grid_kw": round(sum(n["metrics"]["net_grid_kw"] for n in nodes), 2),
            "total_carbon_kg_hr": round(sum(n["metrics"]["carbon_kg_hr"] for n in nodes), 2),
            "active_incidents": sum(n["metrics"]["active_incidents"] for n in nodes),
        },
        "buildings": nodes,
    }
