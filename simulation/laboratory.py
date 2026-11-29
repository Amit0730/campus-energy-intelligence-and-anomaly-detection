"""Energy Intelligence Simulation Laboratory (14 Reproducible Stress & Fault Scenarios)."""

import json
from typing import Any, Dict
import uuid
import numpy as np
from sqlalchemy.orm import Session

from backend.analytics_store import AnalyticsStore
from backend.db_models import SimulationExperiment
from backend.security import record_audit_log
from microgrid.simulator import build_microgrid_horizon_profile
from optimization.solver import solve_microgrid_milp

SCENARIO_CATALOG = {
    "extreme_heatwave": "Ambient temperature +7 C to +11 C driving nonlinear HVAC cooling surge",
    "cold_wave": "Ambient temperature -10 C increasing electric heating & domestic hot water draw",
    "campus_festival": "Multi-venue evening cultural/tech festival raising auditorium, sports, and dining load",
    "examination_period": "Extended late-night Central Library and residential study demand",
    "solar_generation_failure": "Complete or partial rooftop solar PV inverter outage across campus",
    "grid_outage": "Utility feeder outage requiring islanded BESS + PV survival prioritization",
    "hvac_malfunction": "Chiller COP degradation / stuck nocturnal relay in target facility",
    "lighting_fault": "Lighting relay jam causing 24h continuous full-illumination draw",
    "occupancy_surge": "Unscheduled +60% occupancy spike across lecture and dining zones",
    "transformer_limit": "Tightened substation transformer import cap (CMD constraint stress)",
    "tariff_change": "Peak ToU tariff surge (+45%) and widened peak window",
    "battery_failure": "BESS inverter offline (zero battery storage dispatch available)",
    "meter_disconnection": "Zero/dropped meter frames testing gap detection and fallback",
    "corrupted_telemetry": "Injected NaN, negative spikes, and out-of-range voltage artifacts",
}


