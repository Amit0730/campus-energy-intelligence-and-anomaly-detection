"""Modular Streamlit views for Data Explorer, Solar/Tariff Analytics, Regimes, and Diagnostics."""

from typing import Any, Dict, Optional
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.data_quality import (
    compute_dataset_quality_audit,
    compute_train_test_drift,
    get_feature_dictionary_df,
)


def _friendly(name: str) -> str:
    return str(name).replace("_", " ")


def render_data_explorer(
    artifacts: Dict[str, Any],
    bdg2: Dict[str, Any],
    dataset_mode: str,
) -> None:
    """Render Data Explorer, Quality Audit, Distribution Drift, Feature Dictionary, and CSV Export."""
    st.subheader("Data Explorer, Quality Audit & Schema Lineage", anchor=False)

    is_real = dataset_mode.startswith("Real BDG2") and bool(bdg2)
    if is_real:
        df = bdg2["hourly_df"]
        test_df = bdg2["test_df"]
        meta_df = bdg2["metadata_df"]
        summary = bdg2["summary"]
        st.info(
            f"**Active Dataset:** Real-world **Building Data Genome 2 (BDG2)** — `{summary['site_id']}` University Site "
            f"({len(summary['buildings'])} buildings, 2016–2017) + **Bobcat Solar** ({len(summary['solar_buildings'])} buildings). "
            f"Citation: {summary['source_citation']} | Zenodo DOI: `{summary['zenodo_doi']}` | "
            f"Source SHA-256: `{summary['electricity_cleaned_sha256'][:16]}...`"
        )
    else:
        df = artifacts["featured_df"]
        test_df = artifacts["test_results_df"]
        meta_df = artifacts.get("building_metadata_df", pd.DataFrame())
        summary = artifacts["metrics_summary"]
        st.info(
            f"**Active Dataset:** Enriched Synthetic Campus Telemetry — **{df['building_id'].nunique()} facilities** across "
            f"2 years (`2024-01-01` to `2025-12-31`), including HVAC/Lighting/Equipment sub-meters, rooftop solar PV, "
            f"Time-of-Use (ToU) tariffs, grid carbon intensity, power factor, and academic calendar events."
        )

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Hourly Records", f"{len(df):,}")
    c2.metric("Columns in Dataset", f"{df.shape[1]}")
    c3.metric("Monitored Facilities", f"{df['building_id'].nunique()}")
    c4.metric("Date Span", f"{df['timestamp'].min():%b %Y} – {df['timestamp'].max():%b %Y}")
    mem_mb = df.memory_usage(deep=True).sum() / (1024 * 1024)
    c5.metric("In-Memory Footprint", f"{mem_mb:.1f} MB")

    tab_inv, tab_qual, tab_dict, tab_browse = st.tabs([
        "📋 Split Lineage & Asset Registry",
        "🔍 Quality & Drift Audit",
        "📖 Feature Dictionary",
        "🗂️ Interactive Browser & Export",
    ])

    with tab_inv:
        st.markdown("#### Chronological Train / Validation / Test Split Lineage")
        if is_real:
            split_rows = [
                {"Split": "Train", "Start": "2016-01-01", "End": "2016-09-30", "Records": summary["num_train_records"]},
                {"Split": "Validation", "Start": "2016-10-01", "End": "2016-12-31", "Records": summary["num_val_records"]},
                {"Split": "Test (Holdout)", "Start": "2017-01-01", "End": "2017-12-31", "Records": summary["num_test_records"]},
            ]
        else:
            sd = summary.get("split_dates", {})
            n_tot = len(df)
            split_rows = [
                {
                    "Split": "Train (70%)",
                    "Start": sd.get("train", ["2024-01-01", "2025-05-26"])[0][:10],
                    "End": sd.get("train", ["2024-01-01", "2025-05-26"])[1][:10],
                    "Records": int(n_tot * 0.70),
                },
                {
                    "Split": "Validation (15%)",
                    "Start": sd.get("val", ["2025-05-26", "2025-09-13"])[0][:10],
                    "End": sd.get("val", ["2025-05-26", "2025-09-13"])[1][:10],
                    "Records": int(n_tot * 0.15),
                },
                {
                    "Split": "Test (15%)",
                    "Start": sd.get("test", ["2025-09-13", "2025-12-31"])[0][:10],
                    "End": sd.get("test", ["2025-09-13", "2025-12-31"])[1][:10],
                    "Records": len(test_df),
                },
            ]
        split_df = pd.DataFrame(split_rows)
        st.dataframe(split_df, width="stretch", hide_index=True)

        fig_split = px.bar(
            split_df,
            x="Records",
            y="Split",
            orientation="h",
            color="Split",
            text="Records",
            title="Chronological Split Sample Counts (Zero Lookahead Leakage)",
            color_discrete_sequence=["#047857", "#10B981", "#334155"],
        )
        fig_split.update_layout(showlegend=False, height=240, margin=dict(t=35, b=15))
        st.plotly_chart(fig_split, config={"displayModeBar": False}, width="stretch")

        st.markdown("#### Campus Facility Asset Registry & Metadata")
        if not meta_df.empty:
            st.dataframe(meta_df, width="stretch", hide_index=True)

        if not is_real and not artifacts.get("campus_events_df", pd.DataFrame()).empty:
            st.markdown("#### Academic Calendar & Operational Events Log")
            st.dataframe(artifacts["campus_events_df"], width="stretch", hide_index=True)

    with tab_qual:
        st.markdown("#### Per-Building Telemetry Health & Completeness Audit")
        if not is_real and not artifacts.get("data_quality_df", pd.DataFrame()).empty:
            q_df = artifacts["data_quality_df"]
        else:
            q_df = compute_dataset_quality_audit(df)
        st.dataframe(q_df, width="stretch", hide_index=True)

        st.markdown("---")
        st.markdown("#### Train vs. Test Feature Distribution Drift (PSI & Kolmogorov-Smirnov)")
        if not is_real and not artifacts.get("train_test_drift_df", pd.DataFrame()).empty:
            drift_df = artifacts["train_test_drift_df"]
            train_part = df[df["timestamp"] < test_df["timestamp"].min()]
        else:
            train_part = df[df["timestamp"] < test_df["timestamp"].min()]
            drift_cols = [c for c in ["total_power_kwh", "temperature_c", "humidity_pct", "wind_speed_ms", "cooling_degree_hours"] if c in df.columns]
            drift_df = compute_train_test_drift(train_part, test_df, drift_cols)

        st.dataframe(drift_df, width="stretch", hide_index=True)

        if not drift_df.empty:
            drift_feat = st.selectbox("Inspect Distribution Shift for Feature", drift_df["Feature"].tolist())
            s_tr = train_part[drift_feat].dropna()
            s_te = test_df[drift_feat].dropna()
            if len(s_tr) > 8000:
                s_tr = s_tr.sample(8000, random_state=42)
            if len(s_te) > 8000:
                s_te = s_te.sample(8000, random_state=42)
            dist_df = pd.concat(
                [
                    pd.DataFrame({drift_feat: s_tr.to_numpy(), "Split": "Train"}),
                    pd.DataFrame({drift_feat: s_te.to_numpy(), "Split": "Test"}),
                ],
                ignore_index=True,
            )
            fig_drift = px.histogram(
                dist_df,
                x=drift_feat,
                color="Split",
                barmode="overlay",
                histnorm="probability density",
                nbins=45,
                title=f"Train vs. Test Density Overlay: {drift_feat}",
                color_discrete_map={"Train": "#059669", "Test": "#0F172A"},
            )
            fig_drift.update_traces(opacity=0.6)
            fig_drift.update_layout(height=340)
            st.plotly_chart(fig_drift, config={"displayModeBar": False}, width="stretch")

    with tab_dict:
        st.markdown("#### Dataset Schema & Engineered Feature Dictionary")
        dict_df = get_feature_dictionary_df()
        cat_filter = st.multiselect(
            "Filter by Category",
            sorted(dict_df["Category"].unique()),
            default=sorted(dict_df["Category"].unique()),
        )
        search_txt = st.text_input("Search feature name or description", "")
        filtered_dict = dict_df[dict_df["Category"].isin(cat_filter)]
        if search_txt.strip():
            mask = (
                filtered_dict["Feature"].str.contains(search_txt, case=False, na=False, regex=False)
                | filtered_dict["Description"].str.contains(search_txt, case=False, na=False, regex=False)
            )
            filtered_dict = filtered_dict[mask]
        st.dataframe(filtered_dict, width="stretch", hide_index=True)

    with tab_browse:
        st.markdown("#### Filterable Hourly Telemetry Table & CSV Export")
        col_b1, col_b2, col_b3 = st.columns([1.2, 1.3, 1])
        with col_b1:
            b_sel = st.multiselect(
                "Facilities",
                sorted(df["building_id"].unique()),
                default=sorted(df["building_id"].unique())[:3],
                format_func=_friendly,
            )
        min_d, max_d = df["timestamp"].min().date(), df["timestamp"].max().date()
        with col_b2:
            date_rng = st.date_input("Date Range", value=(max(min_d, max_d - pd.Timedelta(days=14)), max_d), min_value=min_d, max_value=max_d)
        with col_b3:
            row_limit = st.select_slider("Preview Rows", options=[100, 250, 500, 1000, 2500], value=250)

        view_df = df.copy()
        if b_sel:
            view_df = view_df[view_df["building_id"].isin(b_sel)]
        if isinstance(date_rng, tuple) and len(date_rng) == 2:
            d0, d1 = pd.Timestamp(date_rng[0]), pd.Timestamp(date_rng[1]) + pd.Timedelta(hours=23)
            view_df = view_df[(view_df["timestamp"] >= d0) & (view_df["timestamp"] <= d1)]

        if "is_anomaly" in view_df.columns and st.checkbox("Show only labeled anomaly rows", value=False):
            view_df = view_df[view_df["is_anomaly"] == 1]

        default_cols = [
            c
            for c in [
                "timestamp", "building_id", "building_type", "total_power_kwh",
                "solar_generation_kwh", "net_grid_kwh", "tariff_tier", "net_energy_cost_inr",
                "power_factor", "apparent_power_kva", "temperature_c", "humidity_pct",
                "occupancy_rate", "sensor_status", "is_anomaly", "anomaly_type",
            ]
            if c in view_df.columns
        ]
        chosen_cols = st.multiselect("Columns to Display & Export", list(view_df.columns), default=default_cols)
        if not chosen_cols:
            chosen_cols = default_cols

        st.caption(f"Matching records: {len(view_df):,} (showing latest {min(row_limit, len(view_df)):,}).")
        display_slice = view_df[chosen_cols].sort_values("timestamp", ascending=False).head(row_limit)
        st.dataframe(display_slice, width="stretch", hide_index=True)

        csv_bytes = view_df[chosen_cols].head(50000).to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Filtered Data (CSV, up to 50k rows)",
            data=csv_bytes,
            file_name=f"campus_energy_{'bdg2' if is_real else 'synthetic'}_export.csv",
            mime="text/csv",
        )


