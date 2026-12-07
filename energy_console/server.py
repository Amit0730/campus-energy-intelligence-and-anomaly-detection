"""Local energy operations console. Run from this directory with Python."""
from functools import lru_cache
import json
from pathlib import Path
import re
import secrets

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    from src.day_ahead import ID, TIME, TARGET, OUTPUT, confusion, forecast, future_features, load_predictor
    from src.meter_upload import analyze_meter
    from src.incidents import STATES, detect, group_incidents, investigation, reviews, save_review, inspection_report
except ModuleNotFoundError:
    from energy_console.src.day_ahead import ID, TIME, TARGET, OUTPUT, confusion, forecast, future_features, load_predictor
    from energy_console.src.meter_upload import analyze_meter
    from energy_console.src.incidents import STATES, detect, group_incidents, investigation, reviews, save_review, inspection_report

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"
DB = ROOT.parent / ".local" / "console-reviews.sqlite"
app = FastAPI(title="Campus Energy Operations")
DEMO_HOUR = pd.Timestamp("2025-09-25 02:00")


def records(frame):
    return json.loads(frame.to_json(orient="records", date_format="iso"))


@lru_cache
def assets():
    spec = json.loads((OUTPUT / "experiment.json").read_text())
    data = pd.read_csv(OUTPUT / "evaluation.csv.gz", parse_dates=[TIME], float_precision="round_trip")
    raw = pd.read_csv(DATA_DIR / "raw_campus_energy_data.csv", parse_dates=[TIME])
    return spec, data, raw, group_incidents(data, spec)


def _read_optional_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def workspace(request):
    key = request.cookies.get("energy_console", "")
    if not re.fullmatch(r"[a-f0-9]{32}", key):
        raise HTTPException(400, "Start a workspace by opening the overview.")
    return key


@app.get("/api/overview")
def overview(request: Request, days: int = 14, building: str = "all"):
    from fastapi.responses import JSONResponse

    spec, data, raw, incidents = assets()
    start = data[TIME].max().normalize() - pd.Timedelta(days=max(1, min(days, 108)) - 1)
    subset = data[data[TIME] >= start]
    raw_sub = raw[raw[TIME] >= start]
    if building != "all":
        subset = subset[subset[ID] == building]
        raw_sub = raw_sub[raw_sub[ID] == building]
    if subset.empty:
        raise HTTPException(400, "Choose a known building.")
    key = request.cookies.get("energy_console", "")
    if not re.fullmatch(r"[a-f0-9]{32}", key):
        key = secrets.token_hex(16)
    notes = reviews(DB, key)
    queue = incidents[(incidents.end >= start) & (incidents.building.isin(subset[ID]))].copy()
    queue["status"] = queue.event_id.map(lambda k: notes.get(k, ("Open",))[0])
    demo = incidents[(incidents.building == "Academic_Block_1") & (incidents.start <= DEMO_HOUR) & (incidents.end >= DEMO_HOUR)]
    grouped = subset.assign(flagged=detect(subset, spec)).groupby(ID)
    portfolio = grouped.agg(energy=(TARGET, "sum"), area=("area_sqm", "first"), alerts=("flagged", "sum")).reset_index()
    portfolio["intensity"] = portfolio.energy / portfolio.area
    if {"solar_generation_kwh", "net_grid_kwh", "power_factor"}.issubset(raw_sub.columns):
        raw_grp = raw_sub.groupby(ID).agg(
            solar=("solar_generation_kwh", "sum"),
            net_grid=("net_grid_kwh", "sum"),
            avg_pf=("power_factor", "mean"),
        )
        portfolio = portfolio.merge(raw_grp, on=ID, how="left")
    daily = subset.groupby(subset[TIME].dt.normalize())[[TARGET, "expected"]].sum().reset_index()
    row = subset.loc[subset[TARGET].idxmax()]
    solar_total = float(raw_sub["solar_generation_kwh"].sum()) if "solar_generation_kwh" in raw_sub else 0.0
    answer = JSONResponse(
        dict(
            start=str(start.date()),
            end=str(data[TIME].max().date()),
            buildings=sorted(data[ID].unique()),
            usage=float(subset[TARGET].sum()),
            solar_total=solar_total,
            open=int(queue.status.eq("Open").sum()),
            peak=float(row[TARGET]),
            peak_building=row[ID],
            daily=records(daily),
            portfolio=records(portfolio),
            incidents=records(queue),
            demo=demo.iloc[0].event_id if len(demo) else None,
        )
    )
    answer.set_cookie("energy_console", key, max_age=31536000, httponly=True, samesite="strict")
    return answer


