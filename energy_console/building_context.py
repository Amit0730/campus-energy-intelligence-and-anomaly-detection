"""Historical context for the selected campus building."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .src.day_ahead import ID, TARGET, TIME
from .src.planner import ROOT

USES = {"hvac_power_kwh": "HVAC", "lighting_power_kwh": "Lighting", "equipment_power_kwh": "Equipment"}


@st.cache_data
def history():
    return pd.read_csv(ROOT / "data/raw_campus_energy_data.csv", parse_dates=[TIME],
                       usecols=[ID, TIME, TARGET, "building_type", "area_sqm", *USES]).set_index(TIME).sort_index()


def reference_days(building, date):
    data = history()
    selected = data.loc[(data[ID] == building) & (data.index >= date-pd.Timedelta(weeks=8)) &
                        (data.index < date) & (data.index.weekday == date.weekday())]
    dates = selected.index.normalize()
    return selected.loc[selected.groupby(dates)[TARGET].transform("count").eq(24)]


def show_context(building, expected):
    date = expected.index.min().normalize()
    readings = reference_days(building, date)
    if readings.empty:
        st.info("No complete matching weekdays in the previous eight weeks.")
        return
    by_day = readings.groupby(readings.index.normalize())[TARGET].sum()
    median = readings.groupby(readings.index.hour)[TARGET].median().reindex(expected.index.hour)
    median.index = expected.index
    delta = expected - median
    extreme = delta.abs().idxmax()
    st.subheader(f"Forecast vs. a typical {date:%A}")
    chart = go.Figure()
    chart.add_scatter(x=expected.index, y=median, name="Historical median", mode="lines",
                      line=dict(color="#475569", dash="dash"))
    chart.add_scatter(x=expected.index, y=expected, name="Forecast", mode="lines",
                      line=dict(color="#15803d", width=3))
    chart.update_layout(yaxis_title="Hourly average demand (kW)", xaxis_tickformat="%H:%M",
                        hovermode="x unified", height=285, margin=dict(t=12,b=0), legend_orientation="h")
    st.plotly_chart(chart, width="stretch")
    st.write(f"Largest difference at {extreme:%H:%M}: forecast {expected[extreme]:.1f} kW, "
             f"historical median {median[extreme]:.1f} kW ({delta[extreme]:+.1f} kW).")
    st.caption(f"Based on {len(by_day)} complete {date:%A}s from {by_day.index.min():%d %b} through {by_day.index.max():%d %b %Y}. Synthetic campus readings.")
    st.subheader("Building profile")
    use, area, typical = st.columns(3)
    use.metric("Building use", str(readings.building_type.iloc[-1]).replace("_"," "))
    area.metric("Floor area", f"{readings.area_sqm.iloc[-1]:,.0f} m²")
    typical.metric(f"Typical {date:%A} energy", f"{by_day.median():,.0f} kWh")
    components = readings[list(USES)].sum().rename(index=USES)
    if components.sum() > 0:
        shares = 100 * components / components.sum()
        st.caption("Share of modeled end-use energy on the reference days")
        st.write("   ·   ".join(f"{name} **{value:.1f}%**" for name, value in shares.items()))