def render_solar_tariff_carbon(
    df: pd.DataFrame,
    billing_df: pd.DataFrame,
    bdg2_solar_df: Optional[pd.DataFrame] = None,
) -> None:
    """Render Rooftop Solar PV, Net Grid Import, ToU Billing, and Power Quality analytics."""
    st.markdown("#### Rooftop Solar PV, Time-of-Use Billing & Electrical Power Quality")

    b_opts = ["All Buildings"] + sorted(df["building_id"].unique())
    c1, c2 = st.columns([1.2, 1])
    with c1:
        b_pick = st.selectbox("Facility Scope", b_opts, key="solar_b_pick", format_func=_friendly)
    with c2:
        agg_freq = st.radio("Aggregation", ["Daily", "Monthly", "Hourly (Latest 14d)"], horizontal=True, key="solar_agg")

    sub = df if b_pick == "All Buildings" else df[df["building_id"] == b_pick]
    if "solar_generation_kwh" in sub.columns:
        if agg_freq == "Hourly (Latest 14d)":
            ts_cut = sub["timestamp"].max() - pd.Timedelta(days=14)
            plot_df = (
                sub[sub["timestamp"] >= ts_cut]
                .groupby("timestamp", as_index=False)[["total_power_kwh", "solar_generation_kwh", "net_grid_kwh"]]
                .sum()
            )
        else:
            rule = "D" if agg_freq == "Daily" else "ME"
            plot_df = (
                sub.set_index("timestamp")[["total_power_kwh", "solar_generation_kwh", "net_grid_kwh"]]
                .resample(rule)
                .sum()
                .reset_index()
            )

        fig_sol = go.Figure()
        fig_sol.add_trace(go.Scatter(x=plot_df["timestamp"], y=plot_df["total_power_kwh"], name="Gross Load (kWh)", line=dict(color="#1E293B", width=2)))
        fig_sol.add_trace(go.Scatter(x=plot_df["timestamp"], y=plot_df["solar_generation_kwh"], name="Rooftop Solar PV (kWh)", line=dict(color="#F59E0B", width=2), fill="tozeroy", fillcolor="rgba(245, 158, 11, 0.14)"))
        fig_sol.add_trace(go.Scatter(x=plot_df["timestamp"], y=plot_df["net_grid_kwh"], name="Net Grid Import (kWh)", line=dict(color="#059669", width=2, dash="dot")))
        fig_sol.update_layout(title="Gross Demand vs. Solar PV Offset vs. Net Utility Import", hovermode="x unified", height=340)
        st.plotly_chart(fig_sol, config={"displayModeBar": False}, width="stretch")

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        if not billing_df.empty:
            bill_sub = billing_df if b_pick == "All Buildings" else billing_df[billing_df["building_id"] == b_pick]
            monthly = bill_sub.groupby("year_month", as_index=False)[["net_cost_inr", "demand_penalty_inr", "solar_savings_inr"]].sum()
            fig_bill = go.Figure()
            fig_bill.add_trace(go.Bar(x=monthly["year_month"], y=monthly["net_cost_inr"], name="Net Energy Charge (INR)", marker_color="#059669"))
            fig_bill.add_trace(go.Bar(x=monthly["year_month"], y=monthly["demand_penalty_inr"], name="CMD Penalty (INR)", marker_color="#DC2626"))
            fig_bill.add_trace(go.Bar(x=monthly["year_month"], y=monthly["solar_savings_inr"], name="Solar Savings (INR)", marker_color="#F59E0B"))
            fig_bill.update_layout(barmode="group", title="Monthly ToU Energy Bill, Demand Penalties & Solar Savings", height=320)
            st.plotly_chart(fig_bill, config={"displayModeBar": False}, width="stretch")

    with col_p2:
        if "power_factor" in sub.columns and "apparent_power_kva" in sub.columns:
            sample_pq = sub.sample(min(2500, len(sub)), random_state=42)
            fig_pq = px.scatter(
                sample_pq,
                x="apparent_power_kva",
                y="power_factor",
                color="sensor_status",
                title="Power Quality: Power Factor vs. Apparent Demand (kVA)",
                labels={"apparent_power_kva": "Apparent Power (kVA)", "power_factor": "Power Factor"},
                color_discrete_map={
                    "OK": "#059669",
                    "Low PF Warning": "#D97706",
                    "Overload Alert": "#DC2626",
                    "Phase Sag": "#7C3AED",
                },
            )
            fig_pq.add_hline(y=0.85, line_dash="dash", line_color="#DC2626", annotation_text="PF Penalty Threshold (0.85)")
            fig_pq.update_layout(height=320)
            st.plotly_chart(fig_pq, config={"displayModeBar": False}, width="stretch")

    if bdg2_solar_df is not None and not bdg2_solar_df.empty:
        st.markdown("---")
        st.markdown("##### Real-World Measured Solar PV Benchmark (BDG2 Bobcat Campus)")
        bob_b = st.selectbox("Select Real BDG2 Solar Building", sorted(bdg2_solar_df["building_id"].unique()), key="bob_sol")
        bob_sub = bdg2_solar_df[bdg2_solar_df["building_id"] == bob_b].set_index("timestamp")[["electricity_kwh", "solar_kwh", "net_grid_kwh"]].resample("D").sum().reset_index()
        fig_bob = px.line(
            bob_sub,
            x="timestamp",
            y=["electricity_kwh", "solar_kwh", "net_grid_kwh"],
            title=f"Actual Measured Daily Electricity vs. Solar PV ({bob_b})",
            labels={"value": "Daily Energy (kWh)", "variable": "Meter Stream"},
        )
        fig_bob.update_layout(height=300)
        st.plotly_chart(fig_bob, config={"displayModeBar": False}, width="stretch")


