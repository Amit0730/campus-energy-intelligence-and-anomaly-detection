# CAMPUS NEXUS + NEXUS AI — System Architecture

**Product:** CAMPUS NEXUS  
**Autonomous Agent:** NEXUS AI  
**Preserved Academic Baseline:** Campus Energy Consumption Intelligence & Anomaly Detection (`GitHub_WebApp/`)  
**Authors (Preserved Academic Credits):** Amit Kumar Singh & Atharva Rotake  

---

## 1. Philosophy & Architectural Paradigm

```
Observe -> Understand -> Predict -> Diagnose -> Simulate -> Optimize -> Approve -> Execute -> Verify -> Learn
```

CAMPUS NEXUS is structured as a **local-first modular monolith** with independent asynchronous workers, versioned REST APIs, real-time WebSocket channels, MQTT pub/sub telemetry, DuckDB + Parquet analytical storage, SQLite WAL (or PostgreSQL) operational persistence, an 8-model ML suite, OR-Tools MILP optimization, a NetworkX Energy Knowledge Graph, and a Next.js + Three.js interactive UI — while leaving the original Streamlit UI (`GitHub_WebApp/app.py`) and enrichment console (`GitHub_WebApp/energy_console/`) intact.

---

## 2. Layered System Architecture

### Layer 1 — Presentation & Interactive Clients
- **Primary Web Command Center (`frontend/`, Next.js 15 App Router, TypeScript, Tailwind CSS):**
  - 20 routed modules under `frontend/app/`: `/`, `/assistant`, `/digital-twin`, `/monitoring`, `/incidents`, `/forecasting`, `/anomalies`, `/maintenance`, `/solar`, `/knowledge-graph`, `/microgrid`, `/optimization`, `/simulation`, `/sustainability`, `/finance`, `/mlops`, `/data-quality`, `/reports`, `/system-health`, `/settings`.
  - Interactive **3D Conceptual Digital Twin** (`frontend/components/CampusTwin3D.tsx`) built with Three.js and `@react-three/fiber` (`ssr: false`), displaying per-building 3D massing, rooftop PV arrays, heatmaps, active alert beacons, power flow pulses, and conceptual spatial disclaimer (`is_conceptual_twin=True`).
  - **PWA Support:** Service worker (`frontend/public/sw.js`), Web Manifest (`frontend/public/manifest.json`), desktop sidebar + mobile slide-over drawer (`AppShell.tsx`).
- **Preserved Academic Benchmark UI (`GitHub_WebApp/`):**
  - Standalone Streamlit application (`GitHub_WebApp/app.py`) and day-ahead FastAPI sub-console (`GitHub_WebApp/energy_console/server.py`) kept separated for academic reproducibility.

### Layer 2 — Modular FastAPI Backend (`backend/`)
- Entrypoint: `backend/main.py` (`create_app()`, `app`), lifespan manages database seeding (`backend/seed.py`), DuckDB/Parquet materialization (`backend/analytics_store.py`), and background telemetry service startup (`telemetry.service.telemetry_service`).
- WebSocket channels (`/ws/{channel}`): `telemetry`, `incidents`, `agent`, `optimization` managed by `backend/ws_hub.py`.
- 14 versioned REST routers under `/api/v1` (`auth`, `buildings`, `analytics`, `telemetry`, `agent`, `knowledge_graph`, `ml`, `mlops`, `incidents`, `optimization`, `digital_twin`, `reports`, `research`, `system`).

### Layer 3 — Real-Time Telemetry & Protocol Adapters (`telemetry/`)
- **Virtual Meters (`telemetry/virtual_meters.py`):** Emits synchronized telemetry across all 8 campus buildings in either `simulated_iot` or `replay_historical` mode, with controllable speed and fault injection (`hvac_runaway`, `phase_sag`, `lighting_creep`).
- **MQTT Broker & Pub/Sub (`telemetry/mqtt_broker.py`, `telemetry/service.py`):** Local embedded asyncio MQTT 3.1.1 broker (`127.0.0.1:1883`) + `paho-mqtt` client fallback (or external Eclipse Mosquitto via `infrastructure/docker-compose.yml`).
- **Validation & Deduplication (`telemetry/validation.py`):** Normalizes timestamps to UTC ISO-8601, enforces schema version `1.0`, imputes missing non-critical fields (`IMPUTED_VALID`), rejects corrupted NaN/out-of-bounds readings (`INVALID`), and computes deterministic `sha256` `event_id` deduplication keys.
- **Read-Only Industrial Adapters (`telemetry/adapters.py`):** Schema adapters for `mqtt`, `modbus_tcp`, `bacnet_ip`, and `smart_meter_rest`; physical write operations remain locked when `NEXUS_PHYSICAL_CONTROL_ENABLED=False`.

