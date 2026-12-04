"""System Health, Audit Logs, Emergency Stop, Hardware Info & Backup/Restore Endpoints."""

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import sqlite3
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
import torch

from backend.analytics_store import AnalyticsStore
from backend.config import get_settings
from backend.database import get_db
from backend.db_models import AuditLog, User
from backend.schemas import EmergencyStopRequest
from backend.security import is_emergency_stop_active, record_audit_log, require_roles, set_emergency_stop
from backend.ws_hub import ws_hub

router = APIRouter(tags=["System Health, Safety & Governance"])


@router.get("/health")
def system_health(db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    store = AnalyticsStore()
    return {
        "status": "healthy" if db_ok else "degraded",
        "product": settings.app_name,
        "api_version": settings.api_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database_ok": db_ok,
        "duckdb_parquet_ready": store.synthetic_parquet.exists(),
        "physical_control_enabled": settings.physical_control_enabled,
        "emergency_stop_active": is_emergency_stop_active(db),
        "compute_device": settings.resolved_device(),
        "cuda_available": torch.cuda.is_available(),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "websocket_subscribers": ws_hub.channel_counts(),
    }


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=1000),
    action: Optional[str] = Query(default=None),
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Researcher"])),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.contains(action))
    rows = q.order_by(AuditLog.id.desc()).limit(limit).all()
    return {
        "count": len(rows),
        "logs": [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat(),
                "actor": r.actor,
                "actor_role": r.actor_role,
                "action": r.action,
                "resource": r.resource,
                "status": r.status,
                "details": json.loads(r.details_json or "{}"),
            }
            for r in rows
        ],
    }


@router.post("/safety/emergency-stop")
async def trigger_emergency_stop(
    payload: EmergencyStopRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator"])),
    db: Session = Depends(get_db),
):
    state = set_emergency_stop(db, active=payload.active, actor=user.username, role=user.role, reason=payload.reason)
    await ws_hub.broadcast("agent", "emergency_stop", {"active": state, "by": user.username, "reason": payload.reason})
    return {"emergency_stop_active": state, "triggered_by": user.username, "reason": payload.reason}


@router.post("/system/backup")
def create_backup(
    user: User = Depends(require_roles(["Administrator"])),
    db: Session = Depends(get_db),
):
    database_url = make_url(get_settings().database_url)
    if database_url.get_backend_name() != "sqlite":
        raise HTTPException(status_code=400, detail="File backup endpoint applies to local SQLite DB; use pg_dump for PostgreSQL.")
    if not database_url.database or database_url.database == ":memory:":
        raise HTTPException(status_code=400, detail="File backup requires a file-backed SQLite database.")
    db_path = Path(database_url.database).resolve()
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    dest = backup_dir / f"campus_nexus_{ts}.db"
    partial = dest.with_suffix(".db.partial")
    try:
        with closing(sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(partial)) as target:
                source.backup(target)
        partial.replace(dest)
    except (OSError, sqlite3.Error):
        partial.unlink(missing_ok=True)
        raise
    record_audit_log(db, actor=user.username, actor_role=user.role, action="system_backup", resource=dest.name)
    return {"backup_file": str(dest), "size_bytes": dest.stat().st_size}


@router.get("/system/hardware")
def hardware_profile():
    settings = get_settings()
    return {
        "os": platform.platform(),
        "python_version": platform.python_version(),
        "device_mode": settings.device_mode,
        "resolved_device": settings.resolved_device(),
        "cuda_available": torch.cuda.is_available(),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU-only mode",
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
    }
