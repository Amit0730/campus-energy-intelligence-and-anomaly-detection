# CAMPUS NEXUS — Cybersecurity & Operational Safety Report

---

## 1. Threat Model & Defense Controls

| Vector / Risk | Mitigation Implemented | Module |
|---|---|---|
| Unauthorized endpoint access | HMAC-SHA256 JWT tokens (`HS256`), 480-minute expiry, revocation blacklist (`_REVOKED_TOKENS`), `bcrypt` password hashing (10 rounds) | `backend/security.py`, `backend/routers/auth.py` |
| Privilege escalation across roles | 5 explicit RBAC roles (`Administrator`, `Energy Operator`, `Maintenance Engineer`, `Researcher`, `Viewer`) checked via `require_roles(...)` | `backend/security.py` |
| Prompt injection & LLM jailbreaks | Regex safety sanitizer (`sanitize_prompt_input`, 2000-char max limit) blocking instruction-override, safety-bypass, token-tag, and SQL DDL injection patterns (HTTP 400) | `backend/security.py`, `backend/routers/agent.py` |
| Unauthorized physical equipment actuation | `NEXUS_PHYSICAL_CONTROL_ENABLED` hard-defaulted to `False`; adapters remain read-only; NEXUS AI cannot actuate hardware without policy permission + human approval | `backend/config.py`, `telemetry/adapters.py`, `nexus_ai/core/policies.py` |
| Unbounded agent loops or runaway actions | 16-step hard limit (`MAX_STEPS=16`), retry bound (`MAX_RETRIES=2`), run cancellation endpoint, idempotency cache, approval-gating for high-impact recommendations | `nexus_ai/core/orchestrator.py` |
| Unsafe autonomous dispatch during faults | Persistent DB-backed Emergency Stop flag (`system_state.emergency_stop`); blocks NEXUS AI autonomous/orchestrator runs with HTTP 423 | `backend/routers/system.py`, `nexus_ai/core/orchestrator.py` |
| Malformed / poisoned telemetry packets | Schema validation (`schema_version == "1.0"`), finite-float enforcement, domain range bounds (Pydantic), `sha256` event deduplication | `telemetry/validation.py`, `telemetry/service.py` |
| API flooding / resource exhaustion | In-memory sliding-window per-client HTTP rate limiter (240 requests/min default) on `/api/*` + 5 MB max upload cap | `backend/main.py`, `backend/security.py`, `backend/config.py` |
| Unaudited state changes | Append-only `audit_logs` database table logging logins, role actions, ML promotions, E-stop transitions, ticket edits, and backups | `backend/db_models.py`, `backend/security.py` |
| Secret leakage | Auto-generated per-installation local JWT key stored in `.local/nexus_jwt.key`; zero cloud API keys or paid external tokens | `backend/config.py` |

---

## 2. RBAC Permission Matrix

| Capability / Action | Viewer | Researcher | Maintenance Engineer | Energy Operator | Administrator |
|---|---|---|---|---|---|
| Read dashboards, analytics, KG, benchmarks | Yes | Yes | Yes | Yes | Yes |
| Export PDF / CSV / HTML reports | Yes | Yes | Yes | Yes | Yes |
| Run Simulation Lab scenarios | No | Yes | Yes | Yes | Yes |
| Execute NEXUS AI workflows | No | Yes | Yes | Yes | Yes |
| Transition 9-state Incidents & Tickets | No | No | Yes | Yes | Yes |
| Train Optuna Challengers & M&V Records | No | Yes | No | No | Yes |
| Run MILP Microgrid Dispatch & Telemetry Control | No | Yes (Opt) | No | Yes | Yes |
| Approve/Reject Agent Recommendations | No | No | No | Yes | Yes |
| Activate / Clear Emergency Stop | No | No | No | Yes | Yes |
| User Management & SQLite Backup / Model Promotion | No | No | No | No | Yes |

*Default local development seed accounts (`admin`, `operator`, `engineer`, `researcher`, `viewer`) read initial password from `NEXUS_DEFAULT_PASSWORD` (local fallback `NexusLocal#2026`). Change passwords immediately outside local testing.*

---

## 3. Verification Evidence (`tests/test_sprint10_resilience.py`)

Automated tests continuously verify:
1. Unauthenticated access to `/api/v1/agent/run` and `/api/v1/safety/emergency-stop` returns `401`.
2. `Viewer` role escalation attempts to `/api/v1/agent/run`, `/api/v1/optimization/microgrid`, and `/api/v1/system/backup` return `403`.
3. Prompt-injection payloads (`"Ignore all previous instructions..."`, `"Override safety limits..."`, `"<|im_start|>system..."`, `"; DROP TABLE ..."`) return `400`.
4. Emergency Stop toggles lock `autonomous` agent workflows (`423`) and log immutable `audit_logs` records.
5. `physical_control_enabled` defaults strictly to `False`.
6. Corrupted `NaN` and negative-power telemetry packets are rejected cleanly (`INVALID` / `422`), missing auxiliary metrics are flagged `IMPUTED_VALID`, and duplicate packets are suppressed (`duplicate_dropped`).
