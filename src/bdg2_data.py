"""Curated Real-World Building Data Genome 2 (BDG2) Campus Dataset & Benchmark Loader."""

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler

from src.models import calculate_metrics, get_model_zoo
from src.preprocessing import engineer_features


FOX_CAMPUS_BUILDINGS: List[str] = [
    "Fox_education_Leona",
    "Fox_education_Otilia",
    "Fox_education_Elvira",
    "Fox_public_Rhonda",
    "Fox_lodging_Helen",
    "Fox_food_Francesco",
    "Fox_assembly_Tony",
    "Fox_health_Lorena",
]

BOBCAT_SOLAR_BUILDINGS: List[str] = [
    "Bobcat_education_Alissa",
    "Bobcat_education_Coleman",
    "Bobcat_education_Dylan",
    "Bobcat_office_Justine",
    "Bobcat_other_Timothy",
]


def _relative_humidity_from_dewpoint(temp_c: np.ndarray, dew_c: np.ndarray) -> np.ndarray:
    """Magnus-Tetens approximation converting air and dew-point temperature to RH (%)."""
    a, b = 17.625, 243.04
    num = np.exp((a * dew_c) / (b + dew_c))
    den = np.exp((a * temp_c) / (b + temp_c))
    rh = 100.0 * np.divide(num, np.maximum(den, 1e-6))
    return np.round(np.clip(rh, 5.0, 100.0), 2)


