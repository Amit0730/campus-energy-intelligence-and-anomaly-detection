# 🎓 INT395 Viva & Presentation Preparation Guide
## Project 15: Campus Energy Consumption Intelligence & Anomaly Detection
**Total Marks: 35 Marks | Aligned with Official Rubrics**

---

### Rubric Component 1: Problem Understanding & Formulation (3 Marks)
**Expected Technical Defence**:
- **What problem does this project solve?**
  University campuses are multi-zone microgrids containing distinct building types (academic lecture halls, computer labs, 24/7 libraries, student residential dorms, and high-load commercial dining halls). Electricity load is highly non-linear, driven by weather extremes (temperature, solar radiation), occupancy shifts (class schedules, exam weeks, vacations), and equipment usage. Without intelligence, off-hours HVAC runaways, faulty relays, and equipment short-circuits cause massive energy wastage, expensive peak-demand utility penalties, and unnecessary carbon emissions.
- **What is the ML formulation?**
  A dual-engine architecture:
  1. **Supervised Regression & Probabilistic Bounds**: Hourly time-series electricity forecasting ($\hat{y}_{t}$ in $kWh$) and $P_{10}$ to $P_{90}$ quantile uncertainty bands for each building and the aggregate campus.
  2. **Adaptive Anomaly Detection & Diagnostics**: Hybrid isolation forest and building-specific studentized residual detector ($z = \frac{y - \hat{y}}{\sigma_{b}}$) to flag anomalous consumption, assign severity tiers (Low, Medium, High, Critical), identify the sub-meter circuit driver (HVAC, Lighting, Equipment), calculate financial wastage ($₹$), and diagnose root causes.

---

### Rubric Component 2: Dataset, EDA & Data Quality Analysis (4 Marks)
**Expected Technical Defence**:
- **Dataset characteristics**:
  - 2 full years of continuous hourly records (87,720 building-hours across 5 buildings).
  - Features: ambient temperature ($^\circ\text{C}$), relative humidity ($\%$), solar radiation ($W/m^2$), wind speed ($m/s$), occupancy rate ($0.0-1.0$), academic flags (`is_exam_week`, `is_vacation`, `is_holiday`, `is_weekend`), sub-metering channels (HVAC, lighting, equipment), and realistic anomaly injections.
- **Key EDA Findings**:
  - Academic buildings exhibit heavy diurnal demand strictly between 08:00 and 18:00 on weekdays, dropping by ~80% on weekends.
  - Hostels show an inverse profile (peaks during 06:30–09:00 and 18:00–00:00, remaining high throughout weekends).
  - Temperature shows a strong non-linear polynomial relationship with energy due to HVAC cooling loads above the 22°C baseline.

---

### Rubric Component 3: Data Preprocessing & Feature Engineering (5 Marks)
**Expected Technical Defence**:
- **How was data leakage prevented?**
  Chronological splitting was strictly enforced (first 70% train: 61,400 samples, next 15% validation: 13,160 samples, final 15% completely unseen future test set: 13,160 samples). No future information was used during feature normalization or rolling window calculations (`closed='left'` equivalent via lag-1 shift).
- **Engineered Features (43 total)**:
  1. *Cyclic trigonometric transforms*: $\sin/\cos$ mappings for hour (period 24), day of week (period 7), and month (period 12) so the model recognizes 23:00 is adjacent to 00:00.
  2. *Thermodynamic indicators*: Cooling Degree Hours ($\text{CDH} = \max(0, T - 22)$), Heating Degree Hours ($\text{HDH} = \max(0, 16 - T)$), and Rothfusz Heat Index.
  3. *Autoregressive Lags*: $t-1\text{h}, t-2\text{h}, t-24\text{h}$ (yesterday), $t-168\text{h}$ (same hour last week) computed per building.
  4. *Rolling statistics*: Backward rolling mean, standard deviation, min, and max over 6h, 24h, and 168h windows.

---

### Rubric Component 4: Model Development & Comparative Analysis (5 Marks)
**Expected Technical Defence**:
- **Why compare multiple models?**
  To establish an empirical baseline and justify why non-linear tree-based ensembles and stacking architectures outperform linear and persistence heuristics.
- **Benchmarked Models**:
  1. *Persistence Baseline*: Predicts same hour yesterday ($t-24\text{h}$) ($R^2 = 0.6252$, RMSE $27.38\text{ kWh}$).
  2. *Ridge Regression*: Linear model with L2 regularization ($\alpha=10.0$) ($R^2 = 0.8333$, RMSE $18.26\text{ kWh}$).
  3. *Random Forest Regressor*: Bagging ensemble capturing complex non-linear feature interactions ($R^2 = 0.8761$, RMSE $15.75\text{ kWh}$).
  4. *LightGBM Regressor*: Fast, leaf-wise gradient boosting using histogram binning ($R^2 = 0.8850$, RMSE $15.17\text{ kWh}$).
  5. *XGBoost Regressor*: Depth-wise extreme gradient boosting with second-order Taylor expansion loss approximation (**Best Model**: $R^2 = 0.8855$, RMSE **$15.133\text{ kWh}$**, MAPE **$8.35\%$**).
  6. *Stacking Ensemble*: Meta-regressor blending predictions from Ridge, RF, LightGBM, and XGBoost ($R^2 = 0.8796$).