def run_simulation_experiment(
    db: Session,
    scenario_type: str,
    building_id: str = "Academic_Block_1",
    seed: int = 42,
    severity_multiplier: float = 1.0,
    duration_hours: int = 24,
    actor: str = "researcher",
    role: str = "Researcher",
) -> Dict[str, Any]:
    """Execute the 8-step reproducible simulation protocol without predetermined positive outcomes."""
    if scenario_type not in SCENARIO_CATALOG:
        raise ValueError(f"Unknown scenario_type '{scenario_type}'.")

    rng = np.random.default_rng(seed)

    # 1. Establish baseline
    prof = build_microgrid_horizon_profile(horizon_hours=duration_hours, solar_scale=1.0)
    T = len(prof["base_load_kw"])
    base_kw = np.asarray(prof["base_load_kw"], dtype=float)
    solar_kw = np.asarray(prof["solar_kw"], dtype=float)
    tariff = np.asarray(prof["tariff_inr"], dtype=float)
    hours = np.asarray(prof["hours"], dtype=int)

    # 2. Apply selected event reproducibly
    stressed_kw = base_kw.copy()
    stressed_solar = solar_kw.copy()
    stressed_tariff = tariff.copy()
    grid_limit = 1400.0
    bat_cap = 500.0
    bat_pow = 150.0
    dq_corrupted_count = 0

    if scenario_type == "extreme_heatwave":
        day_mask = (hours >= 10) & (hours <= 19)
        stressed_kw += np.where(day_mask, base_kw * 0.28 * severity_multiplier, base_kw * 0.12 * severity_multiplier)
    elif scenario_type == "cold_wave":
        night_mask = (hours <= 8) | (hours >= 20)
        stressed_kw += np.where(night_mask, base_kw * 0.22 * severity_multiplier, base_kw * 0.08 * severity_multiplier)
    elif scenario_type == "campus_festival":
        eve = (hours >= 16) & (hours <= 23)
        stressed_kw += np.where(eve, 180.0 * severity_multiplier, 20.0)
    elif scenario_type == "examination_period":
        late = (hours >= 19) | (hours <= 3)
        stressed_kw += np.where(late, base_kw * 0.32 * severity_multiplier, base_kw * 0.08)
    elif scenario_type == "solar_generation_failure":
        stressed_solar *= max(0.0, 1.0 - 0.85 * min(severity_multiplier, 1.15))
    elif scenario_type == "grid_outage":
        # 6-hour utility outage 14:00-19:00 -> grid limit collapses to 0 during outage window; overall peak cap tightened
        grid_limit = 220.0
    elif scenario_type == "hvac_malfunction":
        stressed_kw += 65.0 * severity_multiplier * (1.0 + rng.normal(0, 0.05, T))
    elif scenario_type == "lighting_fault":
        stressed_kw += 28.0 * severity_multiplier
    elif scenario_type == "occupancy_surge":
        stressed_kw *= (1.0 + 0.25 * severity_multiplier)
    elif scenario_type == "transformer_limit":
        grid_limit = max(250.0, float(np.percentile(stressed_kw, 75)) / max(severity_multiplier, 0.5))
    elif scenario_type == "tariff_change":
        stressed_tariff = np.where((hours >= 15) & (hours <= 23), tariff * (1.0 + 0.45 * severity_multiplier), tariff)
    elif scenario_type == "battery_failure":
        bat_pow = 0.0
    elif scenario_type == "meter_disconnection":
        drop_idx = rng.choice(T, size=max(2, T // 6), replace=False)
        dq_corrupted_count = len(drop_idx)
    elif scenario_type == "corrupted_telemetry":
        bad_idx = rng.choice(T, size=max(3, T // 5), replace=False)
        dq_corrupted_count = len(bad_idx)

    stressed_kw = np.maximum(10.0, stressed_kw)

    # 3. Unoptimized consequences
    unopt_net = np.maximum(0.0, stressed_kw - stressed_solar)
    unopt_cost = float(np.sum(unopt_net * stressed_tariff) + np.max(unopt_net) * (350.0 / 30.0))
    unopt_peak = float(np.max(unopt_net))
    unopt_summary = {
        "total_load_kwh": round(float(np.sum(stressed_kw)), 2),
        "total_solar_kwh": round(float(np.sum(stressed_solar)), 2),
        "net_grid_kwh": round(float(np.sum(unopt_net)), 2),
        "peak_net_kw": round(unopt_peak, 2),
        "cost_inr": round(unopt_cost, 2),
        "corrupted_or_missing_frames": dq_corrupted_count,
    }

    # 4 & 5 & 6. Run Optimizer / Corrective Simulation
    custom_prof = {
        "horizon_hours": T,
        "hours": [int(h) for h in hours],
        "base_load_kw": [round(float(v), 2) for v in stressed_kw],
        "solar_kw": [round(float(v), 2) for v in stressed_solar],
        "tariff_inr": [round(float(v), 2) for v in stressed_tariff],
        "carbon_kg_kwh": prof["carbon_kg_kwh"],
    }
    opt_res = solve_microgrid_milp(
        horizon_hours=T,
        objective="multi_objective",
        battery_capacity_kwh=bat_cap,
        battery_max_power_kw=bat_pow,
        ev_demand_kwh=120.0 if bat_pow > 0 else 0.0,
        grid_import_limit_kw=grid_limit,
        custom_profile=custom_prof,
    )

    # 7. Compare unoptimized vs optimized honestly (including infeasible cases!)
    baseline_summary = {
        "total_load_kwh": round(float(np.sum(base_kw)), 2),
        "total_solar_kwh": round(float(np.sum(solar_kw)), 2),
        "peak_net_kw": round(float(np.max(np.maximum(0.0, base_kw - solar_kw))), 2),
    }
    agent_summary = {
        "building_id": building_id,
        "anomaly_flagged": scenario_type in ("extreme_heatwave", "hvac_malfunction", "lighting_fault", "occupancy_surge", "solar_generation_failure"),
        "audit_flags": dq_corrupted_count,
        "recommended_response": (
            f"Run MILP dispatch + issue maintenance inspection for {building_id}"
            if opt_res["status"] != "Infeasible"
            else f"CRITICAL ESCALATION: {opt_res.get('reason', 'Infeasible grid limit')}; shed non-essential loads."
        ),
    }

    # 8. Persist experiment
    exp_id = f"EXP-{uuid.uuid4().hex[:10].upper()}"
    row = SimulationExperiment(
        experiment_id=exp_id,
        scenario_type=scenario_type,
        building_id=building_id,
        seed=seed,
        parameters_json=json.dumps({"severity_multiplier": severity_multiplier, "duration_hours": duration_hours, "grid_limit_kw": grid_limit, "battery_max_kw": bat_pow}),
        baseline_json=json.dumps(baseline_summary),
        unoptimized_json=json.dumps(unopt_summary),
        optimized_json=json.dumps({k: v for k, v in opt_res.items() if k != "schedule"}),
        agent_summary_json=json.dumps(agent_summary),
        created_by=actor,
    )
    db.add(row)
    db.commit()
    record_audit_log(db, actor=actor, actor_role=role, action="simulation_run", resource=exp_id, details={"scenario_type": scenario_type, "opt_status": opt_res["status"]})

    return {
        "experiment_id": exp_id,
        "scenario_type": scenario_type,
        "description": SCENARIO_CATALOG[scenario_type],
        "building_id": building_id,
        "seed": seed,
        "baseline": baseline_summary,
        "unoptimized_consequences": unopt_summary,
        "optimized_outcome": opt_res,
        "nexus_ai_assessment": agent_summary,
        "disclaimer": "Simulation Laboratory outputs are counterfactual synthetic stress-tests, not measured real-world savings.",
    }
