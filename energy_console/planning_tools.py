"""Interactive schedule search and blind replay of held-out hourly forecasts."""
import numpy as np
import pandas as pd
import streamlit as st

from .overview import building_name
from .src.day_ahead import OUTPUT, TIME, TARGET, ID
from .src.planner import compare_schedules, shift_load


def simulation(day, building, limit):
    original = day[day[ID].eq(building)].Expected
    campus = day.groupby(level=0).Expected.sum()
    schedule_view(original, campus, limit, "campus")


def schedule_view(original, total, limit, scope):
    st.caption(f"Minimize the {scope} peak. Planning limit: {limit:,.1f} kW.")
    duration = st.slider("Operating duration (hours)", 1, 24, 2)
    source = st.selectbox("Original start hour", range(25-duration), index=min(12, 24-duration))
    kw = st.number_input("Movable load (kW)", min_value=0., value=min(10., float(original.iloc[source:source+duration].min())))
    window = st.slider("Permitted operating window (end exclusive)", 0, 24, (0, 24))
    st.caption("The movable load must already be running for the full original window. All moves finish within this forecast day.")
    first, last = st.slider("Peak-price window (end exclusive)", 0, 24, (17, 22))
    off = st.number_input("Off-peak rate (INR/kWh)", min_value=0., value=6.2)
    high = st.number_input("Peak rate (INR/kWh)", min_value=0., value=11.4)
    rates = np.where((total.index.hour >= first) & (total.index.hour < last), high, off)
    try:
        table, best = compare_schedules(original, total, source, duration, kw, window, limit, rates)
    except ValueError as exc:
        st.warning(str(exc))
        return
    if scope == "meter":
        table = table.drop(columns="Building peak (kW)").rename(columns={
            "Campus peak (kW)": "Meter peak (kW)", "Campus energy charge (INR)": "Meter energy charge (INR)"})
    if best == source:
        st.info(f"Keep the current schedule. No permitted move reduces the {scope} peak by at least 0.01 kW.")
    else:
        st.success(f"Start at {best:02d}:00 to minimize {scope} peak demand.")
    st.caption("The current schedule is always included for comparison. Planning limits are advisory. Energy charges use the scenario rates above.")
    choice = st.selectbox("Compare a start time", table.index.tolist(), index=table.index.get_loc(best),
                          format_func=lambda h: f"{h:02d}:00" + (" (current)" if h == source else ""))
    st.dataframe(pd.DataFrame({"Current":table.loc[source], "Selected":table.loc[choice],
                               "Change":table.loc[choice]-table.loc[source]}).round(2))
    shifted = shift_load(original, source, choice, duration, kw)
    st.line_chart(pd.DataFrame({f"Current {scope}": total, f"Selected {scope}": total+(shifted-original)}),
                  y_label="Hourly average demand (kW)")
    st.caption(f"Daily {scope} energy in both schedules: {total.sum():,.1f} kWh.")
    with st.expander("All candidate schedules"):
        st.dataframe(table.round(2))


@st.cache_data
def replay_data():
    return pd.read_csv(OUTPUT / "evaluation.csv.gz", usecols=[TIME,ID,TARGET,"expected","high"],
                       parse_dates=[TIME]).set_index(TIME).sort_index()


def replay():
    history = replay_data()
    building = st.selectbox("Replay building", sorted(history[ID].unique()), format_func=building_name)
    readings = history[history[ID].eq(building)]
    days = readings.groupby(readings.index.normalize()).size()
    date = st.selectbox("Held-out day", days[days.eq(24)].index, format_func=lambda d: d.strftime("%d %b %Y"))
    frame = readings.loc[date:date+pd.Timedelta(hours=23)]
    limit = st.number_input("Replay planning limit (kW)", min_value=0.1,
                            value=max(0.1, round(float(frame.expected.max()),1)), key=f"replay_limit_{building}_{date.date()}")
    st.caption("Saved day-ahead predictions on synthetic data. The suggested scenario limit uses only the forecast for this day. An alert fires when the upper range reaches the limit.")
    forecast_peak = frame.expected.idxmax()
    st.write(f"Forecast peak: {frame.expected.max():.1f} kW at {forecast_peak:%H:%M}.")
    predicted = frame.high.ge(limit)
    st.write(f"Forecast alert hours: {', '.join(frame.index[predicted].strftime('%H:%M')) or 'none'}.")
    chart = frame[['expected','high']].rename(columns={'expected':'Expected','high':'Upper forecast'})
    if st.checkbox("Reveal recorded demand", key=f"reveal_{building}_{date.date()}_{limit}"):
        chart["Recorded"] = frame[TARGET]
        observed = frame[TARGET].ge(limit)
        actual_peak = frame[TARGET].idxmax()
        error_hours = abs((forecast_peak-actual_peak).total_seconds()) / 3600
        st.write(f"Recorded peak: {frame[TARGET].max():.1f} kW at {actual_peak:%H:%M}. Peak-time error: {error_hours:.0f} h.")
        outcome = np.select([predicted & observed, ~predicted & observed, predicted & ~observed],
                            ["Correct alert", "Missed crossing", "False alarm"], default="Correct clear")
        st.dataframe(pd.Series(outcome).value_counts().reindex(
            ["Correct alert","Missed crossing","False alarm","Correct clear"],fill_value=0).rename("Hours"))
        with st.expander("Hourly outcomes"):
            st.dataframe(chart.assign(Outcome=outcome).round(1))
    st.line_chart(chart.assign(Limit=limit), y_label="Hourly average demand (kW)")
