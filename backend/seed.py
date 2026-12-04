"""Idempotent Initial Database Seeding from Preserved Campus Profiles and Artifacts."""

import ast
import json
import os
from pathlib import Path
from typing import Dict
import pandas as pd

from backend.config import LEGACY_WEBAPP_DIR, get_settings
from backend.database import init_db, session_scope
from backend.db_models import Building, Equipment, Incident, ModelRegistryEntry, SystemState, User
from backend.security import hash_password


def _load_webapp_building_profiles() -> Dict[str, dict]:
    """Load exact BUILDING_PROFILES dict from GitHub_WebApp/src/data_generator.py without sys.path src collision."""
    dg_path = LEGACY_WEBAPP_DIR / "src" / "data_generator.py"
    tree = ast.parse(dg_path.read_text(encoding="utf8"))
    for node in tree.body:
        target_name = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            val_node = node.value
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target_name = node.targets[0].id
            val_node = node.value
        if target_name == "BUILDING_PROFILES" and val_node is not None:
            return dict(ast.literal_eval(val_node))
    raise RuntimeError("BUILDING_PROFILES not found in GitHub_WebApp/src/data_generator.py")


BUILDING_PROFILES = _load_webapp_building_profiles()

CONCEPTUAL_TWIN_COORDS: Dict[str, Dict[str, float]] = {
    "Academic_Block_1": {"x": -18.0, "z": -12.0, "floors": 4},
    "Central_Library": {"x": 0.0, "z": -10.0, "floors": 3},
    "Hostel_Girls_Block": {"x": -22.0, "z": 12.0, "floors": 5},
    "Hostel_Boys_Block": {"x": 22.0, "z": 12.0, "floors": 5},
    "Dining_Hall_Mess": {"x": 0.0, "z": 14.0, "floors": 2},
    "Research_Data_Center": {"x": 18.0, "z": -12.0, "floors": 3},
    "Sports_Complex": {"x": 26.0, "z": 0.0, "floors": 2},
    "Admin_Auditorium": {"x": -26.0, "z": 0.0, "floors": 3},
}


