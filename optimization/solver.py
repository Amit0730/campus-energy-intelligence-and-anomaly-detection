"""Model 5 — NEXUS Optimizer: Deterministic MILP Smart Microgrid & Load Scheduling (OR-Tools CBC / HiGHS).

Optimizes:
- Electricity cost (ToU energy + monthly peak demand charge proxy)
- Peak grid demand (kW)
- Carbon emissions (kg CO2)
- Solar self-consumption & battery degradation cost
Enforces:
- Strict energy balance at every hour
- Battery capacity, SoC [min_soc, max_soc], charge/discharge power & mutual exclusion (MILP binary)
- Grid transformer import limit
- Flexible load conservation (sum of shifted loads == sum of baseline flexible loads)
- Essential non-flexible load & comfort bounds
- Independent post-solve verification & explicit infeasibility reporting
"""

from typing import Any, Dict, List
import numpy as np
from ortools.linear_solver import pywraplp

from microgrid.simulator import build_microgrid_horizon_profile


def solve_microgrid_milp(
    horizon_hours: int = 24,
    objective: str = "multi_objective",
    battery_capacity_kwh: float = 500.0,
    battery_max_power_kw: float = 150.0,
    min_soc_pct: float = 15.0,
    max_soc_pct: float = 92.0,
    initial_soc_pct: float = 50.0,
    ev_demand_kwh: float = 180.0,
    solar_scale: float = 1.0,
    grid_import_limit_kw: float = 1400.0,
    flexible_shift_pct: float = 0.18,
    custom_profile: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Solve MILP microgrid dispatch via OR-Tools CBC and independently verify all constraints."""
    prof = custom_profile or build_microgrid_horizon_profile(horizon_hours=horizon_hours, solar_scale=solar_scale)
    T = len(prof["base_load_kw"])
    base_load = np.asarray(prof["base_load_kw"], dtype=float)
    solar = np.asarray(prof["solar_kw"], dtype=float)
    tariff = np.asarray(prof["tariff_inr"], dtype=float)
    carbon = np.asarray(prof["carbon_kg_kwh"], dtype=float)
    hours = prof["hours"]

    # Baseline unoptimized schedule: battery idle, EV charges evenly 17:00-21:00 (worst-case uncoordinated evening arrival!)
    ev_baseline = np.zeros(T, dtype=float)
    ev_evening_idx = [t for t, h in enumerate(hours) if 17 <= h <= 20] or list(range(min(4, T)))
    for t in ev_evening_idx:
        ev_baseline[t] = ev_demand_kwh / len(ev_evening_idx)
    baseline_net = np.maximum(0.0, base_load + ev_baseline - solar)
    cost_before = float(np.sum(baseline_net * tariff) + np.max(baseline_net) * (350.0 / 30.0))
    peak_before = float(np.max(baseline_net))
    carbon_before = float(np.sum(baseline_net * carbon))

    # Flexible load split: non-flexible essential portion stays fixed; flexible portion conserved over day
    non_flex = base_load * (1.0 - flexible_shift_pct)
    flex_total = float(np.sum(base_load * flexible_shift_pct))
    flex_cap_per_hour = base_load * (1.0 + flexible_shift_pct * 1.4) - non_flex

    solver = pywraplp.Solver.CreateSolver("CBC")
    if solver is None:
        return {"status": "Infeasible", "reason": "OR-Tools CBC solver unavailable."}

    eta_c = 0.96
    eta_d = 0.96
    deg_cost = 0.45  # INR/kWh throughput degradation cost
    soc_min_kwh = battery_capacity_kwh * (min_soc_pct / 100.0)
    soc_max_kwh = battery_capacity_kwh * (max_soc_pct / 100.0)
    soc_init_kwh = float(np.clip(battery_capacity_kwh * (initial_soc_pct / 100.0), soc_min_kwh, soc_max_kwh))

    grid_imp = [solver.NumVar(0.0, grid_import_limit_kw, f"grid_imp_{t}") for t in range(T)]
    curtail = [solver.NumVar(0.0, float(solar[t]), f"curtail_{t}") for t in range(T)]
    chg = [solver.NumVar(0.0, battery_max_power_kw, f"chg_{t}") for t in range(T)]
    dis = [solver.NumVar(0.0, battery_max_power_kw, f"dis_{t}") for t in range(T)]
    is_chg = [solver.BoolVar(f"u_chg_{t}") for t in range(T)]
    is_dis = [solver.BoolVar(f"u_dis_{t}") for t in range(T)]
    soc = [solver.NumVar(soc_min_kwh, soc_max_kwh, f"soc_{t}") for t in range(T + 1)]
    ev_p = [solver.NumVar(0.0, 120.0, f"ev_{t}") for t in range(T)]
    flex_p = [solver.NumVar(float(base_load[t] * flexible_shift_pct * 0.4), float(max(0.0, flex_cap_per_hour[t])), f"flex_{t}") for t in range(T)]
    peak_var = solver.NumVar(0.0, grid_import_limit_kw, "peak_kw")

    # Initial and terminal battery SoC constraints
    solver.Add(soc[0] == soc_init_kwh)
    solver.Add(soc[T] >= soc_init_kwh - battery_capacity_kwh * 0.02)

    # Energy balance & battery dynamics at each step
    for t in range(T):
        # grid + solar - curtail + dis == non_flex + flex + ev + chg
        solver.Add(grid_imp[t] + float(solar[t]) - curtail[t] + dis[t] == float(non_flex[t]) + flex_p[t] + ev_p[t] + chg[t])
        solver.Add(soc[t + 1] == soc[t] + eta_c * chg[t] - (1.0 / eta_d) * dis[t])
        solver.Add(chg[t] <= battery_max_power_kw * is_chg[t])
        solver.Add(dis[t] <= battery_max_power_kw * is_dis[t])
        solver.Add(is_chg[t] + is_dis[t] <= 1)
        solver.Add(peak_var >= grid_imp[t])

        # EV permitted hours (00-08, 11-16, 22-23) - protect evening peak window unless unavoidable
        if 17 <= hours[t] <= 21 and ev_demand_kwh > 0:
            solver.Add(ev_p[t] <= 15.0)

    # Conservation of flexible load & EV charging requirement
    solver.Add(solver.Sum(flex_p) == flex_total)
    solver.Add(solver.Sum(ev_p) == ev_demand_kwh)

    # Objective weights
    w_cost = 1.0 if objective in ("cost", "multi_objective") else 0.05
    w_peak = (350.0 / 30.0) * (1.8 if objective == "peak" else (1.0 if objective == "multi_objective" else 0.1))
    w_carbon = 12.0 if objective == "carbon" else (1.5 if objective == "multi_objective" else 0.0)

    obj_expr = solver.Sum(
        w_cost * (float(tariff[t]) * grid_imp[t] + deg_cost * (chg[t] + dis[t]))
        + w_carbon * (float(carbon[t]) * grid_imp[t])
        for t in range(T)
    ) + w_peak * peak_var
    solver.Minimize(obj_expr)

    status_code = solver.Solve()
    if status_code not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        reason = (
            f"Optimization infeasible under grid_import_limit_kw={grid_import_limit_kw:.1f} kW "
            f"(minimum essential non-flexible net demand reaches {float(np.max(np.maximum(0.0, non_flex - solar))):.1f} kW, "
            f"total EV={ev_demand_kwh} kWh)."
        )
        return {
            "status": "Infeasible",
            "solver": "OR-Tools CBC MILP",
            "reason": reason,
            "verified": False,
            "cost_before_inr": round(cost_before, 2),
            "peak_before_kw": round(peak_before, 2),
        }

    schedule: List[Dict[str, Any]] = []
    grid_arr = []
    balance_errors = []
    soc_violations = 0
    for t in range(T):
        g_val = float(grid_imp[t].solution_value())
        c_val = float(chg[t].solution_value())
        d_val = float(dis[t].solution_value())
        s_val = float(soc[t + 1].solution_value())
        ev_val = float(ev_p[t].solution_value())
        fl_val = float(flex_p[t].solution_value())
        cur_val = float(curtail[t].solution_value())
        grid_arr.append(g_val)

        lhs = g_val + float(solar[t]) - cur_val + d_val
        rhs = float(non_flex[t]) + fl_val + ev_val + c_val
        balance_errors.append(abs(lhs - rhs))
        if s_val < soc_min_kwh - 1e-3 or s_val > soc_max_kwh + 1e-3:
            soc_violations += 1

        schedule.append(
            {
                "step": t,
                "hour": hours[t],
                "baseline_net_kw": round(float(baseline_net[t]), 2),
                "optimized_grid_kw": round(g_val, 2),
                "solar_kw": round(float(solar[t]), 2),
                "battery_charge_kw": round(c_val, 2),
                "battery_discharge_kw": round(d_val, 2),
                "battery_soc_pct": round(100.0 * s_val / battery_capacity_kwh, 2),
                "ev_charge_kw": round(ev_val, 2),
                "flexible_load_kw": round(fl_val, 2),
                "tariff_inr": float(tariff[t]),
            }
        )

    grid_np = np.asarray(grid_arr)
    cost_after = float(np.sum(grid_np * tariff) + np.max(grid_np) * (350.0 / 30.0))
    peak_after = float(np.max(grid_np))
    carbon_after = float(np.sum(grid_np * carbon))

    max_balance_err = float(max(balance_errors, default=0.0))
    flex_conservation_err = abs(sum(r["flexible_load_kw"] for r in schedule) - flex_total)
    verified = bool(max_balance_err < 1e-2 and soc_violations == 0 and flex_conservation_err < 0.5 and peak_after <= grid_import_limit_kw + 1e-2)

    return {
        "status": "Optimal" if status_code == pywraplp.Solver.OPTIMAL else "Feasible",
        "solver": "OR-Tools CBC MILP",
        "objective": objective,
        "horizon_hours": T,
        "verified": verified,
        "savings_label": "Simulated Counterfactual Optimization (Not Realized Utility Billing)",
        "cost_before_inr": round(cost_before, 2),
        "cost_after_inr": round(cost_after, 2),
        "cost_savings_inr": round(cost_before - cost_after, 2),
        "cost_savings_pct": round(100.0 * (cost_before - cost_after) / max(cost_before, 1.0), 2),
        "peak_before_kw": round(peak_before, 2),
        "peak_after_kw": round(peak_after, 2),
        "peak_reduction_kw": round(peak_before - peak_after, 2),
        "carbon_before_kg": round(carbon_before, 2),
        "carbon_after_kg": round(carbon_after, 2),
        "carbon_reduction_kg": round(carbon_before - carbon_after, 2),
        "constraints_check": {
            "max_energy_balance_error_kw": round(max_balance_err, 6),
            "soc_bounds_pct": [min_soc_pct, max_soc_pct],
            "soc_violations": soc_violations,
            "flex_load_conservation_error_kwh": round(flex_conservation_err, 4),
            "grid_limit_kw": grid_import_limit_kw,
            "grid_limit_respected": bool(peak_after <= grid_import_limit_kw + 1e-2),
        },
        "schedule": schedule,
    }
