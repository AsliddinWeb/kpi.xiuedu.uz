"""Universitet kengashi uchun QR kodli PDF hisobotlar."""

import secrets
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CONFIG_ROLES, MONITOR_ROLES, require_role
from app.core.i18n import get_locale, t
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.company_settings import CompanySettings
from app.models.council_report import COMPLETED, PENDING, CouncilReport
from app.models.department import Department, DepartmentType
from app.models.user import User
from app.schemas.council_report import CouncilReportCreate, CouncilReportOut, CouncilReportVerifyOut
from app.services.audit import log_action
from app.services.council_report import _scope_lines
from app.tasks.council_report import REPORTS_DIR, generate_council_report, verify_url

router = APIRouter(prefix="/reports/council", tags=["reports"])
public_router = APIRouter(prefix="/public/reports", tags=["public"])

DEFAULT_TITLE = "KPI natijalari bo'yicha hisobot"
ROLE_LABELS = {
    "super_admin": "Tizim administratori", "admin": "Administrator", "quality_control": "Ta'lim sifati bo'limi",
    "rector": "Rektor", "prorektor_birinchi": "Birinchi prorektor", "prorektor_oquv": "O'quv ishlari bo'yicha prorektor",
    "prorektor_xalqaro": "Xalqaro hamkorlik bo'yicha prorektor",
}


def _out(db: Session, report: CouncilReport) -> CouncilReportOut:
    author = db.get(User, report.created_by_id)
    return CouncilReportOut(
        id=report.id, number=report.number, status=report.status, period=report.period, title=report.title,
        filters=report.filters, summary=report.summary or {}, created_at=report.created_at, completed_at=report.completed_at,
        created_by=author.full_name if author else None, created_by_id=report.created_by_id, pages=report.pages, size_bytes=report.size_bytes,
        sha256=report.sha256, verify_url=verify_url(report.token), error=report.error,
    )


def _get(db: Session, report_id: int, request: Request) -> CouncilReport:
    report = db.get(CouncilReport, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("report_not_found", get_locale(request)))
    return report


@router.post("", response_model=CouncilReportOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/hour")
def create_report(
    payload: CouncilReportCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> CouncilReportOut:
    for key, faculty in (("faculty_id", True), ("department_id", False)):
        value = getattr(payload, key)
        department = db.get(Department, value) if value else None
        if value and (department is None or (faculty and department.department_type != DepartmentType.faculty)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("report_bad_department", get_locale(request)))

    filters = payload.model_dump(mode="json")
    title = (payload.title or "").strip() or DEFAULT_TITLE
    filters["note"] = (payload.note or "").strip() or None
    report = CouncilReport(
        token=secrets.token_urlsafe(24), created_by_id=current_user.id, status=PENDING, period=payload.period,
        title=title, filters=filters, summary={},
    )
    db.add(report)
    db.flush()
    report.number = f"KPI-{datetime.now().year}-{report.id:04d}"
    log_action(db, current_user.id, "create_council_report", "council_report", report.id)
    db.commit()
    db.refresh(report)
    generate_council_report.delay(report.id)
    return _out(db, report)


@router.get("", response_model=list[CouncilReportOut])
def list_reports(
    db: Session = Depends(get_db), current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> list[CouncilReportOut]:
    reports = db.scalars(select(CouncilReport).order_by(CouncilReport.id.desc()).limit(100)).all()
    return [_out(db, r) for r in reports]


@router.get("/{report_id}", response_model=CouncilReportOut)
def get_report(
    report_id: int, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> CouncilReportOut:
    return _out(db, _get(db, report_id, request))


@router.get("/{report_id}/download")
def download_report(
    report_id: int, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> FileResponse:
    report = _get(db, report_id, request)
    path = Path(report.file_path) if report.file_path else None
    if report.status != COMPLETED or path is None or not path.resolve().is_relative_to(REPORTS_DIR) or not path.is_file():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("report_not_ready", get_locale(request)))
    log_action(db, current_user.id, "download_council_report", "council_report", report.id)
    db.commit()
    return FileResponse(path=path, filename=f"{report.number}.pdf", media_type="application/pdf")


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: int, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> Response:
    report = _get(db, report_id, request)
    if report.created_by_id != current_user.id and current_user.role not in CONFIG_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", get_locale(request)))
    if report.file_path:
        path = Path(report.file_path)
        if path.resolve().is_relative_to(REPORTS_DIR):
            path.unlink(missing_ok=True)
    log_action(db, current_user.id, "delete_council_report", "council_report", report.id, {"number": report.number})
    db.delete(report)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@public_router.get("/{token}", response_model=CouncilReportVerifyOut)
@limiter.limit("60/minute")
def verify_report(token: str, request: Request, db: Session = Depends(get_db)) -> CouncilReportVerifyOut:
    """QR kod shu yerga olib keladi. Faqat hisobot haqida umumiy ma'lumot: xodimlar ro'yxati yo'q."""
    report = db.scalar(select(CouncilReport).where(CouncilReport.token == token)) if 20 <= len(token) <= 64 else None
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("report_not_found", get_locale(request)))
    author = db.get(User, report.created_by_id)
    company = db.scalar(select(CompanySettings))
    return CouncilReportVerifyOut(
        number=report.number, status=report.status, title=report.title, period=report.period,
        organization=company.name if company else None, created_at=report.created_at, completed_at=report.completed_at,
        created_by=author.full_name if author else None,
        created_by_role=ROLE_LABELS.get(author.role.value if hasattr(author.role, "value") else author.role) if author else None,
        scope=_scope_lines(db, report.filters), summary=report.summary or {}, pages=report.pages,
        size_bytes=report.size_bytes, sha256=report.sha256,
    )
