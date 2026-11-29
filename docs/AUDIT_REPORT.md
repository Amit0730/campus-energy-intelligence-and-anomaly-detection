# CAMPUS NEXUS — Phase Zero Engineering Audit Report

**Academic Project Title:** Campus Energy Consumption Intelligence & Anomaly Detection  
**System Upgrade Target:** CAMPUS NEXUS + NEXUS AI (Local-First Energy Management & Autonomous Optimization)  
**Audit Date:** 2026-11-26  
**Original Authors Preserved:** Amit Kumar Singh (Lead ML & Architecture), Atharva Rotake (Data Science & Energy Modeling)

---

## 1. Executive Audit Summary

A complete inspection of the workspace (`supervised learning/` and `GitHub_WebApp/`) confirmed a functional core research stack alongside **11 concrete engineering, data-science, and repository-hygiene weaknesses**. All active components in `GitHub_WebApp/` were verified intact and preserved without discarding any uncommitted local modifications.

---

## 2. Preserved Active Assets (`GitHub_WebApp/`)

| Component | Location | Status | Baseline Evidence |
|---|---|---|---|
| Streamlit Research Dashboard | `GitHub_WebApp/app.py`, `src/webapp_views.py` | Working | Smoke test passes across all 9 pages in Synthetic & BDG2 modes |
| Synthetic 8-Building Pipeline | `GitHub_WebApp/src/data_generator.py`, `src/pipeline.py` | Working | 140,352 rows (`2024-01-01` to `2025-12-31`), 47 engineered features |
| BDG2 Real-World Benchmark | `GitHub_WebApp/src/bdg2_data.py`, `data/bdg2/` | Working | 139,814 rows (8 Fox buildings) + Bobcat solar PV |
| 6-Model Forecasting Benchmark | `GitHub_WebApp/src/models.py`, `data/metrics_summary.json` | Working | XGBoost Test R² = 0.8664, RMSE = 16.842 kWh, MAE = 5.893 kWh |
| Anomaly Detector | `GitHub_WebApp/src/anomaly_detector.py` | Working (Weak Recall) | Precision = 99.76%, Recall = 65.10%, F1 = 0.7879 |
| SHAP Explainability | `GitHub_WebApp/src/explainability.py` | Working | Global TreeSHAP + local waterfall decomposition |
| Tariff & Solar Engine | `GitHub_WebApp/src/tariff_engine.py` | Working | ToU INR slabs, thermal-derated rooftop PV, power factor & CMD |
| Day-Ahead Forecasting Console | `GitHub_WebApp/energy_console/src/day_ahead.py` | Working | Strict midnight origin, XGBoost Test MAE = 9.031 kWh, RMSE = 19.241 |
| Conformal Prediction Intervals | `GitHub_WebApp/energy_console/src/day_ahead.py` | Working (Over-conservative) | 80% target achieved 90.06% coverage with wide constant bands |
| Incident Review & Ranking | `GitHub_WebApp/energy_console/src/incidents.py`, `planner.py` | Working | SQLite persistence + LogisticRegression active review ranking |
| Meter Upload & Forecasting | `GitHub_WebApp/energy_console/src/meter_upload.py` | Working | Strict UTC validation + on-the-fly XGBoost holdout evaluation |
| FastAPI Console API | `GitHub_WebApp/energy_console/server.py` | Working | Endpoints `/api/overview`, `/api/telemetry`, `/api/incident`, `/api/forecast`, `/api/evidence`, `/api/meter` |
| Enriched Test Suite | `GitHub_WebApp/tests/test_enriched_project.py` | Passing | 7/7 tests passed in 39.94s |

---

## 3. Baseline Test Results (Pre-Repair)

- `GitHub_WebApp/tests/test_enriched_project.py`: **7 passed** (39.94s) using `GitHub_WebApp/.venv`
- Root `tests/`: **5 collection errors** (`test_error_explanation.py`, `test_pipeline.py`, `test_scenario.py`, `test_sensitivity.py`, `test_upload_validation.py`) due to missing `src.*` modules.

---

## 4. Detailed Findings Across the 11 Investigated Weaknesses