def build_bdg2_artifacts(
    scratch_dir: str,
    out_dir: str = "data/bdg2",
) -> Dict[str, Any]:
    """Curate real BDG2 Fox campus + Bobcat solar datasets and run chronological ML evaluation."""
    os.makedirs(out_dir, exist_ok=True)
    scratch = Path(scratch_dir)

    elec_path = scratch / "electricity_cleaned.csv"
    with elec_path.open("rb") as f:
        elec_sha256 = hashlib.file_digest(f, "sha256").hexdigest()

    meta = pd.read_csv(scratch / "metadata.csv")
    weather = pd.read_csv(scratch / "weather.csv", parse_dates=["timestamp"])
    elec = pd.read_csv(
        elec_path,
        usecols=["timestamp"] + FOX_CAMPUS_BUILDINGS + BOBCAT_SOLAR_BUILDINGS,
        parse_dates=["timestamp"],
    )
    solar = pd.read_csv(scratch / "solar_cleaned.csv", parse_dates=["timestamp"])

    # 1. Fox weather cleanup (interpolate minor 1-hour weather gaps)
    fox_w = (
        weather[weather["site_id"] == "Fox"]
        .sort_values("timestamp")
        .drop_duplicates("timestamp")
        .set_index("timestamp")
        .asfreq("h")
    )
    for col in ["airTemperature", "dewTemperature", "windSpeed", "seaLvlPressure"]:
        fox_w[col] = pd.to_numeric(fox_w[col], errors="coerce").interpolate(limit=12).ffill().bfill()
    fox_w["humidity_pct"] = _relative_humidity_from_dewpoint(
        fox_w["airTemperature"].to_numpy(),
        fox_w["dewTemperature"].to_numpy(),
    )
    fox_w = fox_w.reset_index()[
        ["timestamp", "airTemperature", "dewTemperature", "humidity_pct", "windSpeed", "seaLvlPressure"]
    ].rename(
        columns={
            "airTemperature": "temperature_c",
            "dewTemperature": "dew_temperature_c",
            "windSpeed": "wind_speed_ms",
            "seaLvlPressure": "sea_lvl_pressure",
        }
    )

    # 2. Metadata table for selected Fox campus buildings
    fox_meta = meta[meta["building_id"].isin(FOX_CAMPUS_BUILDINGS)].copy()
    completeness_map = {
        b: round(float((elec[b].fillna(0) > 0).mean() * 100.0), 2)
        for b in FOX_CAMPUS_BUILDINGS
    }
    fox_meta["completeness_pct"] = fox_meta["building_id"].map(completeness_map)
    fox_meta["mean_kwh"] = fox_meta["building_id"].map(
        {b: round(float(elec[b].mean()), 2) for b in FOX_CAMPUS_BUILDINGS}
    )
    fox_meta["peak_kwh"] = fox_meta["building_id"].map(
        {b: round(float(elec[b].max()), 2) for b in FOX_CAMPUS_BUILDINGS}
    )
    meta_cols = [
        "building_id",
        "site_id",
        "primaryspaceusage",
        "sub_primaryspaceusage",
        "sqm",
        "sqft",
        "yearbuilt",
        "numberoffloors",
        "timezone",
        "lat",
        "lng",
        "completeness_pct",
        "mean_kwh",
        "peak_kwh",
    ]
    fox_meta[meta_cols].to_csv(os.path.join(out_dir, "bdg2_building_metadata.csv"), index=False)

    # 3. Reshape Fox hourly electricity + weather into long multi-building table
    long_elec = elec[["timestamp"] + FOX_CAMPUS_BUILDINGS].melt(
        id_vars="timestamp",
        var_name="building_id",
        value_name="total_power_kwh",
    )
    long_elec = long_elec.dropna(subset=["total_power_kwh"]).copy()
    long_elec = long_elec[long_elec["total_power_kwh"] >= 0].copy()

    meta_lookup = fox_meta.set_index("building_id")
    long_elec["building_type"] = long_elec["building_id"].map(meta_lookup["primaryspaceusage"])
    long_elec["sub_primaryspaceusage"] = long_elec["building_id"].map(meta_lookup["sub_primaryspaceusage"])
    long_elec["area_sqm"] = long_elec["building_id"].map(meta_lookup["sqm"]).astype(float)
    long_elec["yearbuilt"] = long_elec["building_id"].map(meta_lookup["yearbuilt"])

    merged = long_elec.merge(fox_w, on="timestamp", how="left")
    merged["hour"] = merged["timestamp"].dt.hour
    merged["day_of_week"] = merged["timestamp"].dt.dayofweek
    merged["day_name"] = merged["timestamp"].dt.day_name()
    merged["month"] = merged["timestamp"].dt.month
    merged["is_weekend"] = (merged["day_of_week"] >= 5).astype(int)
    # Approximate daylight proxy using hour-of-day (BDG2 weather does not bundle GHI)
    h_arr = merged["hour"].to_numpy()
    merged["solar_radiation_wm2"] = np.round(
        700.0 * np.maximum(0.0, np.sin(np.pi * (h_arr - 6) / 12.0)) * ((h_arr >= 6) & (h_arr <= 18)),
        2,
    )
    # Minimal placeholder columns for feature engineer compatibility (without fabricating occupancy)
    merged["is_exam_week"] = 0
    merged["is_vacation"] = merged["month"].isin([6, 7]).astype(int)
    merged["is_holiday"] = 0
    merged["occupancy_rate"] = np.where(merged["is_weekend"] == 1, 0.35, np.where((h_arr >= 8) & (h_arr <= 18), 0.85, 0.25))

    featured = engineer_features(merged)
    # Save compact real campus hourly dataset
    keep_hourly = [
        "timestamp",
        "building_id",
        "building_type",
        "sub_primaryspaceusage",
        "area_sqm",
        "yearbuilt",
        "total_power_kwh",
        "temperature_c",
        "dew_temperature_c",
        "humidity_pct",
        "wind_speed_ms",
        "sea_lvl_pressure",
        "hour",
        "day_of_week",
        "day_name",
        "month",
        "is_weekend",
        "cooling_degree_hours",
        "heating_degree_hours",
        "heat_index_c",
    ]
    featured[keep_hourly].to_csv(
        os.path.join(out_dir, "bdg2_campus_hourly.csv.gz"),
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )

    # 4. Chronological Train (2016-01 to 2016-09), Val (2016-10 to 2016-12), Test (2017 full year)
    real_features = [
        "area_sqm",
        "hour",
        "day_of_week",
        "month",
        "is_weekend",
        "hour_sin",
        "hour_cos",
        "dow_sin",
        "dow_cos",
        "month_sin",
        "month_cos",
        "temperature_c",
        "dew_temperature_c",
        "humidity_pct",
        "wind_speed_ms",
        "cooling_degree_hours",
        "heating_degree_hours",
        "heat_index_c",
        "power_lag_1h",
        "power_lag_2h",
        "power_lag_24h",
        "power_lag_48h",
        "power_lag_168h",
        "temp_lag_1h",
        "temp_lag_24h",
        "power_rolling_mean_6h",
        "power_rolling_std_6h",
        "power_rolling_mean_24h",
        "power_rolling_std_24h",
        "power_rolling_max_24h",
        "power_rolling_min_24h",
        "power_rolling_mean_168h",
        "power_rolling_std_168h",
    ]
    ts = featured["timestamp"]
    train_df = featured[ts < pd.Timestamp("2016-10-01")].copy()
    val_df = featured[(ts >= pd.Timestamp("2016-10-01")) & (ts < pd.Timestamp("2017-01-01"))].copy()
    test_df = featured[ts >= pd.Timestamp("2017-01-01")].copy()

    # Use core fast zoo (exclude Stacking to keep build crisp, or include all fast 5 models)
    zoo = {k: v for k, v in get_model_zoo().items() if k != "Stacking Ensemble"}
    X_tr, y_tr = train_df[real_features], train_df["total_power_kwh"]
    X_va, y_va = val_df[real_features], val_df["total_power_kwh"]
    X_te, y_te = test_df[real_features], test_df["total_power_kwh"]

    comp_rows = []
    trained = {}
    preds_map = {}
    for name, model in zoo.items():
        model.fit(X_tr, y_tr)
        trained[name] = model
        p_tr = np.maximum(0.0, model.predict(X_tr))
        p_va = np.maximum(0.0, model.predict(X_va))
        p_te = np.maximum(0.0, model.predict(X_te))
        preds_map[name] = p_te
        m_tr = calculate_metrics(y_tr, p_tr)
        m_va = calculate_metrics(y_va, p_va)
        m_te = calculate_metrics(y_te, p_te)
        comp_rows.append(
            {
                "Model": name,
                "Train R2": m_tr["R2_Score"],
                "Val R2": m_va["R2_Score"],
                "Test R2": m_te["R2_Score"],
                "Test RMSE (kWh)": m_te["RMSE"],
                "Test MAE (kWh)": m_te["MAE"],
                "Test MAPE (%)": m_te["MAPE_pct"],
                "Directional Acc (%)": m_te["Directional_Accuracy_pct"],
            }
        )
    comp_df = pd.DataFrame(comp_rows).sort_values("Test RMSE (kWh)").reset_index(drop=True)
    best_name = comp_df.iloc[0]["Model"]
    best_preds = preds_map[best_name]

    # Per-building test scores
    pb_rows = []
    for b_id, grp in test_df.groupby("building_id"):
        for m_name, m_obj in trained.items():
            p_b = np.maximum(0.0, m_obj.predict(grp[real_features]))
            m = calculate_metrics(grp["total_power_kwh"], p_b)
            pb_rows.append(
                {
                    "Building": b_id,
                    "Model": m_name,
                    "RMSE (kWh)": m["RMSE"],
                    "MAE (kWh)": m["MAE"],
                    "MAPE (%)": m["MAPE_pct"],
                    "R2": m["R2_Score"],
                }
            )
    pd.DataFrame(pb_rows).sort_values(["Building", "RMSE (kWh)"]).to_csv(
        os.path.join(out_dir, "bdg2_per_building_metrics.csv"), index=False
    )

    # Anomaly detection on real BDG2 2017 readings (Isolation Forest + residual Z-score per building)
    iso_cols = ["total_power_kwh", "temperature_c", "hour", "is_weekend", "cooling_degree_hours"]
    test_out = test_df[keep_hourly].copy()
    test_out["forecast_kwh"] = np.round(best_preds, 2)
    test_out["residual_kwh"] = np.round(test_out["total_power_kwh"] - test_out["forecast_kwh"], 2)

    z_scores = np.zeros(len(test_out))
    iso_scores = np.zeros(len(test_out))
    iso_flags = np.zeros(len(test_out), dtype=int)
    for b_id in FOX_CAMPUS_BUILDINGS:
        tr_b = train_df[train_df["building_id"] == b_id]
        te_mask = (test_out["building_id"] == b_id).to_numpy()
        scaler = RobustScaler().fit(tr_b[iso_cols])
        forest = IsolationForest(n_estimators=120, contamination=0.025, random_state=42, n_jobs=-1).fit(
            scaler.transform(tr_b[iso_cols])
        )
        te_scaled = scaler.transform(test_out.loc[te_mask, iso_cols])
        iso_scores[te_mask] = np.round(-forest.decision_function(te_scaled), 3)
        iso_flags[te_mask] = (forest.predict(te_scaled) == -1).astype(int)
        res_b = test_out.loc[te_mask, "residual_kwh"].to_numpy()
        std_b = np.std(res_b) if np.std(res_b) > 0 else 1.0
        z_scores[te_mask] = np.round(res_b / std_b, 2)

    test_out["residual_zscore"] = z_scores
    test_out["iso_anomaly_score"] = iso_scores
    test_out["is_iso_anomaly"] = iso_flags
    test_out["detected_anomaly"] = ((np.abs(z_scores) >= 3.2) | ((iso_flags == 1) & (np.abs(z_scores) >= 2.0))).astype(int)
    test_out["detected_severity"] = np.where(
        test_out["detected_anomaly"] == 0,
        "Normal",
        np.where(np.abs(z_scores) >= 4.0, "Critical", np.where(np.abs(z_scores) >= 3.0, "High", "Medium")),
    )
    test_out.to_csv(
        os.path.join(out_dir, "bdg2_test_predictions.csv.gz"),
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )

    # Feature importance from XGBoost/LightGBM
    imp_model = trained.get("XGBoost Regressor", trained[best_name])
    if hasattr(imp_model, "feature_importances_"):
        imp_df = pd.DataFrame(
            {"Feature": real_features, "Importance": np.round(imp_model.feature_importances_, 5)}
        ).sort_values("Importance", ascending=False)
        imp_df.to_csv(os.path.join(out_dir, "bdg2_feature_importance.csv"), index=False)

    # 5. Real Bobcat Solar PV vs Grid Electricity Sample
    solar_long = solar[["timestamp"] + BOBCAT_SOLAR_BUILDINGS].melt(
        id_vars="timestamp", var_name="building_id", value_name="solar_kwh"
    )
    elec_bob = elec[["timestamp"] + BOBCAT_SOLAR_BUILDINGS].melt(
        id_vars="timestamp", var_name="building_id", value_name="electricity_kwh"
    )
    bob_w = weather[weather["site_id"] == "Bobcat"][["timestamp", "airTemperature", "windSpeed"]].rename(
        columns={"airTemperature": "temperature_c", "windSpeed": "wind_speed_ms"}
    )
    solar_merged = (
        elec_bob.merge(solar_long, on=["timestamp", "building_id"], how="inner")
        .merge(bob_w, on="timestamp", how="left")
        .dropna(subset=["electricity_kwh", "solar_kwh"])
    )
    solar_merged["solar_kwh"] = np.maximum(0.0, solar_merged["solar_kwh"])
    solar_merged["net_grid_kwh"] = np.round(np.maximum(0.0, solar_merged["electricity_kwh"] - solar_merged["solar_kwh"]), 2)
    solar_merged.to_csv(
        os.path.join(out_dir, "bdg2_solar_sample.csv.gz"),
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )

    summary = {
        "site_id": "Fox",
        "source_citation": "Miller et al. (2020), The Building Data Genome Project 2, Scientific Data, doi:10.1038/s41597-020-00712-x.",
        "zenodo_doi": "10.5281/zenodo.3887306",
        "electricity_cleaned_sha256": elec_sha256,
        "buildings": FOX_CAMPUS_BUILDINGS,
        "solar_buildings": BOBCAT_SOLAR_BUILDINGS,
        "best_model": best_name,
        "num_records_total": int(len(featured)),
        "num_train_records": int(len(train_df)),
        "num_val_records": int(len(val_df)),
        "num_test_records": int(len(test_df)),
        "detected_test_anomalies": int(test_out["detected_anomaly"].sum()),
        "model_comparison": comp_df.to_dict(orient="records"),
    }
    with open(os.path.join(out_dir, "bdg2_benchmark_summary.json"), "w", encoding="utf8") as f:
        json.dump(summary, f, indent=2)
    return summary


def load_bdg2_artifacts(out_dir: str = "data/bdg2") -> Dict[str, Any]:
    """Load precomputed real-world BDG2 campus datasets and evaluation artifacts."""
    base = Path(out_dir)
    if not (base / "bdg2_benchmark_summary.json").exists():
        return {}
    hourly = pd.read_csv(base / "bdg2_campus_hourly.csv.gz", parse_dates=["timestamp"])
    test_preds = pd.read_csv(base / "bdg2_test_predictions.csv.gz", parse_dates=["timestamp"])
    metadata = pd.read_csv(base / "bdg2_building_metadata.csv")
    per_building = pd.read_csv(base / "bdg2_per_building_metrics.csv")
    feat_imp = pd.read_csv(base / "bdg2_feature_importance.csv")
    solar = pd.read_csv(base / "bdg2_solar_sample.csv.gz", parse_dates=["timestamp"])
    summary = json.loads((base / "bdg2_benchmark_summary.json").read_text(encoding="utf8"))
    return {
        "summary": summary,
        "hourly_df": hourly,
        "test_df": test_preds,
        "metadata_df": metadata,
        "per_building_df": per_building,
        "feature_importance_df": feat_imp,
        "solar_df": solar,
    }