def seed_database() -> None:
    """Seed users, buildings, equipment, initial incidents, and legacy model registry entries."""
    init_db()
    with session_scope() as db:
        # 1. Seed the initial administrator, plus demo roles in local environments.
        if db.query(User).count() == 0:
            local_password = "NexusLocal#2026"
            production = get_settings().environment == "production"
            default_pw = os.environ.get("NEXUS_DEFAULT_PASSWORD", "" if production else local_password)
            if production and (
                default_pw == local_password or not 16 <= len(default_pw.encode("utf-8")) <= 72
            ):
                raise RuntimeError("Set a unique NEXUS_DEFAULT_PASSWORD of 16–72 UTF-8 bytes for the production administrator.")
            pw_hash = hash_password(default_pw)
            db.add(User(username="admin", email="admin@campusnexus.local", full_name="Campus Nexus Administrator", password_hash=pw_hash, role="Administrator"))
            if not production:
                db.add_all([
                    User(username="operator", email="operator@campusnexus.local", full_name="Chief Energy Operator", password_hash=pw_hash, role="Energy Operator"),
                    User(username="engineer", email="engineer@campusnexus.local", full_name="Lead Maintenance Engineer", password_hash=pw_hash, role="Maintenance Engineer"),
                    User(username="researcher", email="researcher@campusnexus.local", full_name="ML Energy Researcher", password_hash=pw_hash, role="Researcher"),
                    User(username="viewer", email="viewer@campusnexus.local", full_name="Campus Sustainability Viewer", password_hash=pw_hash, role="Viewer"),
                ])

        # 2. Seed Emergency Stop & Physical Control state
        if db.query(SystemState).filter(SystemState.key == "emergency_stop").first() is None:
            db.add(SystemState(key="emergency_stop", value="false"))
        if db.query(SystemState).filter(SystemState.key == "physical_control_enabled").first() is None:
            db.add(SystemState(key="physical_control_enabled", value="false"))

        # 3. Seed 8 Campus Buildings (preserving exact metadata & labeling conceptual 3D coordinates)
        if db.query(Building).count() == 0:
            for b_id, p in BUILDING_PROFILES.items():
                coords = CONCEPTUAL_TWIN_COORDS.get(b_id, {"x": 0.0, "z": 0.0, "floors": 3})
                db.add(
                    Building(
                        building_id=b_id,
                        name=b_id.replace("_", " "),
                        building_type=p["type"],
                        zone_label=p["zone_label"],
                        meter_id=p["meter_id"],
                        commissioning_year=p["commissioning_year"],
                        area_sqm=float(p["area_sqm"]),
                        connected_load_kw=float(p["connected_load_kw"]),
                        chiller_tons=float(p["chiller_tons"]),
                        rooftop_solar_kwp=float(p["rooftop_solar_kwp"]),
                        cmd_limit_kva=float(p["cmd_limit_kva"]),
                        ecbc_target_eui=float(p["ecbc_target_eui"]),
                        tariff_category=p["tariff_category"],
                        primary_hours=f"{p['primary_hours'][0]:02d}:00-{p['primary_hours'][1]:02d}:00",
                        twin_x=coords["x"],
                        twin_z=coords["z"],
                        twin_floors=int(coords["floors"]),
                        is_conceptual_twin=True,
                    )
                )
            db.flush()

        # 4. Seed Equipment Hierarchy per Building
        if db.query(Equipment).count() == 0:
            for b_id, p in BUILDING_PROFILES.items():
                short = p["meter_id"].split("-")[1]
                meter_eq = f"EQ-MTR-{short}"
                chiller_eq = f"EQ-CHL-{short}"
                ahu_eq = f"EQ-AHU-{short}"
                light_eq = f"EQ-LGT-{short}"
                solar_eq = f"EQ-PV-{short}"
                plug_eq = f"EQ-PLG-{short}"
                db.add_all(
                    [
                        Equipment(equipment_id=meter_eq, building_id=b_id, name=f"{b_id.replace('_', ' ')} Main Smart Meter", category="Meter", rated_kw=float(p["connected_load_kw"]), health_score=98.0, status="Healthy"),
                        Equipment(equipment_id=chiller_eq, building_id=b_id, name=f"{b_id.replace('_', ' ')} Chiller Plant", category="Chiller", rated_kw=round(p["chiller_tons"] * 1.1, 1), health_score=91.5 if b_id != "Academic_Block_1" else 84.0, degradation_rate=0.18 if b_id == "Academic_Block_1" else 0.05, status="Watch" if b_id == "Academic_Block_1" else "Healthy", parent_equipment_id=meter_eq),
                        Equipment(equipment_id=ahu_eq, building_id=b_id, name=f"{b_id.replace('_', ' ')} Primary AHU", category="AHU", rated_kw=round(p["connected_load_kw"] * 0.25, 1), health_score=93.0, degradation_rate=0.06, status="Healthy", parent_equipment_id=chiller_eq),
                        Equipment(equipment_id=light_eq, building_id=b_id, name=f"{b_id.replace('_', ' ')} Lighting Relay Panel", category="LightingPanel", rated_kw=round(p["connected_load_kw"] * 0.15, 1), health_score=94.5, degradation_rate=0.04, status="Healthy", parent_equipment_id=meter_eq),
                        Equipment(equipment_id=plug_eq, building_id=b_id, name=f"{b_id.replace('_', ' ')} Equipment & Plug Bus", category="EquipmentBus", rated_kw=round(p["connected_load_kw"] * 0.35, 1), health_score=92.0 if b_id != "Research_Data_Center" else 86.5, degradation_rate=0.12 if b_id == "Research_Data_Center" else 0.05, status="Watch" if b_id == "Research_Data_Center" else "Healthy", parent_equipment_id=meter_eq),
                        Equipment(equipment_id=solar_eq, building_id=b_id, name=f"{b_id.replace('_', ' ')} Rooftop Solar Inverter", category="SolarInverter", rated_kw=float(p["rooftop_solar_kwp"]), health_score=96.0, degradation_rate=0.03, status="Healthy", parent_equipment_id=meter_eq),
                    ]
                )
            # Microgrid BESS & EV Charging station attached to Innovation & Central zones
            db.add_all(
                [
                    Equipment(equipment_id="EQ-BESS-01", building_id="Research_Data_Center", name="Campus Microgrid BESS Bank (500 kWh)", category="Battery", rated_kw=150.0, health_score=97.0, degradation_rate=0.02, status="Healthy", parent_equipment_id="EQ-MTR-RDC"),
                    Equipment(equipment_id="EQ-EV-01", building_id="Sports_Complex", name="Campus Smart EV Charging Hub", category="EVCharger", rated_kw=120.0, health_score=96.5, degradation_rate=0.02, status="Healthy", parent_equipment_id="EQ-MTR-SPC"),
                ]
            )

        # 5. Seed initial grounded incidents from preserved test predictions (if empty)
        if db.query(Incident).count() == 0:
            test_csv = LEGACY_WEBAPP_DIR / "data" / "test_predictions_with_anomalies.csv"
            if test_csv.exists():
                df = pd.read_csv(test_csv, parse_dates=["timestamp"])
                flagged = df[df["detected_anomaly"] == 1].sort_values("financial_loss_inr", ascending=False).head(15)
                for idx, (_, row) in enumerate(flagged.iterrows(), start=1):
                    b_id = str(row["building_id"])
                    ts_str = pd.Timestamp(row["timestamp"]).strftime("%Y%m%d%H")
                    short = BUILDING_PROFILES.get(b_id, {}).get("meter_id", "MTR-UNK-00").split("-")[1]
                    cause = str(row.get("root_cause", "Unusual Consumption Surge"))
                    eq_id = f"EQ-CHL-{short}" if "HVAC" in cause or "Thermal" in cause else (f"EQ-MTR-{short}" if "Phase" in cause else f"EQ-PLG-{short}")
                    db.add(
                        Incident(
                            incident_id=f"INC-HIST-{idx:04d}",
                            dedup_key=f"hist:{b_id}:{ts_str}",
                            building_id=b_id,
                            equipment_id=eq_id,
                            state="Detected" if idx <= 6 else ("Diagnosed" if idx <= 11 else "Resolved"),
                            severity=str(row.get("detected_severity", "Medium")),
                            confidence=0.84,
                            detected_at=pd.Timestamp(row["timestamp"]).to_pydatetime(),
                            title=f"{cause[:90]} ({b_id.replace('_', ' ')})",
                            root_cause_hypotheses_json=json.dumps([{"cause": cause, "confidence": 0.84, "evidence": f"Residual z={row.get('residual_zscore', 0)}, ISO={row.get('iso_anomaly_score', 0)}"}]),
                            supporting_evidence_json=json.dumps({"actual_kwh": float(row["total_power_kwh"]), "forecast_kwh": float(row.get("forecast_kwh", 0)), "residual_zscore": float(row.get("residual_zscore", 0)), "power_factor": float(row.get("power_factor", 0.95))}),
                            estimated_energy_loss_kwh=float(row.get("wasted_energy_kwh", 0.0)),
                            financial_impact_inr=float(row.get("financial_loss_inr", 0.0)),
                            recommended_action=str(row.get("recommended_action", "Inspect facility sub-meters.")),
                            source_dataset="synthetic_historical",
                        )
                    )

        # 6. Register preserved academic baseline models in ModelRegistryEntry
        if db.query(ModelRegistryEntry).count() == 0:
            metrics_path = LEGACY_WEBAPP_DIR / "data" / "metrics_summary.json"
            metrics_data = json.loads(metrics_path.read_text(encoding="utf8")) if metrics_path.exists() else {}
            db.add(
                ModelRegistryEntry(
                    model_id="legacy-forecast-xgb-v1",
                    family="NEXUS_Forecast_Baseline",
                    version="1.0.0-academic",
                    stage="champion",
                    dataset_version="synthetic-8bldg-2024-2025",
                    metrics_json=json.dumps(metrics_data.get("model_comparison", [{}])[0]),
                    config_json=json.dumps({"source": "GitHub_WebApp/saved_models/campus_energy_models.joblib", "features": metrics_data.get("feature_count", 47)}),
                    artifact_path=str(Path("GitHub_WebApp/saved_models/campus_energy_models.joblib")),
                    promoted_by="academic_baseline",
                )
            )
            db.add(
                ModelRegistryEntry(
                    model_id="legacy-anomaly-iso-v1",
                    family="NEXUS_Sentinel_Baseline",
                    version="1.0.0-academic",
                    stage="champion",
                    dataset_version="synthetic-8bldg-2024-2025",
                    metrics_json=json.dumps(metrics_data.get("anomaly_metrics", {})),
                    config_json=json.dumps({"source": "GitHub_WebApp/saved_models/energy_anomaly_detector.joblib"}),
                    artifact_path=str(Path("GitHub_WebApp/saved_models/energy_anomaly_detector.joblib")),
                    promoted_by="academic_baseline",
                )
            )
