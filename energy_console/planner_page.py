"""Streamlit operations page for the evaluated day-ahead experiment."""
from contextlib import closing
import hashlib
import json
import secrets

import numpy as np
import pandas as pd
import streamlit as st

from .building_context import history, show_context
from .overview import building_name, demand_chart, priorities
from .src.day_ahead import ID, OUTPUT, TARGET
from .src.incidents import connect_reviews, investigation
from .planning_tools import replay, simulation, schedule_view
from .src.meter_upload import analyze_meter, inspect_meter
from .src.planner import ROOT, OUTCOMES, load_demo, review_ranking

demo_data = st.cache_data(show_spinner="Loading the evaluated campus model…")(load_demo)


def forecast_view(day, spec, building):
    selected = day[day[ID].eq(building)]
    def save_limit():
        st.session_state[f"saved_limit_{building}"] = st.session_state[f"limit_{building}"]

    limit = st.number_input("Building demand limit (kW)", min_value=0.1,
                            value=st.session_state.get(f"saved_limit_{building}", spec["planning_limits"][building]), on_change=save_limit,
                            key=f"limit_{building}")
    st.caption("The limit is a planning scenario. Demand is the average over each one-hour meter interval.")
    alerts = selected.assign(Status=np.select(
        [selected.Expected >= limit, selected.Upper >= limit],
        ["Expected to reach limit", "Upper range reaches limit"], default="Within limit"))
    risky = alerts[alerts.Status.ne("Within limit")]
    peak = selected.Expected.idxmax()
    st.metric("Expected peak", f"{selected.at[peak, 'Expected']:.1f} kW", f"{peak:%H:%M}", delta_color="off")
    if risky.empty:
        st.success("All hourly forecast ranges are below the limit.")
    else:
        st.warning(f"{len(risky)} hours warrant attention. First flagged hour: {risky.index[0]:%H:%M}.")
    demand_chart(selected, "Building forecast range", limit)
    coverage = spec["building_metrics"][building]["coverage"]
    st.caption(f"The range targets 80% hourly coverage. It contained {coverage:.1%} of held-out readings for this building.")
    if not risky.empty:
        st.dataframe(risky.drop(columns=ID).round(1))


    st.button("Find a better operating time", on_click=st.session_state.update,
              args=({"planner_tool": "Load shifting"},))