### 1. Broken Legacy Imports and Missing Source Modules
- Root `tests/*.py`, `generate_report.py`, and `generate_ppt.py` imported `src.data_pipeline`, `src.risk_xai`, `src.error_explanation`, `src.scenario`, `src.sensitivity`, `src.upload_validation`, and legacy functions in `src.models` (`detect_multivariate_isolation_forest`, `detect_rolling_zscore`, `train_xgboost_forecast`, `train_sarima_forecast`, 4-arg `calculate_metrics`) that were absent from `root/src/`.
- `build_project_dossier.py` imported `agent.dossier_generator.build_a_to_z_dossier_pdf`, while `GitHub_WebApp/agent/` only contained orphaned `__pycache__/*.pyc` bytecode from deleted modules, creating a Python namespace-package shadow risk.

### 2. Dependency Inconsistencies
- `GitHub_WebApp/requirements.txt` omitted runtime packages used by `energy_console/server.py` and tests (`fastapi`, `uvicorn`, `pydantic`, `duckdb`, `pytest`), while `GitHub_WebApp/.venv` had 88 packages installed via `uv` without `pip`.
- Root `requirements.txt` omitted `lightgbm`, `fastapi`, `uvicorn`, `sqlalchemy`, `ortools`, `optuna`, `mlflow`, `networkx`, `faiss-cpu`, `paho-mqtt`, `duckdb`.
- Installed `torch` (`2.15.0+cpu`) lacks CUDA despite the host having an **NVIDIA GeForce RTX 4070 Laptop GPU (8,188 MiB VRAM)**.

### 3. Broken Documentation Links
- Root `README.md` linked to non-existent paths `GitHub_WebApp/data/day_ahead/assessment/Campus_Energy_Viva.pptx` and `Campus_Energy_Report.pdf` (removed when commit `1d53af4` was reverted by `ea21b3d`).

### 4. Uncommitted Repository Changes (`GitHub_WebApp/`)
- `git status` in `GitHub_WebApp/` shows 14 modified tracked files (`app.py`, `requirements.txt`, `src/*.py`, `data/*`, `saved_models/*`) plus untracked enriched modules (`energy_console/`, `src/bdg2_data.py`, `src/data_quality.py`, `src/live_weather.py`, `src/tariff_engine.py`, `src/webapp_views.py`, `data/bdg2/`, `tests/`).
- **Mitigation:** Protected strictly in place; no `git reset`, `checkout`, or `clean` operations executed.

### 5. Low Anomaly Detection Recall (`65.1%` overall; `52.77%` day-ahead)
- In `GitHub_WebApp/src/anomaly_detector.py`, residual standard deviation `res_std` is computed **globally** across all 8 heterogeneous buildings and **uncleanly** includes anomalous points (`residuals = actual - pred`), inflating `res_std` and desensitizing Z-scores on smaller buildings (`Dining_Hall_Mess`, `Sports_Complex`).
- Hard thresholds `|z| >= 3.5` or `(iso_flag == 1 and |z| >= 2.0)` miss moderate/gradual anomalies (223 False Negatives out of 639 injected test faults).
- Day-ahead combined detector (`energy_console/data/day_ahead/experiment.json`) achieved only **52.77% recall** (333 caught, 298 missed, F1 = 0.670).

### 6. Weak Detection of Gradual Lighting and Baseload Faults (`25.3%` recall)
- Observed breakdown (`data/anomaly_type_breakdown.csv`):
  - Off-Hours HVAC Leakage: **99.6%** (223/224)
  - Heavy Equipment Overload: **59.4%** (114/192)
  - Power Phase Loss / Sensor Fault: **43.5%** (54/124) — note `voltage_v` and `power_factor` are NOT fed into `EnergyAnomalyDetector.feature_cols`!
  - **Lighting Relay Jam / Basal Creep: 25.3% (25/99)** — small additive shifts (`0.8–1.5 * base_load_kw`) are masked by global `res_std`, lack sub-meter ratio / nocturnal baseload features, and get absorbed into `power_lag_1h` during sustained creep!

