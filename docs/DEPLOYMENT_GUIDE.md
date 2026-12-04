# CAMPUS NEXUS — Local Deployment & Operations Guide (Windows CPU & RTX 4070 CUDA)

---

## 1. Prerequisites (Free & Open-Source Only)

- **OS:** Windows 10/11 (or Linux/macOS with Python 3.11+)
- **Python:** 3.11 inside `.venv` (`uv` recommended)
- **Node.js:** v18+ / v20+ with `npm`
- **Optional Local Services:**
  - Ollama (`ollama pull qwen3:4b` or `qwen3:8b`, `ollama pull nomic-embed-text`) OR `llama.cpp` server (`http://127.0.0.1:8080`). Core CAMPUS NEXUS operates deterministically even when no LLM daemon is running.
  - Docker Desktop + `infrastructure/docker-compose.yml` for PostgreSQL 16, Eclipse Mosquitto 2.0, Grafana OSS, and containerized Ollama. (Default mode requires **zero containers**, using SQLite WAL + DuckDB + embedded pure-Python MQTT broker.)

---

## 2. Environment Setup

### Backend & ML Python Environment (CPU Baseline)
```powershell
# Using already-provisioned root .venv (Python 3.11)
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Optional NVIDIA RTX 4070 / CUDA Acceleration
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_gpu.ps1
# Sets CUDA PyTorch wheel from https://download.pytorch.org/whl/cu124
```
Backend auto-detects `cuda` vs `cpu` via `NexusSettings.resolved_device()` (`backend/config.py`) and reports status at `/api/v1/system/hardware`.

### Frontend Setup & Production Build
```powershell
Set-Location frontend
npm install
npm run build
```

---

## 3. Running the Application

### Option A — Single-Command Windows Launcher
```powershell
# Start FastAPI (:8000) + Next.js (:3000)
powershell -ExecutionPolicy Bypass -File scripts\start_campus_nexus.ps1

# Also launch preserved Streamlit academic console (:8501)
powershell -ExecutionPolicy Bypass -File scripts\start_campus_nexus.ps1 -WithStreamlit

# Use built production Next.js frontend ('npm run start')
powershell -ExecutionPolicy Bypass -File scripts\start_campus_nexus.ps1 -ProductionFrontend
```

### Option B — Manual Split Terminals
```powershell
# Terminal 1: FastAPI Backend + MQTT + Virtual Telemetry Workers
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Next.js Command Center
Set-Location frontend; npm run dev
```

### Option C — Preserved Academic UIs (`GitHub_WebApp/`)
```powershell
Set-Location GitHub_WebApp
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
```

---

## 4. Verification & Testing

```powershell
# Full Root CAMPUS NEXUS QA + Resilience + Playwright E2E Suite
.\.venv\Scripts\python.exe -m pytest tests -v

# Preserved GitHub_WebApp Academic Test Suite
.\GitHub_WebApp\.venv\Scripts\python.exe -m pytest GitHub_WebApp\tests -v

# Next.js Production Build + TypeScript/ESLint Check
Set-Location frontend; npm run build
```

### Retraining Versioned ML Bundle (`model_registry/nexus_v2/`)
```powershell
.\.venv\Scripts\python.exe scripts\train_nexus_models.py
```

---

## 5. Seeded Local RBAC Credentials

Override default seed password by setting `NEXUS_DEFAULT_PASSWORD` before first launch:
- `admin` (`Administrator`)
- `operator` (`Energy Operator`)
- `engineer` (`Maintenance Engineer`)
- `researcher` (`Researcher`)
- `viewer` (`Viewer`)
*(Local dev fallback when `NEXUS_DEFAULT_PASSWORD` is unset: `NexusLocal#2026`)*

## 6. Hosted FastAPI Backend for Vercel

Build from the repository root with the populated `GitHub_WebApp` checkout that contains the BDG2, billing, and day-ahead artifacts. The pinned legacy submodule commit alone lacks some of those artifacts. The container build copies the serving datasets and model bundle, and excludes local databases, backups, credentials, and logs.

```text
docker build -f infrastructure/Dockerfile.backend -t campus-nexus-backend .
docker volume create campus-nexus-state
docker run -p 127.0.0.1:8000:8000 --env-file .env.hosted --mount type=volume,source=campus-nexus-state,target=/state campus-nexus-backend
```

Set `NEXUS_JWT_SECRET` and `NEXUS_DEFAULT_PASSWORD` as runtime secrets in your host or in a private, untracked `.env.hosted` for the command above. Set `NEXUS_CORS_ORIGINS` to the Vercel production origin, for example `https://frontend-two-ochre-24.vercel.app`. First boot creates the administrator in the mounted database. Later boots use that existing account. Mount writable persistent storage at `/state` and run a single replica. Start with 2 GiB RAM and benchmark the operations you intend to run. The hosted defaults use simulated telemetry, disable physical control, and use the deterministic assistant backend.

Put a TLS-capable reverse proxy or HTTPS tunnel in front of the container, with WebSocket upgrades enabled. Verify that `/api/v1/health` serves the Campus Nexus health JSON and `/ws/telemetry` returns a pong for a ping. Set `NEXT_PUBLIC_API_URL` on the Vercel project to the backend HTTPS origin, with no path, then build and deploy the frontend so both its API rewrite and its WebSocket URL target that origin.
