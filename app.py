"""
Campus Energy Intelligence
Interactive Streamlit Dashboard
"""

import base64
import os
import sys

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# root code
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.bdg2_data import load_bdg2_artifacts
from src.explainability import EnergyExplainer
from src.pipeline import load_pipeline_artifacts
from src.tariff_engine import TOU_RATES_INR
from src.webapp_views import (
    render_academic_regimes_and_yoy,
    render_anomaly_diagnostics,
    render_data_explorer,
    render_model_diagnostics,
    render_solar_tariff_carbon,
)

# page config
st.set_page_config(
    page_title="Campus Energy Intelligence & Anomaly Detection",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
[data-testid="stMainBlockContainer"] { padding-top: 3.5rem; }
[data-testid="stSidebar"] { background: #f0fdf4; border-right: 1px solid #bbdfca; }
[data-testid="stSidebar"] h3, h1, h2, h3 { color: #14532d; }
[data-testid="stSidebar"] .stButton button { min-height: 2.25rem; border-radius: .55rem; }
[data-testid="stSidebar"] button[kind="primary"] { background: #047443; border-color: #047443; color: white; }
[data-testid="stMetric"] { background: #f0fdf4; padding: 1rem; border: 1px solid #c4e6ce; border-left: 4px solid #15803d; border-radius: .6rem; }
[data-testid="stMetricValue"] { color: #14532d; font-variant-numeric: tabular-nums; }
[data-testid="stTable"] thead { background: #e5f6ea; color: #14532d; }
.metric-card { border: 1px solid #c4e6ce; border-radius: .6rem; }
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_resource
def get_artifacts():
    """Load saved synthetic campus pipeline artifacts."""
    return load_pipeline_artifacts(data_dir="data", model_dir="saved_models")


@st.cache_resource
def get_bdg2_artifacts():
    """Load curated real-world BDG2 multi-building campus artifacts."""
    return load_bdg2_artifacts(out_dir="data/bdg2")


def _friendly(name: str) -> str:
    return str(name).replace("_", " ")


def _render_history(artifacts, bdg2, dataset_mode: str):
    is_real = dataset_mode.startswith("Real BDG2") and bool(bdg2)
    if is_real:
        df = bdg2["hourly_df"]
        test_df = bdg2["test_df"]
        summary = bdg2["summary"]
        st.title("Historical summary — Real BDG2 Campus")
        st.caption(
            f"Real measured meters from BDG2 {summary['site_id']} site ({len(summary['buildings'])} buildings, 2016–2017) | "
            f"Best 2017 model: {summary['best_model']}"
        )
        top_r2 = summary["model_comparison"][0]["Test R2"]
        total_anoms = int((test_df["detected_anomaly"] == 1).sum())
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Full Dataset Hours", f"{len(df):,} hrs", f"{df['building_id'].nunique()} Real Buildings")
        c2.metric("2017 Test Model R²", f"{top_r2:.4f}", summary["best_model"])
        c3.metric("2017 Flagged Anomalies", f"{total_anoms:,} events", f"{total_anoms/len(test_df)*100:.1f}% rate", delta_color="inverse")
        c4.metric("Total Measured Energy", f"{df['total_power_kwh'].sum()/1000:,.1f} MWh", "2016–2017")
        c5.metric("Avg Completeness", f"{bdg2['metadata_df']['completeness_pct'].mean():.2f}%", "Verified meters")
        billing_df = pd.DataFrame()
    else:
        df = artifacts["featured_df"]
        test_df = artifacts["test_results_df"]
        metrics_summary = artifacts["metrics_summary"]
        billing_df = artifacts.get("monthly_billing_df", pd.DataFrame())
        st.title("Historical summary — Enriched Campus Telemetry")
        st.caption(
            f"2-year synthetic multi-building telemetry ({len(df):,} rows across {df['building_id'].nunique()} facilities) "
            "with rooftop solar PV, ToU tariffs, and grid carbon."
        )
        total_anomalies = int((test_df["detected_anomaly"] == 1).sum())
        total_wasted_kwh = float(test_df["wasted_energy_kwh"].sum())
        total_wasted_cost = float(test_df["financial_loss_inr"].sum())
        total_solar_mwh = float(df["solar_generation_kwh"].sum() / 1000.0) if "solar_generation_kwh" in df else 0.0
        total_solar_savings = float(df["solar_savings_inr"].sum()) if "solar_savings_inr" in df else 0.0
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Total Monitored Hours", f"{len(df):,} hrs", f"{df['building_id'].nunique()} Buildings")
        c2.metric("Top Model Test R²", f"{metrics_summary['model_comparison'][0]['Test R2']:.4f}", artifacts["best_model_name"])
        c3.metric("Test Anomalies", f"{total_anomalies:,} events", f"{total_anomalies/len(test_df)*100:.1f}% rate", delta_color="inverse")
        c4.metric("Test Wastage Loss", f"₹ {total_wasted_cost:,.0f}", f"{total_wasted_kwh:,.0f} kWh", delta_color="inverse")
        c5.metric("2-Yr Solar PV Output", f"{total_solar_mwh:,.1f} MWh", f"₹ {total_solar_savings:,.0f} saved")

    st.markdown("---")
    st.markdown("#### Campus Aggregated Load Timeline (Full Range & Resolution)")
    min_d, max_d = df["timestamp"].min().date(), df["timestamp"].max().date()
    f1, f2 = st.columns([1.4, 1])
    with f1:
        date_rng = st.date_input(
            "Timeline Window",
            value=(max(min_d, max_d - pd.Timedelta(days=90)), max_d),
            min_value=min_d,
            max_value=max_d,
            key="hist_range",
        )
    with f2:
        freq = st.radio("Resolution", ["Daily", "Hourly", "Monthly"], horizontal=True, key="hist_freq")

    sub = df.copy()
    if isinstance(date_rng, tuple) and len(date_rng) == 2:
        sub = sub[(sub["timestamp"] >= pd.Timestamp(date_rng[0])) & (sub["timestamp"] <= pd.Timestamp(date_rng[1]) + pd.Timedelta(hours=23))]

    agg_cols = [c for c in ["total_power_kwh", "solar_generation_kwh", "net_grid_kwh"] if c in sub.columns]
    if freq == "Hourly":
        ts_df = sub.groupby("timestamp", as_index=False)[agg_cols].sum()
    else:
        rule = "D" if freq == "Daily" else "ME"
        ts_df = sub.set_index("timestamp")[agg_cols].resample(rule).sum().reset_index()

    fig_agg = go.Figure()
    fig_agg.add_trace(go.Scatter(x=ts_df["timestamp"], y=ts_df["total_power_kwh"], mode="lines", name="Gross Load (kWh)", line=dict(color="#047857", width=2.2)))
    if "solar_generation_kwh" in ts_df.columns:
        fig_agg.add_trace(go.Scatter(x=ts_df["timestamp"], y=ts_df["solar_generation_kwh"], mode="lines", name="Solar PV (kWh)", line=dict(color="#F59E0B", width=1.8)))
    if "net_grid_kwh" in ts_df.columns:
        fig_agg.add_trace(go.Scatter(x=ts_df["timestamp"], y=ts_df["net_grid_kwh"], mode="lines", name="Net Grid Import (kWh)", line=dict(color="#334155", width=1.8, dash="dot")))
    fig_agg.update_layout(height=360, hovermode="x unified", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    st.plotly_chart(fig_agg, config={"displayModeBar": False}, width="stretch")

    if not billing_df.empty:
        st.markdown("#### Monthly Campus Utility Billing, Solar Savings & Demand Penalties")
        m_bill = billing_df.groupby("year_month", as_index=False).agg(
            gross_mwh=("gross_kwh", lambda s: round(s.sum() / 1000, 1)),
            solar_mwh=("solar_kwh", lambda s: round(s.sum() / 1000, 1)),
            net_grid_mwh=("net_grid_kwh", lambda s: round(s.sum() / 1000, 1)),
            net_energy_cost_inr=("net_cost_inr", "sum"),
            demand_penalty_inr=("demand_penalty_inr", "sum"),
            total_bill_inr=("total_bill_inr", "sum"),
            solar_savings_inr=("solar_savings_inr", "sum"),
        )
        st.dataframe(m_bill.round(1), width="stretch", hide_index=True)

    st.markdown("#### Monitored Facilities Health Overview")
    b_summary = []
    for b_name, grp in df.groupby("building_id"):
        t_grp = test_df[test_df["building_id"] == b_name]
        row = {
            "Building": _friendly(b_name),
            "Type": str(grp["building_type"].iloc[0]),
            "Area (m²)": f"{float(grp['area_sqm'].iloc[0]):,.0f}",
            "Avg Load (kW)": f"{grp['total_power_kwh'].mean():.1f}",
            "Peak Load (kW)": f"{grp['total_power_kwh'].max():.1f}",
            "Test Alerts": int((t_grp["detected_anomaly"] == 1).sum()),
        }
        if "solar_offset_pct" in grp:
            row["Solar Offset (%)"] = round(float(grp["solar_offset_pct"].mean()), 1)
        if "power_factor" in grp:
            row["Avg PF"] = round(float(grp["power_factor"].mean()), 3)
        b_summary.append(row)
    st.dataframe(pd.DataFrame(b_summary), width="stretch", hide_index=True)


def _render_eda(artifacts, bdg2, dataset_mode: str):
    is_real = dataset_mode.startswith("Real BDG2") and bool(bdg2)
    df = bdg2["hourly_df"] if is_real else artifacts["featured_df"]
    events_df = pd.DataFrame() if is_real else artifacts.get("campus_events_df", pd.DataFrame())
    billing_df = pd.DataFrame() if is_real else artifacts.get("monthly_billing_df", pd.DataFrame())
    bdg2_solar_df = bdg2.get("solar_df", pd.DataFrame()) if bdg2 else pd.DataFrame()

    st.subheader(
        f"Campus Energy & Weather EDA ({'Real BDG2 Fox Campus' if is_real else 'Enriched Synthetic Campus'})",
        anchor=False,
    )
    buildings = sorted(df["building_id"].unique())
    c_sel1, c_sel2 = st.columns([1.2, 1.3])
    with c_sel1:
        b_select = st.selectbox("Select Campus Building", buildings, format_func=_friendly, key="eda_building")
    min_d, max_d = df["timestamp"].min().date(), df["timestamp"].max().date()
    with c_sel2:
        eda_rng = st.date_input("Analysis Window", value=(min_d, max_d), min_value=min_d, max_value=max_d, key="eda_rng")

    b_df = df[df["building_id"] == b_select].copy()
    if isinstance(eda_rng, tuple) and len(eda_rng) == 2:
        b_df = b_df[(b_df["timestamp"] >= pd.Timestamp(eda_rng[0])) & (b_df["timestamp"] <= pd.Timestamp(eda_rng[1]) + pd.Timedelta(hours=23))]

    tab_names = [
        "🕒 Diurnal & Weekly Patterns",
        "🌡️ Weather Correlations",
        "📅 Calendar & YoY Regimes",
        "☀️ Solar, Tariff & Power Quality",
        "📆 Hourly Heatmap",
    ]
    if not is_real:
        tab_names.insert(2, "🔌 Sub-Metering Breakdown")
    tabs = st.tabs(tab_names)
    idx = 0

    with tabs[idx]:
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            diurnal = b_df.groupby(["hour", "is_weekend"])["total_power_kwh"].mean().reset_index()
            diurnal["Day Type"] = diurnal["is_weekend"].map({0: "Weekday", 1: "Weekend"})
            fig_diurn = px.line(
                diurnal,
                x="hour",
                y="total_power_kwh",
                color="Day Type",
                title="24-Hour Mean Consumption Curve (Weekday vs Weekend)",
                labels={"hour": "Hour of Day (0-23)", "total_power_kwh": "Mean Consumption (kWh)"},
                color_discrete_map={"Weekday": "#059669", "Weekend": "#F59E0B"},
            )
            st.plotly_chart(fig_diurn, config={"displayModeBar": False}, width="stretch")
        with col_d2:
            dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            fig_box = px.box(
                b_df,
                x="day_name",
                y="total_power_kwh",
                category_orders={"day_name": dow_order},
                color="day_name",
                title="Load Spread by Day of Week",
                labels={"day_name": "Day", "total_power_kwh": "Electricity (kWh)"},
            )
            fig_box.update_layout(showlegend=False)
            st.plotly_chart(fig_box, config={"displayModeBar": False}, width="stretch")
    idx += 1

    with tabs[idx]:
        col_w1, col_w2 = st.columns(2)
        with col_w1:
            color_col = "occupancy_rate" if "occupancy_rate" in b_df.columns else "hour"
            fig_scat = px.scatter(
                b_df.sample(min(2500, len(b_df)), random_state=42),
                x="temperature_c",
                y="total_power_kwh",
                color=color_col,
                color_continuous_scale="Viridis",
                title="Electricity Consumption vs Outdoor Temperature (°C)",
                labels={"temperature_c": "Temperature (°C)", "total_power_kwh": "Electricity (kWh)"},
            )
            st.plotly_chart(fig_scat, config={"displayModeBar": False}, width="stretch")
        with col_w2:
            corr_cols = [
                c
                for c in [
                    "total_power_kwh", "net_grid_kwh", "solar_generation_kwh",
                    "temperature_c", "humidity_pct", "solar_radiation_wm2",
                    "wind_speed_ms", "occupancy_rate", "cooling_degree_hours", "power_factor",
                ]
                if c in b_df.columns
            ]
            fig_corr = px.imshow(
                b_df[corr_cols].corr(),
                text_auto=".2f",
                aspect="auto",
                color_continuous_scale="Greens",
                title="Correlation Matrix Across Telemetry & Weather",
            )
            st.plotly_chart(fig_corr, config={"displayModeBar": False}, width="stretch")
    idx += 1

    if not is_real:
        with tabs[idx]:
            sub_freq = st.radio("Sub-Metering Resolution", ["Daily Mean", "Hourly (Last 14 Days)"], horizontal=True, key="sub_res")
            if sub_freq == "Hourly (Last 14 Days)":
                sub_comp = b_df[["timestamp", "hvac_power_kwh", "lighting_power_kwh", "equipment_power_kwh"]].tail(336)
            else:
                sub_comp = (
                    b_df.set_index("timestamp")[["hvac_power_kwh", "lighting_power_kwh", "equipment_power_kwh"]]
                    .resample("D")
                    .sum()
                    .reset_index()
                )
            fig_sub = go.Figure()
            fig_sub.add_trace(go.Scatter(x=sub_comp["timestamp"], y=sub_comp["hvac_power_kwh"], name="HVAC", stackgroup="one", fillcolor="rgba(51, 65, 85, 0.7)"))
            fig_sub.add_trace(go.Scatter(x=sub_comp["timestamp"], y=sub_comp["lighting_power_kwh"], name="Lighting", stackgroup="one", fillcolor="rgba(100, 116, 139, 0.6)"))
            fig_sub.add_trace(go.Scatter(x=sub_comp["timestamp"], y=sub_comp["equipment_power_kwh"], name="Equipment / Plug Load", stackgroup="one", fillcolor="rgba(5, 150, 105, 0.6)"))
            fig_sub.update_layout(title="Sub-System Stacked Energy Draw", yaxis_title="Energy (kWh)", hovermode="x unified")
            st.plotly_chart(fig_sub, config={"displayModeBar": False}, width="stretch")
        idx += 1

    with tabs[idx]:
        render_academic_regimes_and_yoy(b_df, events_df)
    idx += 1

    with tabs[idx]:
        if is_real:
            render_solar_tariff_carbon(df, pd.DataFrame(), bdg2_solar_df)
        else:
            render_solar_tariff_carbon(df, billing_df, bdg2_solar_df)
    idx += 1

    with tabs[idx]:
        pivot_table = b_df.pivot_table(index="day_name", columns="hour", values="total_power_kwh", aggfunc="mean").reindex(
            ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        )
        fig_heat = px.imshow(pivot_table, labels=dict(x="Hour of Day", y="Day of Week", color="Avg kWh"), color_continuous_scale="Teal")
        st.plotly_chart(fig_heat, config={"displayModeBar": False}, width="stretch")


def _render_benchmarks(artifacts, bdg2, dataset_mode: str):
    is_real = dataset_mode.startswith("Real BDG2") and bool(bdg2)
    st.subheader(
        f"Multi-Building Energy Benchmarking & Efficiency Scorecard ({'Real BDG2 Fox' if is_real else 'Enriched Campus'})",
        anchor=False,
    )
    if is_real:
        df = bdg2["hourly_df"]
        meta_df = bdg2["metadata_df"].set_index("building_id")
        records = []
        for b_name, b_data in df.groupby("building_id"):
            m_row = meta_df.loc[b_name]
            area = float(m_row["sqm"])
            annual_kwh = b_data["total_power_kwh"].sum() / (len(b_data) / 8760.0)
            eui = annual_kwh / area
            avg_p = b_data["total_power_kwh"].mean()
            peak_p = b_data["total_power_kwh"].max()
            records.append(
                {
                    "Building Name": _friendly(b_name),
                    "Type": m_row["primaryspaceusage"],
                    "Sub-Use": m_row["sub_primaryspaceusage"],
                    "Year Built": int(m_row["yearbuilt"]) if pd.notna(m_row["yearbuilt"]) else None,
                    "Area (m²)": f"{area:,.0f}",
                    "Annual Energy (kWh)": f"{annual_kwh:,.0f}",
                    "EUI (kWh/m²/yr)": round(eui, 1),
                    "Peak Demand (kW)": round(peak_p, 1),
                    "Peak-to-Avg (PAR)": round(peak_p / avg_p if avg_p > 0 else 1.0, 2),
                    "Completeness (%)": m_row["completeness_pct"],
                }
            )
        eui_df = pd.DataFrame(records)
        st.dataframe(eui_df, width="stretch", hide_index=True)
    else:
        featured_df = artifacts["featured_df"]
        building_profiles = artifacts["building_profiles"]
        meta_df = artifacts.get("building_metadata_df", pd.DataFrame())
        meta_map = meta_df.set_index("building_id").to_dict(orient="index") if not meta_df.empty else {}
        eui_records = []
        for b_name, b_info in building_profiles.items():
            b_data = featured_df[featured_df["building_id"] == b_name]
            annual_kwh = b_data["total_power_kwh"].sum() / (len(b_data) / 8760.0)
            area = b_info["area_sqm"]
            eui = annual_kwh / area
            avg_p = b_data["total_power_kwh"].mean()
            peak_p = b_data["total_power_kwh"].max()
            par = peak_p / avg_p if avg_p > 0 else 1.0
            meta_row = meta_map.get(b_name, {})
            ecbc_target = float(meta_row.get("ecbc_target_eui", b_info.get("ecbc_target_eui", 110.0)))
            solar_offset = float(b_data["solar_offset_pct"].mean()) if "solar_offset_pct" in b_data else 0.0
            avg_pf = float(b_data["power_factor"].mean()) if "power_factor" in b_data else 0.95
            status = "Compliant (Below ECBC)" if eui <= ecbc_target else "Above ECBC Benchmark"
            eui_records.append(
                {
                    "Building Name": _friendly(b_name),
                    "Type": b_info["type"],
                    "Zone": b_info.get("zone_label", "-"),
                    "Area (m²)": f"{area:,}",
                    "Connected Load (kW)": b_info.get("connected_load_kw", "-"),
                    "Solar PV (kWp)": b_info.get("rooftop_solar_kwp", "-"),
                    "EUI (kWh/m²/yr)": round(eui, 1),
                    "ECBC Target": ecbc_target,
                    "Solar Offset (%)": round(solar_offset, 1),
                    "Avg PF": round(avg_pf, 3),
                    "PAR": round(par, 2),
                    "Peak (kW)": round(peak_p, 1),
                    "Benchmark Status": status,
                }
            )
        eui_df = pd.DataFrame(eui_records)
        st.dataframe(eui_df, width="stretch", hide_index=True)

    st.markdown("---")
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        fig_eui = px.bar(
            eui_df,
            x="Building Name",
            y="EUI (kWh/m²/yr)",
            color="Type",
            title="Energy Use Intensity Comparison (kWh / m² / year)",
            text="EUI (kWh/m²/yr)",
        )
        if not is_real and "ECBC Target" in eui_df.columns:
            fig_eui.add_trace(go.Scatter(x=eui_df["Building Name"], y=eui_df["ECBC Target"], mode="markers+lines", name="ECBC Target EUI", line=dict(color="#DC2626", dash="dash")))
        st.plotly_chart(fig_eui, config={"displayModeBar": False}, width="stretch")
    with col_b2:
        par_col = "Peak-to-Avg (PAR)" if is_real else "PAR"
        fig_par = px.bar(
            eui_df,
            x="Building Name",
            y=par_col,
            color="Type",
            title="Peak-to-Average Ratio (Grid Stress Metric)",
            text=par_col,
        )
        st.plotly_chart(fig_par, config={"displayModeBar": False}, width="stretch")


def main():
    groups = {
        "Operations": {
            "Overview": "Campus overview",
            "Next 24 Hours": "Next 24 Hours",
            "Anomaly Detection & Wastage": "Incidents",
        },
        "Analysis": {
            "Data Explorer & Quality": "Data Explorer & Quality",
            "Demand Forecasting & Models": "Forecast performance",
            "Exploratory Data Analysis": "Energy patterns",
            "Building Benchmarks & EUI": "Building comparison",
            "What-If Scenario Simulator": "Scenarios",
            "History": "Historical summary",
        },
        "Project": {"About Us": "About the project"},
    }
    menu = st.session_state.setdefault("campus_page", "Overview")
    with st.sidebar:
        st.subheader("Campus Energy")
        dataset_mode = st.radio(
            "Dataset Source",
            ["Synthetic Enriched (8 Buildings)", "Real BDG2 Campus (8 Buildings)"],
            key="dataset_mode",
            help="Switch between the 2-year enriched campus telemetry and verified real meters from Building Data Genome 2 (Fox + Bobcat).",
        )
        st.markdown("---")
        for section, pages in groups.items():
            st.caption(section)
            for page, label in pages.items():
                st.button(
                    label,
                    key=f"nav_{page}",
                    width="stretch",
                    type="primary" if page == menu else "secondary",
                    on_click=st.session_state.update,
                    args=({"campus_page": page},),
                )

    if menu == "Overview":
        from energy_console.overview import overview
        from energy_console.planner_page import demo_data

        day, _, spec, _, _ = demo_data()
        overview(day, spec)
        return

    if menu == "Demand Forecasting & Models":
        view = st.radio("Forecast performance", ["Model comparison", "What drives the forecast?"], horizontal=True)
        if view == "What drives the forecast?":
            menu = "SHAP"

    if menu == "Next 24 Hours":
        from energy_console.planner_page import render

        render()
        return

    if menu == "Anomaly Detection & Wastage":
        st.title("Incidents")
        incident_view = st.radio("Incident dataset", ["Historical alerts", "Day-ahead reviews"], horizontal=True)
        if incident_view == "Day-ahead reviews":
            from energy_console.planner_page import incident_reviews

            incident_reviews()
            return

    try:
        artifacts = get_artifacts()
    except Exception as e:
        st.error(f"Artifacts not found. Please run train.py first.\n\nError: {e}")
        return

    bdg2 = get_bdg2_artifacts()
    featured_df = artifacts["featured_df"]
    test_df = artifacts["test_results_df"]
    models = artifacts["models"]
    best_model_name = artifacts["best_model_name"]
    metrics_summary = artifacts["metrics_summary"]
    building_profiles = artifacts["building_profiles"]
    shap_importance_df = artifacts["shap_importance_df"]

    if menu == "Data Explorer & Quality":
        render_data_explorer(artifacts, bdg2, dataset_mode)

    elif menu == "History":
        _render_history(artifacts, bdg2, dataset_mode)

    elif menu == "Exploratory Data Analysis":
        _render_eda(artifacts, bdg2, dataset_mode)

    elif menu == "Demand Forecasting & Models":
        is_real = dataset_mode.startswith("Real BDG2") and bool(bdg2)
        st.subheader(
            f"Supervised Energy Forecasting & Model Benchmark ({'Real BDG2 Fox Campus' if is_real else 'Enriched Synthetic Campus'})",
            anchor=False,
        )
        comp_records = bdg2["summary"]["model_comparison"] if is_real else metrics_summary["model_comparison"]
        st.markdown("#### Model Benchmark Leaderboard")
        st.dataframe(pd.DataFrame(comp_records), width="stretch", hide_index=True)

        st.markdown("---")
        st.markdown("#### Interactive Time-Series Forecasting")
        if is_real:
            r_test = bdg2["test_df"]
            c_b, c_days = st.columns([2, 1])
            with c_b:
                b_choice = st.selectbox("Select Real Building", sorted(r_test["building_id"].unique()), format_func=_friendly)
            with c_days:
                forecast_window = st.slider("Test Horizon (Days)", min_value=3, max_value=60, value=14)
            slice_b = r_test[r_test["building_id"] == b_choice].tail(forecast_window * 24).copy()
            slice_b["chosen_forecast_kwh"] = slice_b["forecast_kwh"]
            pred_label = f"{bdg2['summary']['best_model']} (Real 2017 Holdout)"
        else:
            c_b, c_m, c_days = st.columns([1.5, 1.5, 1])
            with c_b:
                b_choice = st.selectbox("Select Building", list(building_profiles.keys()), format_func=_friendly)
            with c_m:
                model_choice = st.selectbox(
                    "Select Trained Model",
                    list(models.keys()),
                    index=list(models.keys()).index(best_model_name) if best_model_name in models else 0,
                )
            with c_days:
                forecast_window = st.slider("Test Horizon (Days)", min_value=3, max_value=60, value=14)
            b_test = test_df[test_df["building_id"] == b_choice].copy()
            selected_model = models[model_choice]
            b_test["chosen_forecast_kwh"] = np.round(selected_model.predict(b_test[artifacts["feature_cols"]]), 2)
            slice_b = b_test.tail(forecast_window * 24)
            pred_label = f"{model_choice} Forecast"

        fig_fore = go.Figure()
        fig_fore.add_trace(go.Scatter(x=slice_b["timestamp"], y=slice_b["total_power_kwh"], mode="lines", name="Ground Truth Actual (kWh)", line=dict(color="#1F2937", width=2)))
        fig_fore.add_trace(go.Scatter(x=slice_b["timestamp"], y=slice_b["chosen_forecast_kwh"], mode="lines", name=pred_label, line=dict(color="#059669", width=2.5, dash="dot", shape="spline")))
        fig_fore.update_layout(title=f"Actual vs Predicted Load ({_friendly(b_choice)}) - Last {forecast_window} Days", xaxis_title="Timestamp", yaxis_title="Electricity (kWh)", hovermode="x unified", height=390)
        st.plotly_chart(fig_fore, config={"displayModeBar": False}, width="stretch")

        residuals = slice_b["total_power_kwh"] - slice_b["chosen_forecast_kwh"]
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            fig_res_dist = px.histogram(residuals, nbins=35, title="Residual Error Distribution (e = y - ŷ)", labels={"value": "Error (kWh)"}, color_discrete_sequence=["#10B981"])
            st.plotly_chart(fig_res_dist, config={"displayModeBar": False}, width="stretch")
        with col_r2:
            fig_qq = px.scatter(x=slice_b["chosen_forecast_kwh"], y=slice_b["total_power_kwh"], title="Predicted vs Actual Scatter Plot", labels={"x": "Predicted (kWh)", "y": "Actual (kWh)"})
            min_val = min(slice_b["chosen_forecast_kwh"].min(), slice_b["total_power_kwh"].min())
            max_val = max(slice_b["chosen_forecast_kwh"].max(), slice_b["total_power_kwh"].max())
            fig_qq.add_shape(type="line", x0=min_val, y0=min_val, x1=max_val, y1=max_val, line=dict(color="#64748b", dash="dash"))
            st.plotly_chart(fig_qq, config={"displayModeBar": False}, width="stretch")

        render_model_diagnostics(
            bdg2["test_df"] if is_real else test_df,
            bdg2["per_building_df"] if is_real else artifacts.get("per_building_metrics_df", pd.DataFrame()),
            pd.DataFrame() if is_real else artifacts.get("shap_dependence_df", pd.DataFrame()),
            bdg2,
        )

    elif menu == "Anomaly Detection & Wastage":
        is_real = dataset_mode.startswith("Real BDG2") and bool(bdg2)
        active_test = bdg2["test_df"] if is_real else test_df
        buildings_list = sorted(active_test["building_id"].unique())

        st.caption(
            f"{'Real BDG2 Fox Campus' if is_real else 'Synthetic Enriched Campus'} | "
            f"{active_test['timestamp'].min():%d %b %Y} through {active_test['timestamp'].max():%d %b %Y}."
        )
        col_f1, col_f2, col_f3, col_f4 = st.columns([1.1, 1.1, 1.1, 1.2])
        with col_f1:
            b_filter = st.selectbox("Building Filter", ["All Buildings"] + buildings_list, format_func=_friendly)
        with col_f2:
            sev_filter = st.multiselect("Severity Filter", ["Critical", "High", "Medium", "Low"], default=["Critical", "High", "Medium"])
        with col_f3:
            min_d, max_d = active_test["timestamp"].min().date(), active_test["timestamp"].max().date()
            anom_rng = st.date_input("Date Window", value=(min_d, max_d), min_value=min_d, max_value=max_d, key="anom_rng")
        with col_f4:
            search_cause = st.text_input("Search Root Cause", "") if "root_cause" in active_test.columns else ""

        anom_data = active_test.copy()
        if b_filter != "All Buildings":
            anom_data = anom_data[anom_data["building_id"] == b_filter]
        if sev_filter:
            anom_data = anom_data[anom_data["detected_severity"].isin(sev_filter)]
        if isinstance(anom_rng, tuple) and len(anom_rng) == 2:
            anom_data = anom_data[(anom_data["timestamp"] >= pd.Timestamp(anom_rng[0])) & (anom_data["timestamp"] <= pd.Timestamp(anom_rng[1]) + pd.Timedelta(hours=23))]
        if search_cause and "root_cause" in anom_data.columns:
            anom_data = anom_data[anom_data["root_cause"].str.contains(search_cause, case=False, na=False, regex=False)]
        anom_data = anom_data[anom_data["detected_anomaly"] == 1]

        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
        col_m1.metric("Anomalies Matching Filter", f"{len(anom_data):,} events")
        col_m2.metric("Critical Alerts", f"{(anom_data['detected_severity']=='Critical').sum():,}", delta="High Priority", delta_color="inverse")
        if "wasted_energy_kwh" in anom_data.columns:
            col_m3.metric("Estimated Wasted Energy", f"{anom_data['wasted_energy_kwh'].sum():,.1f} kWh")
            col_m4.metric("Financial Loss (ToU INR)", f"₹ {anom_data['financial_loss_inr'].sum():,.0f}")
        else:
            excess = np.maximum(0, anom_data["residual_kwh"]).sum()
            col_m3.metric("Positive Residual Surge", f"{excess:,.1f} kWh")
            col_m4.metric("Mean |Z-Score|", f"{anom_data['residual_zscore'].abs().mean():.2f}" if len(anom_data) else "0.00")

        st.markdown("---")
        st.markdown("#### Anomaly Event Timeline")
        sample_b_name = b_filter if b_filter != "All Buildings" else st.selectbox("Timeline building", buildings_list, format_func=_friendly)
        sample_anom_view = active_test[active_test["building_id"] == sample_b_name]
        if isinstance(anom_rng, tuple) and len(anom_rng) == 2:
            sample_anom_view = sample_anom_view[(sample_anom_view["timestamp"] >= pd.Timestamp(anom_rng[0])) & (sample_anom_view["timestamp"] <= pd.Timestamp(anom_rng[1]) + pd.Timedelta(hours=23))]

        fig_anom = go.Figure()
        fig_anom.add_trace(go.Scatter(x=sample_anom_view["timestamp"], y=sample_anom_view["total_power_kwh"], mode="lines", name="Actual Power", line=dict(color="#94A3B8", width=1.4)))
        fig_anom.add_trace(go.Scatter(x=sample_anom_view["timestamp"], y=sample_anom_view["forecast_kwh"], mode="lines", name="Expected Baseline", line=dict(color="#10B981", width=1.4, dash="dot")))
        anom_points = anom_data.loc[anom_data.index.isin(sample_anom_view.index) & anom_data.building_id.eq(sample_b_name)]
        sev_color_map = {"Critical": "#DC2626", "High": "#EA580C", "Medium": "#CA8A04", "Low": "#059669"}
        for sev, group in anom_points.groupby("detected_severity"):
            fig_anom.add_trace(go.Scatter(x=group["timestamp"], y=group["total_power_kwh"], mode="markers", name=f"{sev} Anomaly", marker=dict(size=10, color=sev_color_map.get(sev, "red"), symbol="circle-open-dot", line=dict(width=2.2))))
        fig_anom.update_layout(title=f"Anomaly Events on {_friendly(sample_b_name)}", xaxis_title="Date", yaxis_title="Hourly energy (kWh)", height=390)
        st.plotly_chart(fig_anom, config={"displayModeBar": False}, width="stretch")

        st.markdown("#### Actionable Anomaly Investigation Log")
        max_rows = st.select_slider("Rows in Anomaly Log", options=[50, 150, 500, 1000], value=150)
        preferred_cols = [
            c for c in [
                "timestamp", "building_id", "detected_severity", "total_power_kwh",
                "forecast_kwh", "residual_kwh", "residual_zscore", "wasted_energy_kwh",
                "financial_loss_inr", "excess_co2_kg", "power_factor", "root_cause", "recommended_action",
            ] if c in anom_data.columns
        ]
        st.dataframe(anom_data[preferred_cols].sort_values("timestamp", ascending=False).head(max_rows), width="stretch", hide_index=True)

        render_anomaly_diagnostics(
            anom_data,
            active_test,
            pd.DataFrame() if is_real else artifacts.get("anomaly_type_df", pd.DataFrame()),
        )

    elif menu == "SHAP":
        st.subheader("SHAP (SHapley Additive exPlanations)", anchor=False)
        col_x1, col_x2 = st.columns([1, 1])
        with col_x1:
            st.markdown("#### Global Feature Importance")
            fig_shap_glob = px.bar(
                shap_importance_df.head(15),
                x="Mean_Abs_SHAP",
                y="Feature",
                orientation="h",
                color="Mean_Abs_SHAP",
                color_continuous_scale="Greens",
                title="Top 15 Influential Predictors Across Entire Campus",
            )
            fig_shap_glob.update_layout(yaxis=dict(autorange="reversed"), height=450)
            st.plotly_chart(fig_shap_glob, config={"displayModeBar": False}, width="stretch")
        with col_x2:
            st.markdown("#### Local Instance Explainer")
            b_exp = st.selectbox("Building", list(building_profiles.keys()), key="exp_b", format_func=_friendly)
            b_recs = test_df[test_df["building_id"] == b_exp].tail(100)
            selected_ts = st.selectbox("Timestamp Instance", b_recs["timestamp"].dt.strftime("%Y-%m-%d %H:%M").tolist())
            chosen_row = b_recs[b_recs["timestamp"].dt.strftime("%Y-%m-%d %H:%M") == selected_ts].iloc[0]
            tree_model_name = "XGBoost Regressor" if "XGBoost Regressor" in models else best_model_name
            explainer = EnergyExplainer(models.get(tree_model_name, models[best_model_name]), artifacts["feature_cols"])
            explanation = explainer.explain_instance(chosen_row)
            base_v = explanation["base_value_kwh"]
            pred_v = chosen_row.get("forecast_kwh", chosen_row["total_power_kwh"])
            st.info(f"**Campus Mean Baseline:** {base_v:.2f} kWh  ➡️  **Final Prediction:** {pred_v:.2f} kWh")
            top_contribs = explanation["all_contributions"].head(8)
            fig_waterfall = go.Figure(
                go.Waterfall(
                    name="SHAP Impact",
                    orientation="v",
                    measure=["relative"] * len(top_contribs),
                    x=top_contribs["Feature"],
                    y=top_contribs["SHAP_Impact_kWh"],
                    textposition="outside",
                    text=[f"{v:+.1f}" for v in top_contribs["SHAP_Impact_kWh"]],
                    connector={"line": {"color": "rgb(63, 63, 63)"}},
                )
            )
            fig_waterfall.update_layout(title=f"Feature Contributions for {selected_ts}", yaxis_title="Contribution to Load (kWh)", height=350)
            st.plotly_chart(fig_waterfall, config={"displayModeBar": False}, width="stretch")

        render_model_diagnostics(
            test_df,
            artifacts.get("per_building_metrics_df", pd.DataFrame()),
            artifacts.get("shap_dependence_df", pd.DataFrame()),
            bdg2,
        )

    elif menu == "What-If Scenario Simulator":
        st.subheader("Campus Operational What-If Scenario Simulator", anchor=False)
        c_ctrl1, c_ctrl2, c_ctrl3 = st.columns(3)
        with c_ctrl1:
            b_sim = st.selectbox("Simulation Target Building", list(building_profiles.keys()), format_func=_friendly)
            sim_horizon = st.slider("Simulation Horizon (Days)", 3, 21, 7)
        with c_ctrl2:
            temp_delta = st.slider("🌡️ Outdoor Temp Delta (°C)", -8.0, 10.0, 3.5, step=0.5)
            occupancy_multiplier = st.slider("👥 Occupancy Scaling Factor", 0.2, 2.0, 1.25, step=0.05)
        with c_ctrl3:
            hvac_efficiency_gain = st.slider("❄️ HVAC Efficiency Improvement (%)", 0, 40, 10, step=5)
            solar_scale = st.slider("☀️ Rooftop Solar Capacity Multiplier", 0.0, 2.5, 1.0, step=0.25)
            exam_mode = st.checkbox("Toggle Campus Final Exam Week Active", value=True)

        sim_df = test_df[test_df["building_id"] == b_sim].tail(sim_horizon * 24).copy()
        sim_df_modified = sim_df.copy()
        sim_df_modified["temperature_c"] = np.clip(sim_df_modified["temperature_c"] + temp_delta, 0.0, 50.0)
        sim_df_modified["cooling_degree_hours"] = np.maximum(0.0, sim_df_modified["temperature_c"] - 22.0)
        sim_df_modified["occupancy_rate"] = np.clip(sim_df_modified["occupancy_rate"] * occupancy_multiplier, 0.0, 1.0)
        sim_df_modified["is_exam_week"] = 1 if exam_mode else 0
        sim_df_modified["occ_x_temp"] = sim_df_modified["occupancy_rate"] * sim_df_modified["temperature_c"]
        sim_df_modified["occ_x_exam"] = sim_df_modified["occupancy_rate"] * sim_df_modified["is_exam_week"]

        best_m = models[best_model_name]
        sim_preds = best_m.predict(sim_df_modified[artifacts["feature_cols"]])
        sim_preds_adjusted = sim_preds * (1.0 - (hvac_efficiency_gain / 100.0 * 0.40))
        sim_df["simulated_kwh"] = np.round(sim_preds_adjusted, 2)

        solar_col = sim_df["solar_generation_kwh"] * solar_scale if "solar_generation_kwh" in sim_df else 0.0
        sim_net = np.maximum(0.0, sim_df["simulated_kwh"] - solar_col)
        base_net = sim_df["net_grid_kwh"] if "net_grid_kwh" in sim_df else sim_df["forecast_kwh"]
        rates = sim_df["tariff_rate_inr"] if "tariff_rate_inr" in sim_df else TOU_RATES_INR["Normal (06:00-17:00)"]

        baseline_total = float(sim_df["forecast_kwh"].sum())
        sim_total = float(sim_df["simulated_kwh"].sum())
        pct_change = ((sim_total - baseline_total) / max(baseline_total, 1.0)) * 100.0
        bill_delta = float((sim_net * rates).sum() - (base_net * rates).sum())

        col_s1, col_s2, col_s3, col_s4 = st.columns(4)
        col_s1.metric("Baseline Gross Energy", f"{baseline_total:,.0f} kWh")
        col_s2.metric("Simulated Gross Energy", f"{sim_total:,.0f} kWh", f"{pct_change:+.1f}%")
        col_s3.metric("Simulated Net Grid Draw", f"{sim_net.sum():,.0f} kWh", f"{sim_net.sum() - base_net.sum():+.0f} kWh")
        col_s4.metric("ToU Utility Bill Impact", f"₹ {bill_delta:+,.0f}", "Includes Solar & ToU")

        fig_sim = go.Figure()
        fig_sim.add_trace(go.Scatter(x=sim_df["timestamp"], y=sim_df["forecast_kwh"], mode="lines", name="Normal Baseline Gross", line=dict(color="#64748B", width=2)))
        fig_sim.add_trace(go.Scatter(x=sim_df["timestamp"], y=sim_df["simulated_kwh"], mode="lines", name="Simulated Gross Demand", line=dict(color="#0F766E", width=2.4)))
        fig_sim.add_trace(go.Scatter(x=sim_df["timestamp"], y=sim_net, mode="lines", name="Simulated Net Grid Import", line=dict(color="#059669", width=2, dash="dot")))
        fig_sim.update_layout(title=f"What-If Gross vs. Net Grid Projection ({_friendly(b_sim)})", xaxis_title="Time", yaxis_title="Hourly energy (kWh)", height=400)
        st.plotly_chart(fig_sim, config={"displayModeBar": False}, width="stretch")

    elif menu == "Building Benchmarks & EUI":
        _render_benchmarks(artifacts, bdg2, dataset_mode)

    elif menu == "About Us":
        st.subheader("Project Development Team & Academic Scope", anchor=False)
        st.markdown("---")
        pfp_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "amit_profile.jpg")
        if os.path.exists(pfp_file):
            try:
                with open(pfp_file, "rb") as _f:
                    amit_pfp_url = f"data:image/jpeg;base64,{base64.b64encode(_f.read()).decode('utf-8')}"
            except Exception:
                amit_pfp_url = "https://github.com/Amit0730.png"
        else:
            amit_pfp_url = "https://github.com/Amit0730.png"

        col_dev1, col_dev2 = st.columns(2)
        with col_dev1:
            st.markdown(
                f"""
            <div class="metric-card" style="border-top: 4px solid #059669; padding: 26px;">
                <div style="display: flex; align-items: center; gap: 14px; margin-bottom: 14px;">
                    <img src="{amit_pfp_url}" alt="Amit Kumar Singh" style="width: 52px; height: 52px; border-radius: 50%; object-fit: cover; box-shadow: 0 4px 12px rgba(5, 150, 105, 0.35); border: 2px solid #059669; flex-shrink: 0;">
                    <div>
                        <h3 style="color: #064E3B; margin: 0; font-size: 1.25rem; font-weight: 800;">Amit Kumar Singh</h3>
                        <div style="color: #059669; font-size: 0.82rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; margin-top: 2px;">Lead ML & Architecture Developer</div>
                    </div>
                </div>
                <p style="font-size: 0.9rem; line-height: 1.6; color: #334155; margin-bottom: 16px;">
                Architected the end-to-end Machine Learning pipeline, supervised forecasting model zoo (XGBoost, LightGBM, Random Forest, Stacking Ensemble), Isolation Forest anomaly scoring engine, SHAP explainability visualizers, BDG2 real-data validation, and interactive deployment.
                </p>
                <div>
                    <a href="https://github.com/Amit0730" target="_blank" style="display: inline-flex; align-items: center; gap: 8px; background: linear-gradient(135deg, #059669, #047857); color: white; padding: 8px 18px; border-radius: 8px; text-decoration: none; font-weight: 700; font-size: 0.85rem;">
                        <span>🐙 Amit's GitHub Profile ↗</span>
                    </a>
                </div>
            </div>
            """,
                unsafe_allow_html=True,
            )
        with col_dev2:
            st.markdown(
                """
            <div class="metric-card" style="border-top: 4px solid #10B981; padding: 26px;">
                <div style="display: flex; align-items: center; gap: 14px; margin-bottom: 14px;">
                    <div style="width: 52px; height: 52px; border-radius: 50%; background: linear-gradient(135deg, #10B981, #059669); display: flex; align-items: center; justify-content: center; font-size: 1.6rem; color: white;">
                        👨‍💻
                    </div>
                    <div>
                        <h3 style="color: #064E3B; margin: 0; font-size: 1.25rem; font-weight: 800;">Atharva Rotake</h3>
                        <div style="color: #059669; font-size: 0.82rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; margin-top: 2px;">Data Science & Energy Modeling Collaborator</div>
                    </div>
                </div>
                <p style="font-size: 0.9rem; line-height: 1.6; color: #334155; margin-bottom: 16px;">
                Collaborated on multi-facility campus domain research, building energy load profiling (EUI, PAR, and ECBC benchmarking), exploratory meteorological correlation analysis, ToU tariff analytics, and operational what-if scenario formulation.
                </p>
                <div>
                    <a href="https://github.com/atharva3456" target="_blank" style="display: inline-flex; align-items: center; gap: 8px; background: linear-gradient(135deg, #059669, #047857); color: white; padding: 8px 18px; border-radius: 8px; text-decoration: none; font-weight: 700; font-size: 0.85rem;">
                        <span>🐙 Atharva's GitHub Profile ↗</span>
                    </a>
                </div>
            </div>
            """,
                unsafe_allow_html=True,
            )


if __name__ == "__main__":
    main()