def render_academic_regimes_and_yoy(df: pd.DataFrame, events_df: pd.DataFrame) -> None:
    """Render Academic Regime comparison (Normal vs Exam vs Vacation vs Holiday) and YoY Monthly chart."""
    st.markdown("#### Academic Calendar Regimes & Year-over-Year Comparison")
    work = df.copy()
    if {"is_exam_week", "is_vacation", "is_holiday"}.issubset(work.columns):
        work["Regime"] = np.select(
            [work["is_holiday"] == 1, work["is_exam_week"] == 1, work["is_vacation"] == 1],
            ["Holiday", "Exam Week", "Vacation"],
            default="Regular Semester",
        )
        regime_hourly = work.groupby(["Regime", "hour"], as_index=False)["total_power_kwh"].mean()
        c_reg1, c_reg2 = st.columns(2)
        with c_reg1:
            fig_reg = px.line(
                regime_hourly,
                x="hour",
                y="total_power_kwh",
                color="Regime",
                title="Average Diurnal Load by Academic Regime",
                labels={"hour": "Hour of Day", "total_power_kwh": "Mean Electricity (kWh)"},
                color_discrete_map={
                    "Regular Semester": "#059669",
                    "Exam Week": "#DC2626",
                    "Vacation": "#64748B",
                    "Holiday": "#D97706",
                },
            )
            fig_reg.update_layout(height=320)
            st.plotly_chart(fig_reg, config={"displayModeBar": False}, width="stretch")
        with c_reg2:
            work["Year"] = pd.to_datetime(work["timestamp"]).dt.year.astype(str)
            work["Month"] = pd.to_datetime(work["timestamp"]).dt.month
            yoy = work.groupby(["Year", "Month"], as_index=False)["total_power_kwh"].sum()
            fig_yoy = px.bar(
                yoy,
                x="Month",
                y="total_power_kwh",
                color="Year",
                barmode="group",
                title="Year-over-Year Monthly Total Consumption",
                labels={"total_power_kwh": "Monthly Energy (kWh)"},
                color_discrete_sequence=["#64748B", "#059669"],
            )
            fig_yoy.update_layout(height=320)
            st.plotly_chart(fig_yoy, config={"displayModeBar": False}, width="stretch")

    if not events_df.empty:
        st.markdown("##### Named Operational & Academic Calendar Events")
        st.dataframe(events_df, width="stretch", hide_index=True)