---

### Rubric Component 5: Ensemble Learning & Ablation Study (4 Marks)
**Expected Technical Defence**:
- **Ensemble architecture**:
  Stacking Regressor using a multi-level learning framework. Level-0 base estimators generate out-of-fold predictions that feed into a Level-1 Ridge meta-learner, minimizing generalization variance.
- **Ablation Study Defense**:
  - Full Model (43 features) achieves $R^2 = 0.8825$, RMSE $15.33\text{ kWh}$.
  - Removing Weather/Thermal features increases RMSE by **$+0.87\text{ kWh}$** (drops $R^2$ to $0.8688$).
  - Removing Calendar & Occupancy features increases RMSE by **$+1.29\text{ kWh}$** (drops $R^2$ to $0.8618$).
  - Pure Autoregressive Lags Only yields high error (RMSE $19.04\text{ kWh}$, $+3.71\text{ kWh}$ error jump).
  - *Conclusion*: Composite multi-variate modeling is mathematically proven essential.

---

### Rubric Component 6: Quantile Regression & Uncertainty Estimation (3 Marks)
**Expected Technical Defence**:
- **Why Quantile Loss?**
  Instead of only predicting mean expected load $\hat{y}$, facility managers must prepare for upper limit surges to avoid utility demand penalties.
- We train LightGBM with asymmetric pinball quantile loss at $\alpha = 0.10$ ($P_{10}$) and $\alpha = 0.90$ ($P_{90}$).
- Enforces mathematical monotonicity ($P_{10} \le \hat{y} \le P_{90}$) providing a calibrated 80% empirical prediction interval.

---

### Rubric Component 7: Adaptive Anomaly Detection & Submeter Attribution (3 Marks)
**Expected Technical Defence**:
- **Detection Architecture**:
  - Building-adaptive studentized residual z-scores ($z_b = \frac{e_i}{\sigma_b}$) prevent variance dilution across small and large facilities.
  - Hybrid fusion: Isolation Forest identifies high-dimensional feature space outliers, while dynamic residual thresholds capture off-hours leaks and equipment spikes.
- **Evaluation Performance**:
  - **Precision**: **$97.95\%$** (only 7 false positives across 13,160 test hours).
  - **Recall**: **$86.79\%$** (335 true anomalies captured, elevated from 72.02%).
  - **F1-Score**: **$0.9203$**.
- **Sub-meter Attribution**: Automatically maps faults to HVAC, Lighting Circuits, Heavy Equipment, or Main Incomer.

---

### Rubric Component 8: Explainable AI / Model Interpretability (3 Marks)
**Expected Technical Defence**:
- **Why Tree SHAP (SHapley Additive exPlanations)?**
  Tree SHAP provides mathematically proven game-theoretic properties (efficiency, symmetry, additivity) satisfying:
  $$\hat{y} = \phi_0 + \sum_{j=1}^{M} \phi_j$$
- **Top Campus Energy Drivers**:
  1. `power_lag_24h` (Mean $|\text{SHAP}| = 12.96\text{ kWh}$): Baseline circadian load inertia.
  2. `area_sqm` (Mean $|\text{SHAP}| = 7.81\text{ kWh}$): Spatial facility scale.
  3. `occ_x_temp` (Mean $|\text{SHAP}| = 7.23\text{ kWh}$): Non-linear occupancy cooling interaction.
  4. `power_lag_168h` & `power_lag_1h`: Weekly seasonality and short-term autoregression.

---

### Rubric Component 9: Deployment, Digital Twin & Microservices (2 Marks)
**Expected Technical Defence**:
- **Interactive Streamlit Web Dashboard (8 Modules)**:
  1. *Command Center*: Live building status, load gauges, avoidable wastage KPIs, and aggregated 14-day load profiles.
  2. *Exploratory Data Analysis*: Plotly diurnal profiles, correlation matrices, sub-metering breakdown, and calendar heatmaps.
  3. *Forecasting Studio*: Multi-model comparison, dynamic test horizons, and interactive time-series forecasting.
  4. *Anomaly Alert Center*: Color-coded timelines, root cause diagnostics, severity triage, and wastage calculations.
  5. *SHAP Explainability Studio*: Global bar ranking and single-hour waterfall decomposition.
  6. *Scenario Simulator*: Climate & calendar what-if projections and operational stress testing.
  7. *Building Benchmarking*: Energy Use Intensity ($kWh/m^2/year$) and sustainability ratings.
  8. *About Us*: Developer profiles and GitHub links.
- **FastAPI REST Microservice (`api.py`)**:
  - `/predict`: Returns point load prediction.
  - `/detect-anomalies`: Returns fault flag, severity, and ₹ loss.
  - `/metadata`: Serves monitored building metadata.

---

### Rubric Component 10: Code Quality, Testing & CI/CD (3 Marks)
**Expected Technical Defence**:
- **Clean Production Architecture**: Modular design across `src/` (`data_generator.py`, `preprocessing.py`, `models.py`, `anomaly_detector.py`, `explainability.py`, `pipeline.py`).
- **Containerization**: `Dockerfile` and `docker-compose.yml` for unified deployment.
- **CI/CD**: GitHub Actions workflow (`.github/workflows/ci.yml`) validating tests and artifact integrity on push.


