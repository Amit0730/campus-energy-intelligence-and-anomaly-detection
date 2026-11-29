# CAMPUS NEXUS — Versioned REST & WebSocket API Reference

**Base REST Prefix:** `/api/v1`  
**OpenAPI Docs (Interactive):** `http://127.0.0.1:8000/docs`  
**WebSocket Channels:** `/ws/telemetry`, `/ws/incidents`, `/ws/agent`, `/ws/optimization`

---

## 1. Authentication & RBAC (`/api/v1/auth`)
- `POST /api/v1/auth/login` — Authenticate with username/password; returns Bearer JWT (`HS256`), username, role, and expiry.
- `POST /api/v1/auth/logout` — Revoke active Bearer JWT in token revocation store (`_REVOKED_TOKENS`).
- `GET /api/v1/auth/me` — Return authenticated user profile.
- `GET /api/v1/auth/users` (`Administrator`) — List registered users.
- `POST /api/v1/auth/users` (`Administrator`) — Create user with RBAC role (`Administrator`, `Energy Operator`, `Maintenance Engineer`, `Researcher`, `Viewer`).

## 2. Buildings & Equipment Assets
- `GET /api/v1/buildings` — List all 8 monitored buildings (optional `building_type` filter), including `is_conceptual_twin` coordinates.
- `GET /api/v1/buildings/{building_id}` — Building metadata and ECBC EUI / tariff specs.
- `GET /api/v1/equipment` — List monitored equipment (Chillers, AHUs, Lighting Panels, Solar Inverters, Smart Meters, BESS Bank, EV Charger).
- `POST /api/v1/equipment/{equipment_id}/service` (`Administrator`, `Maintenance Engineer`, `Energy Operator`) — Log servicing event and reset health/status.

## 3. Analytics, Solar, Finance & Legacy Academic Benchmarks (`/api/v1/analytics`)
- `GET /api/v1/analytics/overview?dataset=synthetic|bdg2&days=30` — DuckDB/Parquet-backed KPI totals, explicit data origin label, active incidents, daily curve, and latest live stream snapshot.
- `GET /api/v1/analytics/daily?dataset=synthetic|bdg2&building_id=all&days=30` — Daily energy, solar, net cost, and CO2 summary.
- `GET /api/v1/analytics/hourly?dataset=synthetic|bdg2&building_id=all&limit=168` — Recent hourly load slice.
- `GET /api/v1/analytics/solar?days=60` — Synthetic 8-building rooftop solar analytics plus real BDG2 Bobcat solar benchmark records.
- `GET /api/v1/analytics/sustainability?days=90` — Carbon footprint, solar-avoided CO2 (`0.78 kg CO2/kWh`), and per-building ECBC EUI comparison.
- `GET /api/v1/analytics/finance` — Monthly campus electricity bills, solar savings, and contracted maximum demand (CMD) breach penalties (`monthly_billing_summary.csv`).
- `GET /api/v1/analytics/legacy-benchmarks` — Preserved academic results from `GitHub_WebApp/data/`.

## 4. Real-Time Telemetry & IoT (`/api/v1/telemetry`)
- `GET /api/v1/telemetry/live?building_id=all&limit=40` — Latest persisted virtual/MQTT telemetry rows plus stream stats.
- `POST /api/v1/telemetry/ingest` (`Administrator`, `Energy Operator`, `Maintenance Engineer`) — Validate, deduplicate (`sha256`), persist, and broadcast packet via WebSocket.
- `POST /api/v1/telemetry/tick` (`Administrator`, `Energy Operator`, `Researcher`) — Emit immediate single tick across all 8 meters.
- `POST /api/v1/telemetry/control` (`Administrator`, `Energy Operator`) — Switch `simulated_iot` / `replay_historical`, adjust speed (`0.25x`–`60x`), or inject/clear faults (`hvac_runaway`, `phase_sag`, `lighting_creep`).
- `GET /api/v1/telemetry/devices` — List virtual meters and supported protocol adapters (`mqtt`, `modbus_tcp`, `bacnet_ip`, `smart_meter_rest`).
- `POST /api/v1/telemetry/devices/register` (`Administrator`, `Energy Operator`) — Register meter protocol mapping.