def feedback(events):
    st.caption("Reviews are saved on this server. Keep your private review key to reopen them in another session.")
    if "planner_workspace" not in st.session_state:
        st.session_state.planner_workspace = secrets.token_hex(16)
    key = st.text_input("Private review key", type="password", value=st.session_state.planner_workspace,
                        key="planner_key_input")
    if len(key) != 32 or any(c not in "0123456789abcdef" for c in key):
        st.info("Enter a 32-character lowercase hexadecimal review key.")
        return
    st.session_state.planner_workspace = key
    with closing(connect_reviews(ROOT / ".local/console-reviews.sqlite")) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS planner_labels
                   (workspace TEXT, event TEXT, outcome TEXT, PRIMARY KEY(workspace,event))""")
        labels = dict(db.execute("SELECT event,outcome FROM planner_labels WHERE workspace=?", (key,)))
        pending, result = review_ranking(events, labels)
        useful = sum(v in ("Confirmed waste", "Meter issue") for v in labels.values())
        st.write(f"{useful} actionable incidents out of {len(labels)} reviewed.")
        if result:
            k, learned, base = result
            st.caption(f"Later reviewed events, top {k}: learned ranking {learned:.0%} actionable, deviation ranking {base:.0%}.")
        else:
            st.caption("Ranked by absolute deviation until earlier reviews include 10 actionable and 10 expected cases and at least 10 later cases are available.")
        mode = st.radio("Incident queue", ["Awaiting review", "Previously reviewed"], horizontal=True)
        queue = pending if mode == "Awaiting review" else events[events.event_id.isin(labels)]
        if queue.empty:
            st.info("No incidents in this queue.")
            return
        event_id = st.selectbox("Building / incident start", queue.event_id, key=f"case_{mode}")
        event = queue[queue.event_id.eq(event_id)].iloc[0]
        st.write(f"{event.start} to {event.end} · {event.hours} hourly readings · {event.difference:+.1f} kWh versus forecast.")
        st.write(investigation(event))
        original = labels.get(event_id)
        outcome = st.selectbox("Inspection outcome", OUTCOMES,
                               index=OUTCOMES.index(original) if original else None, key=f"label_{key}_{event_id}_{original}")
        if st.button("Save inspection outcome", key=f"save_{key}_{event_id}_{original}", disabled=outcome is None):
            # Compare the previously displayed outcome to avoid overwriting another open tab.
            if original is None:
                cursor = db.execute("INSERT OR IGNORE INTO planner_labels VALUES(?,?,?)", (key,event_id,outcome))
            else:
                cursor = db.execute("UPDATE planner_labels SET outcome=? WHERE workspace=? AND event=? AND outcome=?",
                                    (outcome,key,event_id,original))
            db.commit()
            if cursor.rowcount:
                st.rerun()
            st.warning("This review changed. Reload the queue before editing.")


def incident_reviews():
    _, _, _, events, dates = demo_data()
    st.caption(f"Synthetic campus | Combined day-ahead detector | {dates['min']:%d %b %Y} through {dates['max']:%d %b %Y}. Consecutive flagged hours form one review case.")
    feedback(events)


def uploaded_plan():
    digest, name, result = st.session_state["active_meter_plan"]
    frame = pd.DataFrame(result["forecast"])
    profile = frame.set_index(pd.to_datetime(frame.timestamp, utc=True)).expected
    st.text(f"Uploaded meter: {name}")
    st.caption(f"Forecast for {profile.index[0]:%d %b %Y} | All times UTC | Single-meter scheduling")
    limit = st.number_input("Meter planning limit (kW)", min_value=0.1,
                            value=max(0.1, round(float(profile.max()),1)), key=f"meter_limit_{digest}")
    schedule_view(profile, profile, limit, "meter")


def meter_view():
    st.caption("Upload one meter with timestamp and kwh columns, at least 35 complete UTC days and consecutive hourly readings. Maximum 2 MB.")
    mode = st.radio("Meter source", ["Upload CSV", "Try a sample meter"], horizontal=True)
    if mode == "Try a sample meter":
        name = "Central Library - synthetic sample"
        raw = history()
        values = raw.loc[raw[ID].eq("Central_Library"), TARGET].tail(24*56)
        payload = values.rename("kwh").to_csv().encode()
        st.caption(f"Synthetic Central Library meter | {values.index.min():%d %b %Y} through {values.index.max():%d %b %Y} | hourly kWh. Demo timestamps are interpreted as UTC.")
    else:
        file = st.file_uploader("Hourly meter CSV", type=["csv"])
        if file is None:
            return
        if file.size > 2_000_000:
            st.warning("The CSV exceeds 2 MB.")
            return
        payload, name = file.getvalue(), file.name
    digest = hashlib.sha256(payload).hexdigest()
    try:
        _, summary, _ = inspect_meter(payload)
    except (ValueError, TypeError, UnicodeError) as exc:
        st.error(str(exc))
        return
    st.caption(summary)
    if st.button("Train and evaluate meter forecast"):
        try:
            st.session_state.planner_meter = (digest, analyze_meter(payload))
        except (ValueError, TypeError, UnicodeError) as exc:
            st.error(str(exc))
            return
    saved = st.session_state.get("planner_meter")
    if saved and saved[0] == digest:
        result = saved[1]
        st.write(f"Held-out period: {result['test_start']} through {result['test_end']} ({result['test_hours']} hours).")
        st.dataframe(pd.DataFrame(result["scores"]).T)
        st.line_chart(pd.DataFrame(result["forecast"]).set_index("timestamp"), y_label="Forecast (kWh)")
        st.button("Plan with this meter", on_click=st.session_state.update,
                  args=({"active_meter_plan": (digest, name, result), "planner_tool": "Meter plan"},))



def render():
    st.title("Next 24 Hours")
    options = ["Forecast", "Scorecard", "Forecast replay", "Load shifting", "Incident reviews", "Upload meter"]
    if "active_meter_plan" in st.session_state:
        options.append("Meter plan")
    view = st.radio("Planning tools", options, horizontal=True, key="planner_tool")
    if view == "Meter plan":
        uploaded_plan()
        return
    if view == "Upload meter":
        meter_view()
        return
    if view == "Incident reviews":
        incident_reviews()
        return
    day, scores, spec, _, dates = demo_data()
    if view in ("Forecast", "Load shifting"):
        st.caption(f"Synthetic campus | Forecast day {day.index.min():%d %b %Y} | Model: {spec['winner']}")
    if view in ("Forecast", "Load shifting"):
        if view == "Forecast":
            ranked = priorities(day, spec)
            st.subheader("Building demand outlook")
            outlook = ranked.assign(Building=ranked.Building.map(building_name)).rename(
                columns={"Peak expected / limit": "Expected peak (% of limit)"})
            outlook["Expected peak (% of limit)"] = outlook["Expected peak (% of limit)"].map(lambda ratio: f"{ratio:.0%}")
            outlook["Limit (kW)"] = outlook["Limit (kW)"].map(lambda limit: f"{limit:,.1f}")
            st.dataframe(outlook, hide_index=True, width="stretch")
            st.caption("Suggested planning limits use each building’s historical 95th percentile hourly demand. Set the actual limit below if known.")
        building = st.selectbox("Building", sorted(day[ID].unique()), key="planner_building", format_func=building_name)
        if view == "Forecast":
            forecast_view(day, spec, building)
            show_context(building, day.loc[day[ID].eq(building), "Expected"])
            with st.expander("Live 24-hour weather context (Open-Meteo)"):
                from src.live_weather import fetch_open_meteo_24h
                wx_df, wx_src = fetch_open_meteo_24h()
                st.caption(f"Weather telemetry source: {wx_src}")
                num_cols = wx_df.select_dtypes(include="number").columns
                wx_display = wx_df.copy()
                wx_display[num_cols] = wx_display[num_cols].round(2)
                st.dataframe(wx_display, width="stretch", hide_index=True)
        else:
            simulation(day, building, st.session_state.get(f"saved_limit_{building}", spec["planning_limits"][building]))
    elif view == "Forecast replay":
        replay()
    elif view == "Scorecard":
        st.write(f"Chronological test: {dates['min']:%d %b %Y} – {dates['max']:%d %b %Y}.")
        st.dataframe(scores.assign(Building=scores.Building.map(building_name)).round(2), hide_index=True)
        st.caption("All predictors use the same target hours. Peak timing uses complete days and compares the first highest hour of each day.")

        with st.expander("Independent real-meter benchmark"):
            measured = json.loads((OUTPUT / "real_meter.json").read_text())
            st.write(f"BDG2 education meter: {measured['building']}. Trained on {measured['train_year']}; evaluated on {measured['test_hours']:,} eligible hours in {measured['test_year']}.")
            st.table(pd.DataFrame(measured["scores"]).T.rename(columns={"MAE":"MAE (kWh)", "RMSE":"RMSE (kWh)"}))
            st.caption(f"Saved evaluation from Miller et al., Building Data Genome 2. [Source readings]({measured['source']})")