def render_model_diagnostics(
    test_df: pd.DataFrame,
    per_building_df: pd.DataFrame,
    shap_dep_df: pd.DataFrame,
    bdg2: Dict[str, Any],
) -> None:
    """Render per-building error matrix, hourly/thermal error diagnostics, and real BDG2 benchmark."""
    st.markdown("---")
    st.markdown("#### Granular Error Diagnostics & Cross-Building Generalization")

    tab_pb, tab_hr, tab_real = st.tabs([
        "🏢 Per-Building Model Matrix",
        "⏱️ Error by Hour & Temperature",
        "🌐 Real BDG2 Multi-Building Benchmark",
    ])

    with tab_pb:
        if not per_building_df.empty:
            metric_pick = st.selectbox("Heatmap Metric", ["RMSE (kWh)", "MAE (kWh)", "MAPE (%)", "R2"], key="pb_metric")
            piv = per_building_df.pivot(index="Building", columns="Model", values=metric_pick)
            fig_hm = px.imshow(
                piv,
                text_auto=".2f" if metric_pick != "R2" else ".3f",
                aspect="auto",
                color_continuous_scale="Greens" if metric_pick == "R2" else "Greens_r",
                title=f"Per-Building {metric_pick} Across Model Zoo",
            )
            fig_hm.update_layout(height=360)
            st.plotly_chart(fig_hm, config={"displayModeBar": False}, width="stretch")
            st.dataframe(per_building_df, width="stretch", hide_index=True)

    with tab_hr:
        if {"forecast_kwh", "total_power_kwh", "hour", "temperature_c"}.issubset(test_df.columns):
            err_df = test_df.copy()
            err_df["abs_err"] = (err_df["total_power_kwh"] - err_df["forecast_kwh"]).abs()
            err_df["temp_bin"] = pd.cut(err_df["temperature_c"], bins=8).astype(str)
            c_e1, c_e2 = st.columns(2)
            with c_e1:
                hr_err = err_df.groupby("hour", as_index=False)["abs_err"].mean()
                fig_hr = px.bar(hr_err, x="hour", y="abs_err", title="Mean Absolute Error by Hour of Day", labels={"hour": "Hour", "abs_err": "MAE (kWh)"}, color_discrete_sequence=["#059669"])
                fig_hr.update_layout(height=300)
                st.plotly_chart(fig_hr, config={"displayModeBar": False}, width="stretch")
            with c_e2:
                t_err = err_df.groupby("temp_bin", as_index=False)["abs_err"].mean()
                fig_tb = px.bar(t_err, x="temp_bin", y="abs_err", title="Mean Absolute Error by Outdoor Temperature Bin", labels={"temp_bin": "Temperature Range (C)", "abs_err": "MAE (kWh)"}, color_discrete_sequence=["#0F766E"])
                fig_tb.update_layout(height=300)
                st.plotly_chart(fig_tb, config={"displayModeBar": False}, width="stretch")

    with tab_real:
        if bdg2:
            s = bdg2["summary"]
            st.caption(
                f"Real measured meters from **{s['site_id']} Campus (BDG2, 2016–2017)** | "
                f"Train/Val: 2016 (`{s['num_train_records'] + s['num_val_records']:,}` rows) | "
                f"Test: 2017 (`{s['num_test_records']:,}` rows) | Best: **{s['best_model']}**"
            )
            st.dataframe(pd.DataFrame(s["model_comparison"]), width="stretch", hide_index=True)
            st.markdown("##### Per-Building Real-Meter Test Accuracy (8 Fox University Buildings)")
            st.dataframe(bdg2["per_building_df"], width="stretch", hide_index=True)

    if not shap_dep_df.empty:
        st.markdown("---")
        st.markdown("#### SHAP Feature Dependence Explorer")
        dep_feats = [c[4:] for c in shap_dep_df.columns if c.startswith("val_")]
        if dep_feats:
            chosen_f = st.selectbox("Select Feature for SHAP Dependence Scatter", dep_feats, key="shap_dep_sel")
            fig_dep = px.scatter(
                shap_dep_df,
                x=f"val_{chosen_f}",
                y=f"shap_{chosen_f}",
                color="building_id",
                title=f"SHAP Dependence: {chosen_f} vs. Impact on Predicted Load (kWh)",
                labels={f"val_{chosen_f}": chosen_f, f"shap_{chosen_f}": "SHAP Impact (kWh)", "building_id": "Facility"},
            )
            fig_dep.add_hline(y=0, line_dash="dash", line_color="#64748B")
            fig_dep.update_layout(height=360)
            st.plotly_chart(fig_dep, config={"displayModeBar": False}, width="stretch")