## 5. NEXUS AI Autonomous Agent & Knowledge Graph
- `GET /api/v1/agent/status` — Local LLM status (`ollama`/`llamacpp`/`none`), allowlisted tools, run counts, and memory stats.
- `POST /api/v1/agent/run` (`Administrator`, `Energy Operator`, `Maintenance Engineer`, `Researcher`) — Execute 16-step bounded orchestrator across 7 modes (`observer`, `investigation`, `prediction`, `simulation`, `optimization`, `autonomous`, `learning`); sanitizes inputs against prompt injection and enforces E-stop (`423`).
- `GET /api/v1/agent/runs` — Inspect full 16-step execution traces, evidence refs, approval states, and summaries.
- `POST /api/v1/agent/runs/{run_id}/approve` (`Administrator`, `Energy Operator`) — Approve or reject pending recommendations.
- `POST /api/v1/agent/runs/{run_id}/cancel` (`Administrator`, `Energy Operator`) — Cooperative cancellation of an active/pending run.
- `GET /api/v1/agent/rag/search?query=...&top_k=5` — FAISS cosine semantic search over campus knowledge corpus.
- `GET /api/v1/knowledge-graph?building_id=all` — NetworkX campus topology nodes and directed edges.
- `GET /api/v1/knowledge-graph/propagate?node_id=BLDG:Academic_Block_1` — Downstream impact propagation analysis.

## 6. NEXUS ML Intelligence & MLOps Governance
- `GET /api/v1/ml/benchmarks` — Complete NEXUS v2 model leaderboard, CQR coverage, Sentinel per-fault recall, honest BDG2 macro metrics, solar comparison, and drift report.
- `POST /api/v1/ml/forecast` — Probabilistic 1h / 6h / 24h / 168h demand forecast with calibrated CQR lower/upper bounds.
- `GET /api/v1/ml/anomalies/detect/{building_id}` — Run Sentinel residual + sub-meter + Isolation Forest + Autoencoder + CUSUM scoring plus SHAP diagnostics.
- `GET /api/v1/ml/health-and-risk` — Equipment health scores, linear slopes, CUSUM alerts, explicit `rul_available=False`, and composite campus risk table.
- `POST /api/v1/ml/train` (`Administrator`, `Researcher`) — Retrain & evaluate NEXUS v2 ML bundle in `model_registry/nexus_v2/`.
- `GET /api/v1/mlops/models` — List registered champion/candidate/archived/rolled_back models.
- `GET /api/v1/mlops/drift` — PSI and KS statistical drift audit between chronological train and test windows.
- `POST /api/v1/mlops/challenger/train` (`Administrator`, `Researcher`) — Run Optuna Bayesian HPO + SQLite MLflow logging (`mlruns/mlflow.db`); stores challenger strictly as `candidate` (never auto-promotes).
- `POST /api/v1/mlops/models/{model_id}/stage` (`Administrator`, `Researcher`) — Explicitly `promote` or `rollback` registered model versions.

## 7. Incidents, Maintenance, Optimization, Simulation, Digital Twin, Reports & Research
- `GET /api/v1/incidents` — Filter 9-state incidents (`Detected`, `Investigating`, `Diagnosed`, `Awaiting Approval`, `Scheduled`, `In Progress`, `Resolved`, `Verified`, `Closed`).
- `POST /api/v1/incidents/{incident_id}/transition` (`Administrator`, `Energy Operator`, `Maintenance Engineer`) — Transition FSM state (auto-creates non-duplicate maintenance ticket on `Diagnosed`/`Scheduled`; increments `reopen_count` on reopening `Resolved`/`Verified`/`Closed`).
- `GET /api/v1/maintenance/tickets` & `PATCH /api/v1/maintenance/tickets/{ticket_id}` — Track and update work orders.
- `POST /api/v1/optimization/microgrid` & `GET /api/v1/optimization/schedules` — Solve OR-Tools CBC MILP battery + EV + flexible load schedule and persist independent constraint verification checks.
- `GET /api/v1/simulations/catalog`, `POST /api/v1/simulations/run`, `GET /api/v1/simulations/experiments` — Execute any of the 14 deterministic stress-test scenarios.
- `POST /api/v1/verification/mv` & `GET /api/v1/verification/records` — Compute IPMVP Ridge counterfactual M&V savings (`predicted` / `estimated` / `simulated` vs. `verified_metered`).
- `GET /api/v1/digital-twin/snapshot?mode=live|replay&playback_offset_hours=0` — Conceptual 3D scene snapshot & equipment dependency list.
- `POST /api/v1/reports/generate` — Export any of the 12 domain reports in `pdf`, `csv`, or `html`.
- `GET /api/v1/research/suite` (`Administrator`, `Researcher`, `Energy Operator`) — Run isolated TFT, GNN, REINFORCE RL vs. MILP, Federated Learning FedAvg, and LoRA dataset preparation (`promoted_to_production=False`).
- `GET /api/v1/health`, `GET /api/v1/audit-logs`, `POST /api/v1/safety/emergency-stop`, `POST /api/v1/system/backup`, `GET /api/v1/system/hardware`.
