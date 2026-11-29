"""Unified Service for Training, Loading & Inferring Across the 8 NEXUS ML Engines."""

import json
from pathlib import Path
from typing import Any, Dict, Optional
import joblib
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.config import LEGACY_WEBAPP_DIR, get_settings
from backend.database import session_scope
from backend.db_models import ModelRegistryEntry, TelemetryLive
from backend.seed import BUILDING_PROFILES
from ml_engine.adaptive.drift_mlops import compute_seasonal_and_feature_drift
from ml_engine.anomaly.sentinel import NexusSentinelDetector, evaluate_sentinel
from ml_engine.diagnosis.diagnostic import NexusDiagnosticEngine
from ml_engine.forecasting.bdg2_honest import run_honest_bdg2_evaluation
from ml_engine.forecasting.forecaster import (
    DAY_AHEAD_FEATURES,
    build_causal_day_ahead_features,
    train_nexus_day_ahead_suite,
)
from ml_engine.maintenance.health import evaluate_equipment_health
from ml_engine.risk.risk_model import compute_campus_risk_assessment
from ml_engine.solar.solar_model import benchmark_solar_models


class MLEngineService:
    """Loads/trains versioned NEXUS ML bundles stored strictly in model_registry/ (separate from GitHub_WebApp/)."""

    def __init__(self):
        self.settings = get_settings()
        self.bundle_dir = self.settings.model_registry_dir / "nexus_v2"
        self.bundle_dir.mkdir(parents=True, exist_ok=True)
        self._fc_bundle: Optional[Dict[str, Any]] = None
        self._sentinel: Optional[NexusSentinelDetector] = None
        self._diagnostic: Optional[NexusDiagnosticEngine] = None
        self._summary: Optional[Dict[str, Any]] = None

    def _raw_df(self) -> pd.DataFrame:
        return pd.read_csv(LEGACY_WEBAPP_DIR / "data" / "raw_campus_energy_data.csv", parse_dates=["timestamp"])

    def _bdg2_df(self) -> pd.DataFrame:
        return pd.read_csv(LEGACY_WEBAPP_DIR / "data" / "bdg2" / "bdg2_campus_hourly.csv.gz", parse_dates=["timestamp"])

    def train_and_benchmark_all(self, register_in_db: bool = True) -> Dict[str, Any]:
        raw_df = self._raw_df()
        bdg2_df = self._bdg2_df()

        # 1. Model 1: NEXUS Forecast (Midnight Day-Ahead + CQR + LSTM/GRU)
        fc_bundle = train_nexus_day_ahead_suite(raw_df, self.bundle_dir)

        # Build causal expected_kwh across all rows for residual-based Sentinel & Diagnostic
        feat_df = build_causal_day_ahead_features(raw_df).dropna(subset=DAY_AHEAD_FEATURES + ["total_power_kwh"]).sort_values(["timestamp", "building_id"]).reset_index(drop=True)
        winner_model = fc_bundle["winner_model"]
        feat_df["expected_kwh"] = np.maximum(0.0, winner_model.predict(feat_df[DAY_AHEAD_FEATURES]))

        days = np.sort(pd.to_datetime(feat_df["timestamp"]).dt.normalize().unique())
        d2 = pd.Timestamp(days[int(len(days) * 0.75)])
        d3 = pd.Timestamp(days[int(len(days) * 0.85)])
        tr_sent = feat_df[feat_df["timestamp"] < d2]
        cal_sent = feat_df[(feat_df["timestamp"] >= d2) & (feat_df["timestamp"] < d3)]
        te_sent = feat_df[feat_df["timestamp"] >= d3]

        # 2. Model 2: NEXUS Sentinel (Hybrid MAD + IsolationForest + PyTorch Autoencoder + CUSUM)
        sentinel = NexusSentinelDetector().fit(tr_sent, cal_sent)
        scored_test = sentinel.score(te_sent)
        sentinel_eval = evaluate_sentinel(scored_test)
        joblib.dump(sentinel, self.bundle_dir / "nexus_sentinel.joblib")

        # 3. Model 3: NEXUS Diagnostic (XGBoost + RF fault classification + SHAP)
        diag = NexusDiagnosticEngine()
        diag_eval = diag.fit_and_evaluate(tr_sent, te_sent)
        joblib.dump(diag, self.bundle_dir / "nexus_diagnostic.joblib")

        # 4. Model 6: NEXUS Solar benchmark
        solar_eval = benchmark_solar_models(raw_df, BUILDING_PROFILES)

        # 5. Model 8: Drift audit
        drift_eval = compute_seasonal_and_feature_drift(raw_df)

        # 6. Honest BDG2 Day-Ahead Scale-Aware Benchmark
        bdg2_honest = run_honest_bdg2_evaluation(bdg2_df)

        summary = {
            "version": "2.0.0-nexus",
            "forecast_winner": fc_bundle["winner_model_name"],
            "forecast_leaderboard": fc_bundle["leaderboard"],
            "cqr_summary": fc_bundle["cqr_summary"],
            "per_building_forecast": fc_bundle["per_building"],
            "sentinel_evaluation": sentinel_eval,
            "diagnostic_evaluation": diag_eval,
            "solar_benchmark": solar_eval,
            "drift_audit": drift_eval,
            "bdg2_honest_day_ahead": bdg2_honest,
            "split_dates": fc_bundle["split_dates"],
        }
        (self.bundle_dir / "nexus_benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")

        self._fc_bundle = fc_bundle
        self._sentinel = sentinel
        self._diagnostic = diag
        self._summary = summary

        if register_in_db:
            with session_scope() as db:
                top_row = fc_bundle["leaderboard"][0]
                for fam, mid, met, path in [
                    ("NEXUS_Forecast_DayAhead", "nexus-forecast-v2", top_row, self.bundle_dir / "nexus_day_ahead_bundle.joblib"),
                    ("NEXUS_Sentinel", "nexus-sentinel-v2", sentinel_eval["point_level"], self.bundle_dir / "nexus_sentinel.joblib"),
                    ("NEXUS_Diagnostic", "nexus-diagnostic-v2", diag_eval, self.bundle_dir / "nexus_diagnostic.joblib"),
                ]:
                    existing = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.model_id == mid).first()
                    if existing:
                        existing.metrics_json = json.dumps(met)
                        existing.stage = "champion"
                    else:
                        db.add(
                            ModelRegistryEntry(
                                model_id=mid,
                                family=fam,
                                version="2.0.0",
                                stage="champion",
                                dataset_version="synthetic-8bldg-2024-2025",
                                metrics_json=json.dumps(met),
                                config_json=json.dumps({"protocol": "midnight_day_ahead", "features": len(DAY_AHEAD_FEATURES)}),
                                artifact_path=str(path),
                                promoted_by="nexus_trainer",
                            )
                        )
        return summary

    def ensure_loaded(self) -> None:
        fc_path = self.bundle_dir / "nexus_day_ahead_bundle.joblib"
        sent_path = self.bundle_dir / "nexus_sentinel.joblib"
        diag_path = self.bundle_dir / "nexus_diagnostic.joblib"
        sum_path = self.bundle_dir / "nexus_benchmark_summary.json"
        if not (fc_path.exists() and sent_path.exists() and diag_path.exists() and sum_path.exists()):
            self.train_and_benchmark_all()
            return
        if self._fc_bundle is None:
            self._fc_bundle = joblib.load(fc_path)
        if self._sentinel is None:
            self._sentinel = joblib.load(sent_path)
        if self._diagnostic is None:
            self._diagnostic = joblib.load(diag_path)
        if self._summary is None:
            self._summary = json.loads(sum_path.read_text(encoding="utf8"))

    def get_benchmark_summary(self) -> Dict[str, Any]:
        self.ensure_loaded()
        assert self._summary is not None
        return self._summary

    def predict_building(
        self,
        building_id: str,
        horizon_hours: int = 24,
        model_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.ensure_loaded()
        assert self._fc_bundle is not None
        raw = self._raw_df()
        b_raw = raw[raw["building_id"] == building_id].sort_values("timestamp").tail(24 * 20).copy()
        if b_raw.empty:
            raise ValueError(f"Unknown building '{building_id}'.")

        last_ts = pd.to_datetime(b_raw["timestamp"]).max()
        future_hours = min(horizon_hours, 168)
        future_ts = pd.date_range(last_ts + pd.Timedelta(hours=1), periods=24, freq="h")
        fut_frame = pd.DataFrame({
            "timestamp": future_ts,
            "building_id": building_id,
            "area_sqm": float(b_raw["area_sqm"].iloc[-1]),
            "temperature_c": np.nan,
            "humidity_pct": np.nan,
            "solar_generation_kwh": np.nan,
            "occupancy_rate": np.nan,
            "total_power_kwh": np.nan,
        })
        combined = pd.concat([b_raw, fut_frame], ignore_index=True)
        feat_df = build_causal_day_ahead_features(combined).tail(24).copy()
        # Keep consistent building_code from full training encoding
        all_buildings = sorted(BUILDING_PROFILES.keys())
        feat_df["building_code"] = all_buildings.index(building_id) if building_id in all_buildings else 0

        chosen_name = model_name if model_name and model_name in self._fc_bundle["all_models"] else self._fc_bundle["winner_model_name"]
        mdl = self._fc_bundle["all_models"][chosen_name]
        preds_24 = np.maximum(0.0, mdl.predict(feat_df[DAY_AHEAD_FEATURES]))
        lo_raw = np.maximum(0.0, self._fc_bundle["q_lo"].predict(feat_df[DAY_AHEAD_FEATURES]))
        hi_raw = np.maximum(lo_raw, self._fc_bundle["q_hi"].predict(feat_df[DAY_AHEAD_FEATURES]))
        is_day = ((feat_df["hour"] >= 7) & (feat_df["hour"] <= 22)).astype(int)
        adj = np.array([self._fc_bundle["cqr_adj"].get((building_id, int(d)), 0.0) for d in is_day])
        lo_24 = np.maximum(0.0, lo_raw - adj)
        hi_24 = np.maximum(lo_24, hi_raw + adj)

        # Extend cleanly to 168h if 7-day requested using day-by-day diurnal repetition of the 24h cycle
        repeats = max(1, future_hours // 24)
        timestamps = pd.date_range(last_ts + pd.Timedelta(hours=1), periods=future_hours, freq="h")
        exp_series = np.tile(preds_24, repeats)[:future_hours]
        lo_series = np.tile(lo_24, repeats)[:future_hours]
        hi_series = np.tile(hi_24, repeats)[:future_hours]

        rows = [
            {
                "timestamp": ts.isoformat(),
                "expected_kwh": round(float(e), 2),
                "lower_80_kwh": round(float(l), 2),
                "upper_80_kwh": round(float(h), 2),
            }
            for ts, e, l, h in zip(timestamps, exp_series, lo_series, hi_series)
        ]
        return {
            "building_id": building_id,
            "model": chosen_name,
            "protocol": "midnight_day_ahead",
            "horizon_hours": future_hours,
            "total_kwh": round(float(np.sum(exp_series)), 2),
            "peak_kw": round(float(np.max(exp_series)), 2),
            "mean_interval_half_width_kwh": round(float(np.mean((hi_series - lo_series) / 2.0)), 2),
            "hourly": rows,
        }

    def detect_latest_for_building(self, db: Session, building_id: str) -> Dict[str, Any]:
        self.ensure_loaded()
        assert self._sentinel is not None and self._diagnostic is not None
        live = db.query(TelemetryLive).filter(TelemetryLive.building_id == building_id).order_by(TelemetryLive.id.desc()).limit(48).all()
        if len(live) >= 12:
            df = pd.DataFrame([
                {
                    "timestamp": r.timestamp,
                    "building_id": r.building_id,
                    "total_power_kwh": r.total_power_kwh,
                    "hvac_power_kwh": r.hvac_power_kwh,
                    "lighting_power_kwh": r.lighting_power_kwh,
                    "equipment_power_kwh": r.equipment_power_kwh,
                    "temperature_c": r.temperature_c,
                    "occupancy_rate": r.occupancy_rate,
                    "power_factor": r.power_factor,
                    "voltage_v": r.voltage_v,
                    "hour": r.timestamp.hour,
                    "is_weekend": int(r.timestamp.weekday() >= 5),
                }
                for r in reversed(live)
            ])
        else:
            raw = self._raw_df()
            df = raw[raw["building_id"] == building_id].tail(48).copy()

        df["expected_kwh"] = df["total_power_kwh"].rolling(24, min_periods=1).median().shift(1).bfill()
        scored = self._sentinel.score(df)
        last = scored.iloc[-1]
        diag = self._diagnostic.diagnose(last)
        return {
            "building_id": building_id,
            "status": "Anomalous" if int(last["detected_anomaly"]) == 1 else "Normal",
            "severity": str(last["detected_severity"]),
            "score": float(last["sentinel_score"]),
            "residual_zscore": round(float(last["residual_mad_z"]), 2),
            "likely_cause": diag["ranked_diagnoses"][0]["fault_class"],
            "diagnosis": diag,
        }

    def health_and_risk(self, db: Session) -> Dict[str, Any]:
        raw = self._raw_df().tail(8 * 336)
        return {
            "equipment_health": evaluate_equipment_health(db, raw),
            "campus_risk": compute_campus_risk_assessment(db),
        }


ml_engine_service = MLEngineService()