@app.get("/api/telemetry")
def telemetry(building: str = "all", days: int = 30):
    """Return enriched solar, ToU billing, power quality, asset metadata, and events."""
    _, _, raw, _ = assets()
    start = raw[TIME].max().normalize() - pd.Timedelta(days=max(7, min(days, 730)) - 1)
    sub = raw[raw[TIME] >= start]
    if building != "all":
        sub = sub[sub[ID] == building]
    if sub.empty:
        raise HTTPException(400, "Choose a known building.")

    daily_cols = [c for c in [TARGET, "solar_generation_kwh", "net_grid_kwh", "hvac_power_kwh", "lighting_power_kwh", "equipment_power_kwh"] if c in sub.columns]
    daily = sub.groupby(sub[TIME].dt.normalize())[daily_cols].sum().reset_index()

    meta_df = _read_optional_csv(DATA_DIR / "building_metadata.csv")
    billing_df = _read_optional_csv(DATA_DIR / "monthly_billing_summary.csv")
    if building != "all" and not billing_df.empty:
        billing_df = billing_df[billing_df["building_id"] == building]
    monthly = (
        billing_df.groupby("year_month", as_index=False)[
            ["gross_kwh", "solar_kwh", "net_grid_kwh", "net_cost_inr", "demand_penalty_inr", "solar_savings_inr", "total_bill_inr"]
        ].sum()
        if not billing_df.empty
        else pd.DataFrame()
    )
    quality_df = _read_optional_csv(DATA_DIR / "data_quality_audit.csv")
    events_df = _read_optional_csv(DATA_DIR / "campus_events.csv")

    return dict(
        buildings=sorted(raw[ID].unique()),
        row_count=int(len(sub)),
        column_count=int(sub.shape[1]),
        total_solar_kwh=float(sub["solar_generation_kwh"].sum()) if "solar_generation_kwh" in sub else 0.0,
        total_net_kwh=float(sub["net_grid_kwh"].sum()) if "net_grid_kwh" in sub else float(sub[TARGET].sum()),
        avg_pf=float(sub["power_factor"].mean()) if "power_factor" in sub else 0.95,
        cmd_breaches=int(sub["cmd_breach_flag"].sum()) if "cmd_breach_flag" in sub else 0,
        daily=records(daily),
        metadata=records(meta_df),
        monthly_billing=records(monthly.tail(12)),
        quality=records(quality_df),
        events=records(events_df),
    )


def event_data(key):
    spec, data, _, incidents = assets()
    match = incidents[incidents.event_id == key]
    if match.empty:
        raise HTTPException(404, "Incident not found.")
    event = match.iloc[0]
    facility = data[data[ID] == event.building]
    context = facility[facility[TIME].between(event.start - pd.Timedelta(hours=12), event.end + pd.Timedelta(hours=12))]
    return event, context


@app.get("/api/incident")
def detail(request: Request, id: str):
    event, context = event_data(id)
    status, note, rev = reviews(DB, workspace(request)).get(id, ("Open", "", 0))
    return dict(
        event=records(event.to_frame().T)[0],
        readings=records(context[[TIME, TARGET, "expected"]]),
        action=investigation(event),
        status=status,
        note=note,
        revision=rev,
    )


class Review(BaseModel):
    id: str
    status: str
    note: str = Field(max_length=2000)
    revision: int = Field(ge=0)


@app.post("/api/incident")
def write_review(request: Request, change: Review):
    event_data(change.id)
    if change.status not in STATES:
        raise HTTPException(400, "Choose a valid status.")
    if not save_review(DB, workspace(request), change.id, change.status, change.note, change.revision):
        raise HTTPException(409, "A newer review exists. Reopen this incident before saving.")
    return {"saved": True}


@app.get("/api/report")
def report(request: Request, id: str, tariff: float = 8.5):
    from fastapi.responses import PlainTextResponse

    if not np.isfinite(tariff) or not 0 <= tariff <= 1000:
        raise HTTPException(400, "Enter a tariff from 0 to 1000.")
    event, context = event_data(id)
    status, note, _ = reviews(DB, workspace(request)).get(id, ("Open", "", 0))
    return PlainTextResponse(
        inspection_report(event, status, note, context[context[TIME].between(event.start, event.end)], tariff),
        headers={"Content-Disposition": 'attachment; filename="inspection-report.txt"'},
    )


@app.get("/api/forecast")
def demo_forecast(building: str):
    spec, _, raw, _ = assets()
    history = raw[raw[ID] == building]
    if history.empty:
        raise HTTPException(404, "Building not found.")
    features = future_features(history)
    expected = forecast(model(), spec["winner"], features)
    width = spec["widths"][building]
    return dict(
        model=spec["winner"],
        forecast=records(pd.DataFrame({TIME: features.index, "expected": expected, "low": np.maximum(0, expected - width), "high": expected + width})),
        coverage=spec["building_metrics"][building]["coverage"],
    )


@lru_cache
def model():
    return load_predictor(OUTPUT, assets()[0])


@app.get("/api/evidence")
def evidence(sensitivity: str = "Standard"):
    if sensitivity not in ("Conservative", "Standard", "Sensitive"):
        raise HTTPException(400, "Unknown sensitivity.")
    spec, data, _, _ = assets()
    bdg2_path = DATA_DIR / "bdg2" / "bdg2_benchmark_summary.json"
    bdg2_summary = json.loads(bdg2_path.read_text(encoding="utf8")) if bdg2_path.exists() else None
    return dict(
        experiment=spec,
        measured=json.loads((OUTPUT / "real_meter.json").read_text()),
        bdg2_campus=bdg2_summary,
        detectors={name: confusion(data.is_anomaly, detect(data, spec, name, sensitivity)) for name in spec["detectors"]},
    )


@app.post("/api/meter")
async def meter(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 2_000_000:
            raise HTTPException(413, "CSV is limited to 2 MB.")
    from starlette.concurrency import run_in_threadpool

    try:
        return await run_in_threadpool(analyze_meter, body)
    except (ValueError, TypeError, UnicodeError) as exc:
        raise HTTPException(400, str(exc)) from exc


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="site")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8540)
