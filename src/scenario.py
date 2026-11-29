"""Energy Scenario Simulator Engine for schedule-window reductions and tariff/demand savings."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd


def is_hour_in_window(hour: int, start_hour: int, end_hour: int) -> bool:
    """Check whether hour (0-23) falls inside inclusive [start_hour, end_hour], supporting midnight wrap."""
    if start_hour <= end_hour:
        return start_hour <= hour <= end_hour
    return hour >= start_hour or hour <= end_hour


def validate_scenario_inputs(start_hour: int, end_hour: int, reduction_pct: float) -> None:
    """Validate schedule window hours [0, 23] and reduction percentage [0, 100]."""
    if not (0 <= int(start_hour) <= 23) or not (0 <= int(end_hour) <= 23):
        raise ValueError("start_hour and end_hour must be integers between 0 and 23.")
    if not (0.0 <= float(reduction_pct) <= 100.0):
        raise ValueError("reduction_pct must be between 0 and 100.")


def apply_single_adjustment(
    series: pd.Series,
    adjustment: Dict[str, Any],
    min_allowable_load: float = 0.0,
) -> tuple[pd.Series, bool]:
    """Apply a single schedule reduction adjustment to a datetime-indexed kWh series."""
    start_h = int(adjustment["start_hour"])
    end_h = int(adjustment["end_hour"])
    reduction_pct = float(adjustment["reduction_pct"])
    validate_scenario_inputs(start_h, end_h, reduction_pct)

    out = series.copy()
    hours = pd.to_datetime(out.index).hour
    mask = np.array([is_hour_in_window(int(h), start_h, end_h) for h in hours], dtype=bool)
    factor = 1.0 - (reduction_pct / 100.0)
    adjusted_vals = out.loc[mask] * factor

    capped = False
    if (adjusted_vals < min_allowable_load).any():
        capped = True
        adjusted_vals = np.maximum(adjusted_vals, min_allowable_load)
    out.loc[mask] = adjusted_vals
    return out, capped


def simulate_energy_scenario(
    baseline: pd.Series,
    adjustments: List[Dict[str, Any]],
    tariff_per_kwh: float = 8.5,
    demand_charge_per_kw: float = 350.0,
    min_allowable_load: float = 0.0,
) -> Dict[str, Any]:
    """Simulate cumulative schedule adjustments against baseline hourly kWh demand."""
    if tariff_per_kwh < 0:
        raise ValueError("tariff_per_kwh must be non-negative.")
    if demand_charge_per_kw < 0:
        raise ValueError("demand_charge_per_kw must be non-negative.")
    if (baseline < 0).any():
        raise ValueError("baseline cannot contain negative values.")

    scenario = baseline.copy()
    capped_any = False
    for adj in adjustments:
        scenario, capped = apply_single_adjustment(scenario, adj, min_allowable_load=min_allowable_load)
        capped_any = capped_any or capped

    baseline_sum = float(baseline.sum())
    scenario_sum = float(scenario.sum())
    kwh_saved = baseline_sum - scenario_sum
    pct_saved = (kwh_saved / baseline_sum * 100.0) if baseline_sum > 0 else 0.0
    energy_cost_saved = kwh_saved * float(tariff_per_kwh)
    peak_reduction_kw = max(0.0, float(baseline.max()) - float(scenario.max()))
    demand_savings = peak_reduction_kw * float(demand_charge_per_kw)

    return {
        "scenario_series": scenario,
        "kwh_saved": round(kwh_saved, 4),
        "pct_saved": round(pct_saved, 4),
        "energy_cost_saved_inr": round(energy_cost_saved, 4),
        "demand_cost_saved_inr": round(demand_savings, 4),
        "total_cost_saved_inr": round(energy_cost_saved + demand_savings, 4),
        "is_capped_warning": capped_any,
    }