def render_anomaly_diagnostics(
    anom_filtered: pd.DataFrame,
    test_df: pd.DataFrame,
    anomaly_type_df: pd.DataFrame,
) -> None:
    """Render Isolation Forest vs Residual Z-score quadrant and fault-category recall breakdown."""
    st.markdown("---")
    st.markdown("#### Hybrid Anomaly Decision Space & Fault Category Breakdown")
    c_a1, c_a2 = st.columns(2)
    with c_a1:
        if {"iso_anomaly_score", "residual_zscore", "detected_severity"}.issubset(test_df.columns):
            sample_a = test_df.sample(min(3000, len(test_df)), random_state=42)
            fig_quad = px.scatter(
                sample_a,
                x="residual_zscore",
                y="iso_anomaly_score",
                color="detected_severity",
                hover_data=["building_id", "total_power_kwh", "forecast_kwh"],
                title="Detector Decision Space: Residual Z-Score vs. Isolation Forest Score",
                color_discrete_map={
                    "Normal": "#CBD5E1",
                    "Low": "#059669",
                    "Medium": "#CA8A04",
                    "High": "#EA580C",
                    "Critical": "#DC2626",
                },
            )
            fig_quad.add_vline(x=3.5, line_dash="dot", line_color="#DC2626")
            fig_quad.add_vline(x=-3.5, line_dash="dot", line_color="#DC2626")
            fig_quad.update_layout(height=340)
            st.plotly_chart(fig_quad, config={"displayModeBar": False}, width="stretch")
    with c_a2:
        if not anomaly_type_df.empty:
            st.markdown("##### Detection Recall & Cost Impact by Ground-Truth Fault Class")
            st.dataframe(anomaly_type_df, width="stretch", hide_index=True)
            fig_fault = px.bar(
                anomaly_type_df,
                x="Fault Category",
                y="Recall (%)",
                color="Financial Loss (INR)",
                text="Recall (%)",
                title="Fault Detection Recall (%) & Financial Exposure",
                color_continuous_scale="Greens",
            )
            fig_fault.update_layout(height=270)
            st.plotly_chart(fig_fault, config={"displayModeBar": False}, width="stretch")

    if not anom_filtered.empty:
        csv_anom = anom_filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            f"Download All {len(anom_filtered):,} Matching Anomalies (CSV)",
            data=csv_anom,
            file_name="campus_energy_anomalies_filtered.csv",
            mime="text/csv",
        )
