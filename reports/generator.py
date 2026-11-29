"""Automated PDF, CSV, and HTML Reporting Engine Grounded in Verified Backend Telemetry & Results."""

from datetime import datetime, timezone
from io import BytesIO, StringIO
import json
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.analytics_store import AnalyticsStore
from backend.db_models import Incident, MaintenanceTicket, ModelRegistryEntry, OptimizationSchedule, SimulationExperiment
from ml_engine.adaptive.drift_mlops import compute_seasonal_and_feature_drift
from ml_engine.service import ml_engine_service


def _collect_report_rows(
    db: Session,
    report_type: str,
    building_id: Optional[str] = None,
) -> Tuple[str, str, List[Dict[str, Any]]]:
    store = AnalyticsStore()
    now_iso = datetime.now(timezone.utc).isoformat()
    source_label = "Backend SQLite/DuckDB + NEXUS ML Registry v2.0.0"

    if report_type in ("daily_intelligence", "weekly_monthly_consumption", "building_efficiency", "carbon_emissions", "financial_analysis"):
        rows = store.query_building_kpis("synthetic")
        if building_id and building_id != "all":
            rows = [r for r in rows if r["building_id"] == building_id]
        source_label = "Synthetic 8-Building Campus Telemetry Parquet/DuckDB (2024-2025)"
        return f"CAMPUS NEXUS — {report_type.replace('_', ' ').title()}", source_label, rows

    if report_type == "incident_investigation":
        incs = db.query(Incident).order_by(Incident.detected_at.desc()).limit(40).all()
        rows = [
            {
                "incident_id": i.incident_id,
                "building_id": i.building_id,
                "state": i.state,
                "severity": i.severity,
                "energy_loss_kwh": i.estimated_energy_loss_kwh,
                "financial_impact_inr": i.financial_impact_inr,
                "title": i.title[:60],
            }
            for i in incs
        ]
        return "CAMPUS NEXUS — Incident Investigation Report", "Operational SQLite Incidents Table", rows

    if report_type == "predictive_maintenance":
        tks = db.query(MaintenanceTicket).order_by(MaintenanceTicket.created_at.desc()).limit(40).all()
        rows = [
            {
                "ticket_id": t.ticket_id,
                "building_id": t.building_id,
                "equipment_id": t.equipment_id,
                "priority": t.priority,
                "status": t.status,
                "expected_savings_inr": t.expected_savings_inr,
            }
            for t in tks
        ]
        return "CAMPUS NEXUS — Predictive Maintenance Report", "Operational Maintenance Tickets", rows

    if report_type == "model_performance":
        summary = ml_engine_service.get_benchmark_summary()
        return "CAMPUS NEXUS — Model Performance Benchmark", "NEXUS ML Engine v2.0.0 (Strict Midnight Day-Ahead)", summary.get("forecast_leaderboard", [])

    if report_type == "energy_optimization":
        scheds = db.query(OptimizationSchedule).order_by(OptimizationSchedule.created_at.desc()).limit(20).all()
        rows = [
            {
                "schedule_id": s.schedule_id,
                "objective": s.objective,
                "status": s.status,
                "cost_before_inr": s.cost_before_inr,
                "cost_after_inr": s.cost_after_inr,
                "peak_before_kw": s.peak_before_kw,
                "peak_after_kw": s.peak_after_kw,
                "verified": s.verified,
            }
            for s in scheds
        ]
        return "CAMPUS NEXUS — Microgrid Optimization Report", "OR-Tools CBC MILP Counterfactual Schedules", rows

    if report_type == "simulation_experiment":
        exps = db.query(SimulationExperiment).order_by(SimulationExperiment.created_at.desc()).limit(25).all()
        rows = [
            {
                "experiment_id": e.experiment_id,
                "scenario": e.scenario_type,
                "building": e.building_id,
                "seed": e.seed,
                "opt_status": json.loads(e.optimized_json).get("status", "N/A"),
            }
            for e in exps
        ]
        return "CAMPUS NEXUS — Simulation Laboratory Report", "Simulation Experiments Log (Counterfactual)", rows

    if report_type == "data_quality_drift":
        drift = compute_seasonal_and_feature_drift(ml_engine_service._raw_df())
        return "CAMPUS NEXUS — Data Quality & Seasonal Drift Report", "Chronological PSI & KS Test Audit", drift.get("features", [])

    # system_reliability fallback
    models = db.query(ModelRegistryEntry).all()
    rows = [{"model_id": m.model_id, "family": m.family, "version": m.version, "stage": m.stage} for m in models]
    return "CAMPUS NEXUS — System Reliability & Registry Report", f"Generated {now_iso}", rows


def generate_report_bytes(
    db: Session,
    report_type: str,
    fmt: str = "html",
    building_id: Optional[str] = None,
) -> Tuple[bytes, str, str]:
    """Generate downloadable report bytes, media_type, and filename."""
    title, source_label, rows = _collect_report_rows(db, report_type, building_id)
    ts_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    df = pd.DataFrame(rows) if rows else pd.DataFrame([{"info": "No records matched filter."}])

    if fmt == "csv":
        buf = StringIO()
        buf.write(f"# {title}\n# Generated: {ts_str}\n# Source: {source_label}\n")
        df.to_csv(buf, index=False)
        return buf.getvalue().encode("utf-8"), "text/csv", f"nexus_{report_type}.csv"

    if fmt == "html":
        html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:system-ui,sans-serif;margin:32px;color:#0f172a;}}h1{{color:#065f46;}}
.meta{{background:#f0fdf4;border:1px solid #bbf7d0;padding:12px 16px;border-radius:8px;margin-bottom:20px;font-size:14px;}}
table{{border-collapse:collapse;width:100%;font-size:13px;}}th,td{{border:1px solid #cbd5e1;padding:8px;text-align:left;}}
th{{background:#065f46;color:white;}}</style></head>
<body><h1>{title}</h1>
<div class="meta"><strong>Generated:</strong> {ts_str} &nbsp;|&nbsp; <strong>Data Source:</strong> {source_label}</div>
{df.to_html(index=False, border=0)}
</body></html>"""
        return html.encode("utf-8"), "text/html", f"nexus_{report_type}.html"

    # PDF via ReportLab
    bio = BytesIO()
    doc = SimpleDocTemplate(bio, pagesize=letter, leftMargin=36, rightMargin=36, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    h_style = ParagraphStyle("NH", parent=styles["Heading1"], textColor=colors.HexColor("#064E3B"), fontSize=15)
    m_style = ParagraphStyle("NM", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#334155"))
    story = [
        Paragraph(title, h_style),
        Paragraph(f"Generated: {ts_str} | Source: {source_label}", m_style),
        Spacer(1, 12),
    ]
    cols = list(df.columns[:7])
    table_data = [cols] + [[str(r.get(c, ""))[:28] for c in cols] for r in df.head(35).to_dict(orient="records")]
    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#065F46")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
    ]))
    story.append(tbl)
    doc.build(story)
    return bio.getvalue(), "application/pdf", f"nexus_{report_type}.pdf"
