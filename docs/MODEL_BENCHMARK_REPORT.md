# CAMPUS NEXUS — Model Benchmark & Evaluation Report

All metrics below are taken directly from persisted benchmark outputs in `GitHub_WebApp/data/` (preserved academic baseline) and `model_registry/nexus_v2/nexus_benchmark_summary.json` (CAMPUS NEXUS v2). Simulated experiments and historical benchmarks are reported strictly separately.

---

## 1. Preserved Academic Baseline (`GitHub_WebApp/data/metrics_summary.json`)

- **Dataset:** 8-Building Campus Hourly Energy (`140,352` total rows, `21,056` test rows, `2025-09-13` to `2025-12-31`, 47 features including short-horizon rolling/1h features).
- **Best Rolling Model:** `XGBoost Regressor` — `Test R2: 0.8664`, `Test RMSE: 16.842 kWh`, `Test MAE: 5.893 kWh`, `Test MAPE: 9.18%`.
- **Legacy Anomaly Detector (`Isolation Forest + Residual Z-Score`):** `Precision: 0.9976`, `Recall: 0.6510`, `F1: 0.7879` (`TP=416, FP=1, FN=223`).
- **Known Legacy Fault Weakness (`GitHub_WebApp/data/anomaly_type_breakdown.csv`):**
  - `Off-Hours HVAC Leakage`: `99.6%` (`223 / 224`)
  - `Heavy Equipment Overload`: `59.4%` (`114 / 192`)
  - `Power Phase Loss / Sensor Fault`: `43.5%` (`54 / 124`)
  - `Lighting Relay Jam / Basal Creep`: `25.3%` (`25 / 99`)
- **Legacy Causal Midnight Day-Ahead Baseline (`GitHub_WebApp/energy_console/data/day_ahead/experiment.json`):** `XGBoost Test MAE: 9.031 kWh`, `Test RMSE: 19.241 kWh`.

---

## 2. CAMPUS NEXUS v2 Forecasting Benchmarks (`model_registry/nexus_v2/nexus_benchmark_summary.json`)

### A. Causal Midnight Day-Ahead Protocol (Zero 1h/2h Same-Day Leakage)
Split dates: Train `2024-01-15` to `2025-03-19` | Val `2025-03-20` to `2025-07-04` | Cal `2025-07-05` to `2025-09-14` | Test `2025-09-15` to `2025-12-31`.

| Model | Val MAE | Val RMSE | Test MAE | Test RMSE | Test MAPE (%) | Test R2 |
|---|---:|---:|---:|---:|---:|---:|
| **LightGBM L1 (Day-Ahead)** | **10.173** | **20.252** | **8.137** | **18.786** | **11.88** | **0.8309** |
| XGBoost L1 (Day-Ahead) | 10.261 | 20.365 | 8.159 | 18.809 | 11.95 | 0.8305 |
| PyTorch LSTM | 10.968 | 21.544 | 8.577 | 19.201 | 12.59 | 0.8234 |
| PyTorch GRU | 10.923 | 21.364 | 8.599 | 19.217 | 12.66 | 0.8231 |
| Random Forest | 10.930 | 20.688 | 9.071 | 19.251 | 14.13 | 0.8225 |
| Stacking Ensemble | 11.832 | 21.231 | 9.567 | 19.329 | 14.75 | 0.8210 |
| Ridge Regression | 12.480 | 23.073 | 10.228 | 20.346 | 16.21 | 0.8017 |
| Yesterday Baseline | 15.786 | 30.494 | 12.790 | 27.692 | 19.36 | 0.6327 |

- **Improvement over legacy day-ahead baseline:** Test MAE reduced from `9.031 kWh` to `8.137 kWh` (`-9.9%` error).
- **Per-Building Adaptive Conformal Quantile Regression (CQR, Target 80%):** Achieved `empirical_coverage: 0.8033` with `mean_half_width_kwh: 11.37 kWh`.
- **Research Data Center Disclosure:** All-hours `R2: 0.1087` (`MAE: 8.343 kWh`, `RMSE: 30.297 kWh`) vs. clean non-anomalous hours `R2: 0.8328` (`MAE: 3.674 kWh`, `RMSE: 4.899 kWh`), confirming that rare injected equipment spikes drive the high-variance all-hours RMSE/R2 gap rather than base load failure.