### Layer 4 — NEXUS AI Multi-Agent Intelligence & Knowledge Graph (`nexus_ai/`)
- **16-Step Bounded Orchestrator (`nexus_ai/core/orchestrator.py`):** Executes bounded cycle (`MAX_STEPS = 16`, `MAX_RETRIES = 2`), idempotency tracking, explicit abort/cancel checks, and Emergency Stop gating across 7 modes (`observer`, `investigation`, `prediction`, `simulation`, `optimization`, `autonomous`, `learning`).
- **9 Schema-Driven Specialized Agents (`nexus_ai/agents/specialized.py`):** Forecast, Anomaly, Diagnostic, Maintenance, Optimization, Sustainability, Finance, Audit, and Safety agents exchanging typed Pydantic findings (not uncontrolled free-form multi-LLM chats).
- **Shared Local LLM Client & FAISS RAG (`nexus_ai/core/llm_client.py`, `nexus_ai/core/rag.py`):** Supports local `Ollama` (`qwen3:4b`/`qwen3:8b`) or `llama.cpp` server with FAISS `IndexFlatIP` retrieval over local campus knowledge docs. When the local LLM daemon is unreachable, the core system switches cleanly to deterministic evidence synthesis (`llm_used=False`).
- **Energy Knowledge Graph (`nexus_ai/knowledge/graph.py`):** Directed NetworkX dependency graph linking grid substations, building meters, chillers, AHUs, lighting panels, PV arrays, BESS/EV assets, tariffs, and historical incidents.
- **Allowlisted Tool Registry (`nexus_ai/tools/registry.py`) & Policy Engine (`nexus_ai/core/policies.py`):** Enforces approval gates, E-stop lockouts, and physical actuation lockouts.

### Layer 5 — ML Intelligence, Optimization, Simulation & Research (`ml_engine/`, `optimization/`, `simulation/`, `research/`)
- **8 Specialized ML Engines (`ml_engine/`):** Day-ahead Causal Forecaster + CQR (`forecasting/forecaster.py`), Honest BDG2 Protocol (`forecasting/bdg2_honest.py`), Sentinel Fault Detector (`anomaly/sentinel.py`), Multiclass Diagnostic + SHAP (`diagnosis/diagnostic.py`), Equipment Health Slope/CUSUM (`maintenance/health.py`), Physical+ML Solar (`solar/solar_model.py`), Multi-Factor Risk Scorer (`risk/risk_model.py`), and Adaptive PSI/KS + Optuna + MLflow MLOps (`adaptive/drift_mlops.py`).
- **OR-Tools CBC MILP Optimizer (`optimization/solver.py`):** Minimizes energy cost, peak kW, and carbon across a 6–168h horizon under explicit battery SoC bounds, C-rate limits, transformer kW limits, EV charging loads, and flexible shift bounds, returning independent constraint-verification checks and honest `Infeasible` reporting on conflicting limits.
- **14-Scenario Simulation Laboratory (`simulation/laboratory.py`):** Seed-reproducible stress scenarios comparing baseline vs. unoptimized fault consequences vs. MILP+AI recovery.
- **IPMVP Counterfactual M&V (`nexus_ai/verification/mv_engine.py`):** Strictly separates `predicted`, `estimated`, `simulated`, and `verified_metered` savings categories.
- **Isolated Research Lab (`research/experiments.py`, `research/lora_finetune.py`):** Temporal Fusion Net (TFT), Spatial-Temporal GNN, REINFORCE RL vs. MILP comparison, 3-campus FedAvg simulation, and Qwen3 LoRA JSONL instruction builder — strictly isolated (`promoted_to_production=False`).

### Layer 6 — Persistence & Analytical Storage
- **SQLite WAL / PostgreSQL (`backend/db_models.py`):** 13 operational ORM tables: `users`, `buildings`, `equipment`, `telemetry_live`, `incidents`, `maintenance_tickets`, `agent_runs`, `audit_logs`, `model_registry`, `optimization_schedules`, `simulation_experiments`, `savings_verifications`, `system_state`.
- **DuckDB + Parquet (`backend/analytics_store.py`):** Columnar caching in `data/nexus/parquet/` powering sub-second analytical queries over the 140,352-row synthetic dataset and 139,814-row BDG2 Fox dataset.
- **MLflow & Model Registry (`mlruns/mlflow.db`, `model_registry/nexus_v2/`):** SQLite-backed MLflow tracking store and versioned artifact bundles completely separated from `GitHub_WebApp/saved_models/`.

---

## 3. Data Lineage & Provenance Rules

| Dataset / Stream | Label Exposed in API & UI | Origin |
|---|---|---|
| 8-Building Campus Dataset (`140,352` rows) | `Historical Synthetic Campus (2024-2025)` | Deterministic synthetic physics/tariff generator |
| BDG2 Fox + Bobcat Solar (`139,814` rows) | `Historical Real BDG2 (2016-2017)` | ASHRAE / Building Data Genome Project 2 (`doi:10.1038/s41597-020-00712-x`) |
| Live Virtual Meters | `simulated_iot` / `replay_historical` | Local MQTT virtual meter stream (`telemetry/virtual_meters.py`) |
| Simulation & MILP Savings | `simulated` (`is_real_world_verified_savings: False`) | Counterfactual MILP / stress-test simulations (never billed as real savings) |
