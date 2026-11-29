"""Automated Downloadable Reports Endpoint (/api/v1/reports)."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.db_models import User
from backend.schemas import ReportGenerateRequest
from backend.security import record_audit_log, require_roles
from reports.generator import generate_report_bytes

router = APIRouter(prefix="/reports", tags=["Automated Reporting"])


@router.post("/generate")
def generate_report(
    payload: ReportGenerateRequest,
    user: User = Depends(require_roles(["Administrator", "Energy Operator", "Maintenance Engineer", "Researcher", "Viewer"])),
    db: Session = Depends(get_db),
):
    content, media_type, filename = generate_report_bytes(
        db=db,
        report_type=payload.report_type,
        fmt=payload.format,
        building_id=payload.building_id,
    )
    record_audit_log(db, actor=user.username, actor_role=user.role, action="report_generate", resource=filename)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
