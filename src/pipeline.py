"""
End-to-End Campus Energy Intelligence Pipeline
Orchestrates data acquisition, feature engineering, model training,
comparative evaluation, anomaly detection, explainability, data audits,
and artifact persistence.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any

from src.data_generator import (
    generate_campus_dataset,
    generate_building_metadata_df,
    generate_campus_events_df,
    BUILDING_PROFILES,
)
from src.data_quality import (
    compute_dataset_quality_audit,
    compute_train_test_drift,
)
from src.tariff_engine import summarize_monthly_billing
from src.preprocessing import (
    engineer_features,
    get_available_feature_columns,
    train_val_test_split,
)
from src.models import train_and_evaluate_all, calculate_metrics
from src.anomaly_detector import EnergyAnomalyDetector, evaluate_anomaly_detection
from src.explainability import EnergyExplainer


def _compute_per_building_metrics(
    test_df: pd.DataFrame,
    models: Dict[str, Any],
    feature_cols: list,
    target_col: str,
) -> pd.DataFrame:
    """Compute regression metrics for every model and every building on test set."""
    rows = []
    for b_id, group in test_df.groupby("building_id"):
        X_b = group[feature_cols]
        y_b = group[target_col]
        for model_name, model in models.items():
            preds = model.predict(X_b)
            m = calculate_metrics(y_b, preds)
            rows.append(
                {
                    "Building": b_id.replace("_", " "),
                    "building_id": b_id,
                    "Model": model_name,
                    "RMSE (kWh)": m["RMSE"],
                    "MAE (kWh)": m["MAE"],
                    "MAPE (%)": m["MAPE_pct"],
                    "R2": m["R2_Score"],
                    "Directional Acc (%)": m["Directional_Accuracy_pct"],
                }
            )
    return pd.DataFrame(rows).sort_values(["Building", "RMSE (kWh)"]).reset_index(drop=True)


def _compute_anomaly_type_breakdown(test_with_anomalies: pd.DataFrame) -> pd.DataFrame:
    """Evaluate detector recall, wasted energy, and financial loss per ground-truth fault type."""
    anoms = test_with_anomalies[test_with_anomalies["is_anomaly"] == 1]
    if anoms.empty:
        return pd.DataFrame()
    rows = []
    for atype, grp in anoms.groupby("anomaly_type"):
        tp = int((grp["detected_anomaly"] == 1).sum())
        total = int(len(grp))
        rows.append(
            {
                "Fault Category": atype,
                "Injected Events": total,
                "Detected Events": tp,
                "Recall (%)": round(100.0 * tp / max(total, 1), 1),
                "Wasted Energy (kWh)": round(float(grp["wasted_energy_kwh"].sum()), 1),
                "Financial Loss (INR)": round(float(grp["financial_loss_inr"].sum()), 0),
                "Excess CO2 (kg)": round(float(grp["excess_co2_kg"].sum()), 1),
            }
        )
    return pd.DataFrame(rows).sort_values("Injected Events", ascending=False).reset_index(drop=True)


class CampusEnergyPipeline:
    """Complete end-to-end training and inference manager."""

    def __init__(self, data_dir: str = "data", model_dir: str = "saved_models"):
        self.data_dir = data_dir
        self.model_dir = model_dir
        os.makedirs(data_dir, exist_ok=True)
        os.makedirs(model_dir, exist_ok=True)

        self.raw_data: pd.DataFrame = None
        self.featured_data: pd.DataFrame = None
        self.train_df: pd.DataFrame = None
        self.val_df: pd.DataFrame = None
        self.test_df: pd.DataFrame = None
        self.feature_cols: list = []
        self.target_col: str = "total_power_kwh"

        self.models: Dict[str, Any] = {}
        self.comparison_df: pd.DataFrame = None
        self.best_model_name: str = ""
        self.best_model: Any = None

        self.anomaly_detector: EnergyAnomalyDetector = None
        self.anomaly_metrics: Dict[str, float] = {}
        self.explainer: EnergyExplainer = None

    def run_full_pipeline(self, num_days: int = 730, seed: int = 42) -> Dict[str, Any]:
        """Executes the entire ML pipeline from data generation to artifact saving."""
        print("\n=======================================================")
        print("  STEP 1: GENERATING CAMPUS ENERGY & SENSOR DATASET   ")
        print("=======================================================")
        self.raw_data = generate_campus_dataset(
            start_date="2024-01-01 00:00:00",
            end_date="2025-12-31 23:00:00",
            seed=seed,
            anomaly_rate=0.03,
        )
        raw_path = os.path.join(self.data_dir, "raw_campus_energy_data.csv")
        self.raw_data.to_csv(raw_path, index=False)

        metadata_df = generate_building_metadata_df()
        metadata_df.to_csv(os.path.join(self.data_dir, "building_metadata.csv"), index=False)

        events_df = generate_campus_events_df()
        events_df.to_csv(os.path.join(self.data_dir, "campus_events.csv"), index=False)

        billing_df = summarize_monthly_billing(self.raw_data)
        billing_df.to_csv(os.path.join(self.data_dir, "monthly_billing_summary.csv"), index=False)

        print(f"[OK] Generated {len(self.raw_data):,} records across {self.raw_data['building_id'].nunique()} buildings.")
        print(f"[OK] Saved raw data, building metadata, campus events, and monthly billing to {self.data_dir}")

        print("\n=======================================================")
        print("  STEP 2: FEATURE ENGINEERING & PREPROCESSING        ")
        print("=======================================================")
        self.featured_data = engineer_features(self.raw_data)
        self.feature_cols, self.target_col = get_available_feature_columns(self.featured_data)
        processed_path = os.path.join(self.data_dir, "featured_campus_energy_data.csv")
        self.featured_data.to_csv(processed_path, index=False)
        print(f"[OK] Engineered {len(self.feature_cols)} predictive features (lags, rolling stats, cyclic, thermal, solar/ToU).")

        print("\n=======================================================")
        print("  STEP 3: CHRONOLOGICAL TRAIN / VAL / TEST SPLIT      ")
        print("=======================================================")
        self.train_df, self.val_df, self.test_df = train_val_test_split(self.featured_data)
        print(f"[OK] Train set: {len(self.train_df):,} samples ({len(self.train_df)/len(self.featured_data)*100:.1f}%)")
        print(f"[OK] Validation set: {len(self.val_df):,} samples ({len(self.val_df)/len(self.featured_data)*100:.1f}%)")
        print(f"[OK] Test set: {len(self.test_df):,} samples ({len(self.test_df)/len(self.featured_data)*100:.1f}%)")

        # Data quality & train-vs-test drift audit
        quality_df = compute_dataset_quality_audit(self.raw_data)
        quality_df.to_csv(os.path.join(self.data_dir, "data_quality_audit.csv"), index=False)

        drift_cols = [
            "total_power_kwh",
            "net_grid_kwh",
            "solar_generation_kwh",
            "temperature_c",
            "humidity_pct",
            "occupancy_rate",
            "cooling_degree_hours",
            "power_factor",
            "apparent_power_kva",
        ]
        drift_df = compute_train_test_drift(self.train_df, self.test_df, drift_cols)
        drift_df.to_csv(os.path.join(self.data_dir, "train_test_drift.csv"), index=False)

        X_train = self.train_df[self.feature_cols]
        y_train = self.train_df[self.target_col]
        X_val = self.val_df[self.feature_cols]
        y_val = self.val_df[self.target_col]
        X_test = self.test_df[self.feature_cols]
        y_test = self.test_df[self.target_col]

        print("\n=======================================================")
        print("  STEP 4: MODEL DEVELOPMENT & COMPARATIVE BENCHMARK   ")
        print("=======================================================")
        self.models, self.comparison_df, test_preds = train_and_evaluate_all(
            X_train, y_train, X_val, y_val, X_test, y_test
        )
        print("\nModel Benchmark Leaderboard:")
        print(self.comparison_df.to_string(index=False))

        self.best_model_name = self.comparison_df.iloc[0]["Model"]
        self.best_model = self.models[self.best_model_name]
        best_preds = test_preds[self.best_model_name]
        print(f"\n[BEST MODEL] -> {self.best_model_name} (Test RMSE: {self.comparison_df.iloc[0]['Test RMSE (kWh)']} kWh, R2: {self.comparison_df.iloc[0]['Test R2']:.4f})")

        per_building_df = _compute_per_building_metrics(
            self.test_df, self.models, self.feature_cols, self.target_col
        )
        per_building_df.to_csv(os.path.join(self.data_dir, "per_building_metrics.csv"), index=False)

        print("\n=======================================================")
        print("  STEP 5: ANOMALY DETECTION & RISK SCORING ENGINE     ")
        print("=======================================================")
        self.anomaly_detector = EnergyAnomalyDetector(contamination=0.03)
        self.anomaly_detector.fit(self.train_df)

        test_with_anomalies = self.anomaly_detector.detect_anomalies(self.test_df, best_preds)
        self.anomaly_metrics = evaluate_anomaly_detection(test_with_anomalies)
        print(f"[OK] Anomaly Detection Precision: {self.anomaly_metrics['Precision']:.4f}, Recall: {self.anomaly_metrics['Recall']:.4f}, F1: {self.anomaly_metrics['F1_Score']:.4f}")

        test_res_path = os.path.join(self.data_dir, "test_predictions_with_anomalies.csv")
        test_with_anomalies.to_csv(test_res_path, index=False)

        fault_breakdown_df = _compute_anomaly_type_breakdown(test_with_anomalies)
        fault_breakdown_df.to_csv(os.path.join(self.data_dir, "anomaly_type_breakdown.csv"), index=False)

        print("\n=======================================================")
        print("  STEP 6: EXPLAINABLE AI & SHAP VALUES COMPUTATION    ")
        print("=======================================================")
        tree_model_name = "XGBoost Regressor" if "XGBoost Regressor" in self.models else self.best_model_name
        tree_model = self.models.get(tree_model_name, self.best_model)
        self.explainer = EnergyExplainer(tree_model, self.feature_cols)
        shap_vals, shap_importance = self.explainer.explain_global(X_test, max_samples=500)
        shap_imp_path = os.path.join(self.data_dir, "shap_feature_importance.csv")
        shap_importance.to_csv(shap_imp_path, index=False)

        # Save SHAP sample dependence values for fast interactive dependence plots in the UI
        sample_idx = X_test.sample(min(500, len(X_test)), random_state=42).index
        top_feats = shap_importance["Feature"].head(10).tolist()
        dep_rows = {}
        for feat in top_feats:
            f_idx = self.feature_cols.index(feat)
            dep_rows[f"val_{feat}"] = self.test_df.loc[sample_idx, feat].to_numpy()
            dep_rows[f"shap_{feat}"] = np.round(shap_vals[:, f_idx], 3)
        dep_rows["building_id"] = self.test_df.loc[sample_idx, "building_id"].to_numpy()
        pd.DataFrame(dep_rows).to_csv(os.path.join(self.data_dir, "shap_dependence_sample.csv"), index=False)
        print(f"[OK] Top 5 global energy drivers according to SHAP:\n{shap_importance.head(5).to_string(index=False)}")

        print("\n=======================================================")
        print("  STEP 7: SERIALIZING ALL ARTIFACTS & METADATA        ")
        print("=======================================================")
        models_path = os.path.join(self.model_dir, "campus_energy_models.joblib")
        joblib.dump(
            {
                "models": self.models,
                "best_model_name": self.best_model_name,
                "feature_cols": self.feature_cols,
                "target_col": self.target_col,
                "building_profiles": BUILDING_PROFILES,
            },
            models_path,
            compress=3,
        )

        anom_path = os.path.join(self.model_dir, "energy_anomaly_detector.joblib")
        joblib.dump(self.anomaly_detector, anom_path, compress=3)

        metrics_summary = {
            "best_model": self.best_model_name,
            "model_comparison": self.comparison_df.to_dict(orient="records"),
            "anomaly_metrics": self.anomaly_metrics,
            "num_records_total": len(self.featured_data),
            "num_test_records": len(self.test_df),
            "num_buildings": int(self.featured_data["building_id"].nunique()),
            "feature_count": len(self.feature_cols),
            "split_dates": {
                "train": [str(self.train_df["timestamp"].min()), str(self.train_df["timestamp"].max())],
                "val": [str(self.val_df["timestamp"].min()), str(self.val_df["timestamp"].max())],
                "test": [str(self.test_df["timestamp"].min()), str(self.test_df["timestamp"].max())],
            },
        }
        with open(os.path.join(self.data_dir, "metrics_summary.json"), "w") as f:
            json.dump(metrics_summary, f, indent=4)

        print(f"[OK] All models saved to {models_path}")
        print(f"[OK] Anomaly detector saved to {anom_path}")
        print("[OK] Pipeline execution successfully completed!")

        return metrics_summary


def _optional_csv(path: str, parse_dates: list = None) -> pd.DataFrame:
    if not os.path.exists(path):
        return pd.DataFrame()
    df = pd.read_csv(path)
    for col in parse_dates or []:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col])
    return df


def load_pipeline_artifacts(data_dir: str = "data", model_dir: str = "saved_models") -> Dict[str, Any]:
    """Loads all trained pipeline artifacts for Streamlit app consumption."""
    models_path = os.path.join(model_dir, "campus_energy_models.joblib")
    anom_path = os.path.join(model_dir, "energy_anomaly_detector.joblib")

    saved_model_dict = joblib.load(models_path)
    anomaly_detector = joblib.load(anom_path)

    featured_df = pd.read_csv(os.path.join(data_dir, "featured_campus_energy_data.csv"))
    featured_df["timestamp"] = pd.to_datetime(featured_df["timestamp"])

    test_results_df = pd.read_csv(os.path.join(data_dir, "test_predictions_with_anomalies.csv"))
    test_results_df["timestamp"] = pd.to_datetime(test_results_df["timestamp"])

    shap_importance_df = pd.read_csv(os.path.join(data_dir, "shap_feature_importance.csv"))

    with open(os.path.join(data_dir, "metrics_summary.json"), "r") as f:
        metrics_summary = json.load(f)

    return {
        "models": saved_model_dict["models"],
        "best_model_name": saved_model_dict["best_model_name"],
        "feature_cols": saved_model_dict["feature_cols"],
        "target_col": saved_model_dict["target_col"],
        "building_profiles": saved_model_dict["building_profiles"],
        "anomaly_detector": anomaly_detector,
        "featured_df": featured_df,
        "test_results_df": test_results_df,
        "shap_importance_df": shap_importance_df,
        "metrics_summary": metrics_summary,
        "building_metadata_df": _optional_csv(os.path.join(data_dir, "building_metadata.csv")),
        "campus_events_df": _optional_csv(os.path.join(data_dir, "campus_events.csv"), ["start_date", "end_date"]),
        "monthly_billing_df": _optional_csv(os.path.join(data_dir, "monthly_billing_summary.csv")),
        "per_building_metrics_df": _optional_csv(os.path.join(data_dir, "per_building_metrics.csv")),
        "data_quality_df": _optional_csv(os.path.join(data_dir, "data_quality_audit.csv")),
        "train_test_drift_df": _optional_csv(os.path.join(data_dir, "train_test_drift.csv")),
        "anomaly_type_df": _optional_csv(os.path.join(data_dir, "anomaly_type_breakdown.csv")),
        "shap_dependence_df": _optional_csv(os.path.join(data_dir, "shap_dependence_sample.csv")),
    }
