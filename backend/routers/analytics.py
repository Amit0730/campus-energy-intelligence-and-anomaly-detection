"""Analytics, Solar, Sustainability, Finance, Data Quality & Preserved Benchmarks (/api/v1/analytics)."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
import pandas as pd
from sqlalchemy.orm import Session

from backend.analytics_store import AnalyticsStore
from backend.config import LEGACY_WEBAPP_DIR
from backend.database import get_db
from backend.db_models import Incident, TelemetryLive
from backend.legacy_bridge import load_preserved_academic_benchmarks

router = APIRouter(prefix="/analytics", tags=["Analytics, Solar, Sustainability & Finance"])
_store = AnalyticsStore()


@router.get("/overview")
def campus_overview(
    dataset: str = Query(default="synthetic", pattern="^(synthetic|bdg2)$"),
    days: int = Query(default=30, ge=1, le=730),
    db: Session = Depends(get_db),
):
    building_kpis = _store.query_building_kpis(dataset=dataset)
    daily = _store.query_daily_summary(dataset=dataset, days=days)
    live_rows = db.query(TelemetryLive).order_by(TelemetryLive.id.desc()).limit(16).all()
    open_incidents = db.query(Incident).filter(Incident.state.notin_(["Closed", "Resolved", "Verified"])).count()
    total_kwh = sum(float(r.get("gross_kwh", 0.0)) for r in daily)
    total_solar = sum(float(r.get("solar_kwh", 0.0)) for r in daily)
    total_net_cost = sum(float(r.get("net_cost_inr", 0.0)) for r in daily)
    total_co2 = sum(float(r.get("net_co2_kg", 0.0)) for r in daily)
    return {
        "dataset": dataset,
        "data_origin_label": "Historical Real BDG2 (2016-2017)" if dataset == "bdg2" else "Historical Synthetic Campus (2024-2025)",
        "days_window": days,
        "summary": {
            "gross_energy_kwh": round(total_kwh, 2),
            "solar_generation_kwh": round(total_solar, 2),
            "solar_offset_pct": round(100.0 * total_solar / max(total_kwh, 1.0), 2),
            "net_cost_inr": round(total_net_cost, 2),
            "net_co2_kg": round(total_co2, 2),
            "active_incidents": open_incidents,
            "live_stream_records": db.query(TelemetryLive).count(),
        },
        "buildings": building_kpis,
        "daily_series": daily,
        "latest_live_readings": [
            {
                "building_id": r.building_id,
                "timestamp": r.timestamp.isoformat(),
                "total_power_kwh": r.total_power_kwh,
                "solar_generation_kwh": r.solar_generation_kwh,
                "data_source": r.data_source,
            }
            for r in live_rows
        ],
    }


@router.get("/daily")
def daily_series(
    dataset: str = Query(default="synthetic", pattern="^(synthetic|bdg2)$"),
    building_id: Optional[str] = Query(default="all"),
    days: int = Query(default=30, ge=1, le=730),
):
    return {"dataset": dataset, "building_id": building_id, "series": _store.query_daily_summary(dataset=dataset, building_id=building_id, days=days)}


@router.get("/hourly")
def hourly_series(
    dataset: str = Query(default="synthetic", pattern="^(synthetic|bdg2)$"),
    building_id: Optional[str] = Query(default="all"),
    limit: int = Query(default=168, ge=1, le=2000),
):
    return {"dataset": dataset, "building_id": building_id, "records": _store.query_hourly_slice(dataset=dataset, building_id=building_id, limit=limit)}


@router.get("/solar")
def solar_analytics(days: int = Query(default=60, ge=7, le=730)):
    daily = _store.query_daily_summary(dataset="synthetic", days=days)
    total_gross = sum(d["gross_kwh"] for d in daily)
    total_solar = sum(d["solar_kwh"] for d in daily)
    bdg2_solar_path = LEGACY_WEBAPP_DIR / "data" / "bdg2" / "bdg2_solar_sample.csv.gz"
    bobcat_summary = []
    if bdg2_solar_path.exists():
        sdf = pd.read_csv(bdg2_solar_path)
        grp = sdf.groupby("building_id", as_index=False).agg(
            records=("solar_kwh", "count"),
            total_electricity_kwh=("electricity_kwh", "sum"),
            total_solar_kwh=("solar_kwh", "sum"),
        )
        bobcat_summary = grp.round(2).to_dict(orient="records")
    return {
        "synthetic_solar_summary": {
            "days": days,
            "gross_kwh": round(total_gross, 2),
            "solar_kwh": round(total_solar, 2),
            "offset_pct": round(100.0 * total_solar / max(total_gross, 1.0), 2),
        },
        "daily_solar_vs_load": daily,
        "real_bdg2_bobcat_solar": bobcat_summary,
    }


@router.get("/sustainability")
def sustainability_metrics(days: int = Query(default=90, ge=7, le=730)):
    daily = _store.query_daily_summary(dataset="synthetic", days=days)
    kpis = _store.query_building_kpis(dataset="synthetic")
    total_co2 = sum(d["net_co2_kg"] for d in daily)
    total_solar = sum(d["solar_kwh"] for d in daily)
    avoided_co2 = total_solar * 0.78
    return {
        "window_days": days,
        "net_co2_kg": round(total_co2, 2),
        "solar_avoided_co2_kg": round(avoided_co2, 2),
        "building_eui_benchmark": kpis,
    }


@router.get("/finance")
def financial_intelligence():
    billing_path = LEGACY_WEBAPP_DIR / "data" / "monthly_billing_summary.csv"
    monthly = pd.read_csv(billing_path) if billing_path.exists() else pd.DataFrame()
    if monthly.empty:
        return {"monthly_campus_billing": [], "building_totals": []}
    campus_monthly = (
        monthly.groupby("year_month", as_index=False)[
            ["gross_kwh", "solar_kwh", "net_grid_kwh", "gross_cost_inr", "net_cost_inr", "solar_savings_inr", "demand_penalty_inr", "total_bill_inr"]
        ]
        .sum()
        .round(2)
        .to_dict(orient="records")
    )
    by_bldg = (
        monthly.groupby("building_id", as_index=False)[["net_cost_inr", "solar_savings_inr", "demand_penalty_inr", "total_bill_inr", "cmd_breach_hours"]]
        .sum()
        .round(2)
        .to_dict(orient="records")
    )
    return {"monthly_campus_billing": campus_monthly, "building_totals": by_bldg}


@router.get("/legacy-benchmarks")
def preserved_academic_benchmarks():
    """Return preserved academic model benchmarks, BDG2 results, SHAP, and audit tables."""
    return load_preserved_academic_benchmarks()