### 7. Misleading Pooled Aggregation & 1h-Lag Autoregression in BDG2 Scores
- `data/bdg2/bdg2_benchmark_summary.json` reports pooled Test $R^2 = 0.9982$ for LightGBM/XGBoost and $0.9906$ for Persistence Baseline.
- Inspection of `data/bdg2/bdg2_per_building_metrics.csv` proves this is an **aggregation artifact**:
  - Within-building Persistence $R^2$ ranges from `0.3525` (`Fox_public_Rhonda`) to `0.8094` (`Fox_lodging_Helen`).
  - Within-building ML $R^2$ ranges from `0.8708` (`Fox_public_Rhonda`) to `0.9655` (`Fox_education_Otilia`).
  - Because `Fox_education_Otilia` averages `933.1 kWh` while `Fox_health_Lorena` averages `41.1 kWh`, pooling all 8 buildings inflates total variance $\text{SST}_{\text{pooled}}$ with inter-building scale differences, pushing $R^2$ above `0.99`.
  - Additionally, `bdg2_data.py` uses `power_lag_1h` / `power_lag_2h` (1h rolling horizon) and dropped missing rows before `.shift()`, so lag indices can jump across gaps.

### 8. Research Data Center Forecasting Performance (`R² = 0.1568`, `RMSE = 30.059 kWh`)
- `Research_Data_Center` has a steady 24/7 base load (`68 kW`, small normal variance), but suffers random 3% injected faults (`+60% to +130%` overloads and `55–75%` phase drops). Because normal variance is small, unforecastable anomaly outliers inflate test RMSE (`30.06 kWh` vs MAE `8.34 kWh`) and collapse $R^2$ to `0.1568` (Persistence `-0.7226`). Clean-load vs anomaly-inclusive metrics must be reported separately, and robust Huber/L1 losses tested.

### 9. Seasonal Distribution Drift (`temperature_c PSI = 0.5134`, `cooling_degree_hours PSI = 0.5038`)
- Chronological 70/15/15 split places `2024-01` to `2025-05` (two springs + full summer) in Train, `2025-05` to `2025-09` (summer/monsoon) in Validation, and `2025-09` to `2025-12` (autumn/winter only) in Test.
- Consequently, `temperature_c` drops from `24.81°C` (Train) to `21.29°C` (Test), causing PSI = `0.5134` (`Significant Drift`). Seasonal weighting, calendar-aligned folds, and continuous PSI/KS monitoring are required.

### 10. Prediction Interval Calibration & Excessive Interval Width
- In `energy_console/src/day_ahead.py`, a single constant symmetric conformal quantile per building is calibrated on **Summer/Monsoon (`2025-07-05` to `2025-09-14`)** and applied uniformly across all 24 hours of **Autumn/Winter Test (`2025-09-15` to `2025-12-31`)**.
- Result: An 80% target interval yields **90.06% over-coverage** with excessive constant half-widths (e.g., `±29.13 kWh` on `Hostel_Boys_Block`, `±26.93 kWh` on `Academic_Block_1`) even during low-variance overnight hours (`02:00–05:00`). Hour-conditioned / quantile conformal intervals (CQR) are needed.

### 11. Application Performance and Scalability
- `GitHub_WebApp/app.py` loads full CSV datasets (`featured_campus_energy_data.csv` ~140k rows) eagerly into Pandas memory and re-instantiates `EnergyExplainer` inside UI callbacks.
- `GitHub_WebApp/energy_console/server.py` uses `@lru_cache` on full CSV reads, single-process SQLite without WAL/connection pooling, and has no WebSocket streaming, MQTT telemetry ingestion, DuckDB/Parquet columnar queries, or background task queue.

---

## 5. Architecture & Experiment Separation Policy

1. All preserved academic artifacts in `GitHub_WebApp/data/` and `GitHub_WebApp/saved_models/` remain **read-only and unaltered**.
2. All upgraded CAMPUS NEXUS models, experiments, registries, and telemetry databases are stored in versioned root directories (`data/nexus/`, `model_registry/`, `mlruns/`, `research/`).
