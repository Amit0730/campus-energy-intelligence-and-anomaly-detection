"""Streamlit overview and shared presentation of day-ahead demand."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .src.day_ahead import ID


def building_name(value):
    return value.replace("_", " ")


def priorities(day, spec):
    rows = []
    for building, group in day.groupby(ID):
        limit = st.session_state.get(f"saved_limit_{building}", spec["planning_limits"][building])
        expected = group.Expected.ge(limit)
        possible = group.Upper.ge(limit)
        first = group.index[possible][0] if possible.any() else None
        rows.append({
            "Building": building, "Limit (kW)": limit,
            "Expected over limit (h)": int(expected.sum()), "Range reaches limit (h)": int(possible.sum()),
            "First flagged hour": first.strftime("%H:%M") if first is not None else "-",
            "Peak expected / limit": group.Expected.max() / limit,
        })
    return pd.DataFrame(rows).sort_values(
        ["Expected over limit (h)", "Range reaches limit (h)", "Peak expected / limit"], ascending=False)


def demand_chart(hourly, band_label, limit=None):
    fig = go.Figure()
    if band_label:
        fig.add_scatter(x=hourly.index, y=hourly.Lower, mode="lines", line_width=0,
                        showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=hourly.index, y=hourly.Upper, mode="lines", line_width=0,
                        fill="tonexty", fillcolor="rgba(21,128,61,.16)", name=band_label,
                        customdata=hourly.Lower, hovertemplate="%{customdata:.1f} to %{y:.1f} kW<extra></extra>")
    fig.add_scatter(x=hourly.index, y=hourly.Expected, name="Expected demand", mode="lines",
                    line=dict(color="#15803d", width=3), hovertemplate="%{y:.1f} kW<extra></extra>")
    if limit is not None:
        fig.add_hline(y=limit, line_dash="dot", line_color="#a16207", annotation_text="Planning limit")
    fig.update_layout(height=320, margin=dict(l=0,r=10,t=12,b=0), hovermode="x unified",
                      legend=dict(orientation="h", y=-.22), yaxis_title="Hourly average demand (kW)",
                      xaxis_tickformat="%H:%M", yaxis_rangemode="tozero")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def show_building(building):
    st.session_state.campus_page = "Next 24 Hours"
    st.session_state.planner_tool = "Forecast"
    st.session_state.planner_building = building


def overview(day, spec):
    campus = day.groupby(level=0)[["Expected", "Lower", "Upper"]].sum()
    ranked = priorities(day, spec)
    flagged = ranked[ranked["Range reaches limit (h)"].gt(0)]
    peak = campus.Expected.idxmax()
    st.title("Campus overview")
    st.caption(f"Forecast for {peak:%A, %d %B %Y}  |  {len(ranked)} buildings  |  Synthetic demo data")
    energy, demand, attention = st.columns(3)
    energy.metric("Forecast daily energy", f"{campus.Expected.sum():,.0f} kWh")
    demand.metric(f"Expected peak at {peak:%H:%M}", f"{campus.at[peak, 'Expected']:,.1f} kW")
    attention.metric("Buildings reaching a planning limit", f"{len(flagged)} of {len(ranked)}",
                     help="Includes buildings whose upper forecast range reaches the selected limit.")
    chart, alerts = st.columns([1.8,1])
    with chart:
        st.subheader("Campus demand")
        show_range = st.toggle("Show combined building ranges")
        demand_chart(campus, "Combined building ranges" if show_range else None)
        if show_range:
            st.caption("Shading sums the individual building ranges. Campus-wide coverage has not been calibrated.")
    with alerts:
        st.subheader("Buildings to check")
        if flagged.empty:
            st.success("All buildings are forecast to stay below their planning limits.")
            st.caption("Closest to their limits")
            for _, row in ranked.head(3).iterrows():
                building = row["Building"]
                st.button(f"{building_name(building)} ({row['Peak expected / limit']:.0%} of limit)",
                          key=f"alert_{building}", on_click=show_building, args=(building,))
        for _, row in flagged.head(3).iterrows():
            building = row["Building"]
            hour = row["First flagged hour"]
            at_hour = day.loc[day[ID].eq(building) & (day.index.strftime("%H:%M") == hour)].iloc[0]
            expected = at_hour.Expected >= row["Limit (kW)"]
            reason = "Expected demand" if expected else "Upper forecast"
            with st.container(border=True):
                st.caption(f"{reason} reaches {row['Limit (kW)']:.1f} kW at {hour}.")
                st.button(building_name(building), key=f"alert_{building}", on_click=show_building, args=(building,))
    st.subheader("Building contribution")
    mode = st.radio("Compare building shares", ["At campus peak", "Daily energy"], horizontal=True)
    if mode == "At campus peak":
        values = day.loc[day.index == peak].set_index(ID).Expected
        unit = "kW"
        st.caption(f"All buildings measured at the same forecast hour, {peak:%H:%M}.")
    else:
        values = day.groupby(ID).Expected.sum()
        unit = "kWh"
        st.caption("Total forecast energy over the 24-hour day.")
    values = values.sort_values()
    if values.sum() > 0:
        shares = 100 * values / values.sum()
        chart = go.Figure(go.Bar(x=shares, y=[building_name(b) for b in values.index], orientation="h",
                                 marker_color=["#047443" if v == values.max() else "#74bd8a" for v in values],
                                 text=[f"{v:,.1f} {unit} ({pct:.1f}%)" for v,pct in zip(values,shares)],
                                 textposition="auto", hovertemplate="%{text}<extra></extra>"))
        chart.update_layout(xaxis_title="Share of campus total (%)", height=260, margin=dict(t=6,b=0),
                            yaxis_automargin=True)
        st.plotly_chart(chart, width="stretch")