### B. Honest Real-World BDG2 Day-Ahead Audit (`bdg2_honest_day_ahead`, 69,326 Test Rows)
Legacy BDG2 reporting (`GitHub_WebApp/data/bdg2/bdg2_benchmark_summary.json`) showed `Test R2: 0.9982` due to pooling 8 buildings of vastly different scales (`Fox_health_Lorena` vs. `Fox_education_Otilia`) together with 1h lag features. Under strict 24h midnight day-ahead features:

| Model | Pooled R2 (Scale-Inflated) | Macro Per-Building R2 (True Skill) | Macro Per-Building MAE | Pooled RMSE |
|---|---:|---:|---:|---:|
| **LightGBM L1** | 0.9957 | **0.8167** | **11.174** | **18.362** |
| XGBoost L1 | 0.9952 | 0.8032 | 11.725 | 19.346 |
| Ridge Regression | 0.9953 | 0.7712 | 12.523 | 19.105 |
| Yesterday Baseline | 0.9907 | 0.6125 | 15.290 | 26.918 |

---

## 3. NEXUS Sentinel Anomaly Detection (`ml_engine/anomaly/sentinel.py`)

Combines per-building MAD residuals, weather-normalized HVAC Huber models (`cdh` + `hdh` + `solar_radiation_wm2`), occupancy/daylight-normalized lighting Huber models, Isolation Forest, a PyTorch Autoencoder, voltage/power-factor electrical rules, and damped CUSUM drift accumulation:

- **Overall Point-Level Test Performance:** `Precision: 0.9953`, `Recall: 0.9984`, `F1: 0.9968` (`TP=630, FP=3, FN=1`) — solving the legacy `0.6510` recall weakness while preserving low false-alarm rates.
- **Incident-Level Test Recall:** `0.9984` (`609 / 610` incidents detected).
- **Per-Fault Class Breakdown:**
  - `Heavy Equipment Overload`: `100.0%` (`191 / 191`, up from `59.4%`)
  - `Lighting Relay Jam / Basal Creep`: `100.0%` (`98 / 98`, up from `25.3%`)
  - `Off-Hours HVAC Leakage`: `100.0%` (`220 / 220`, up from `99.6%`)
  - `Power Phase Loss / Sensor Fault`: `99.18%` (`121 / 122`, up from `43.5%`)

---

## 4. Diagnostic, Solar & Drift Findings

- **Multiclass Fault Diagnostic (`ml_engine/diagnosis/diagnostic.py`):** Held-out synthetic fault accuracy `0.9984` (XGBoost) and `1.0` (Random Forest) across the 4 fault classes. **Limitation:** trained strictly on synthetic injected archetypes; real commissioning requires labeled site faults, and SHAP attribution indicates statistical association rather than physical causation.
- **Solar PV Modeling (`28,071` test records):** Physical PV baseline (`MAE: 1.181 kWh`, `R2: 0.9932`), Ridge Solar (`MAE: 4.474 kWh`, `R2: 0.9285`), LightGBM Solar (`MAE: 0.076 kWh`, `R2: 1.0`). *(Note: synthetic solar uses deterministic irradiance + temperature derating; real-world clouds/soiling yield higher MAE.)*
- **Seasonal Drift Audit (`compute_seasonal_and_feature_drift`):** Chronological split detects **Significant Drift** on `temperature_c` (`PSI=0.9412`, Train mean `26.814 C` -> Test autumn/winter mean `21.283 C`), **Moderate Shift** on `power_factor` (`PSI=0.1840`) and `total_power_kwh` (`PSI=0.1281`), and **Stable** distributions for solar, humidity, and occupancy.
- **Predictive Maintenance Limitation (`ml_engine/maintenance/health.py`):** Computes real slope & CUSUM PF drift checks, explicitly setting `rul_available=False` rather than fabricating ungrounded Remaining Useful Life (RUL) hour estimates without run-to-failure survival logs.
