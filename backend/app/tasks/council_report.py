"""Kengash hisobotini fonda PDF ga aylantirish (WeasyPrint)."""

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings
from app.db.base import SessionLocal
from app.models.council_report import COMPLETED, FAILED, CouncilReport
from app.services.council_report import collect, public_summary, render_html, render_pdf
from app.worker import celery_app

logger = logging.getLogger(__name__)

REPORTS_DIR = Path("/data/exports/reports")


def verify_url(token: str) -> str:
    return f"{settings.frontend_base_url.rstrip('/')}/verify/{token}"


def build(db, report: CouncilReport) -> None:
    """Ma'lumotni yig'adi, PDF yasaydi va yozuvni yakunlaydi (testlar ham shuni chaqiradi)."""
    data = collect(db, report.filters)
    report.summary = public_summary(data)
    pdf, pages = render_pdf(render_html(db, report, data, verify_url(report.token)))
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / f"{report.number}.pdf"
    path.write_bytes(pdf)
    report.file_path = str(path)
    report.sha256 = hashlib.sha256(pdf).hexdigest()
    report.size_bytes = len(pdf)
    report.pages = pages
    report.status = COMPLETED
    report.error = None
    report.completed_at = datetime.now(timezone.utc)


@celery_app.task(name="reports.council")
def generate_council_report(report_id: int) -> None:
    with SessionLocal() as db:
        report = db.get(CouncilReport, report_id)
        if report is None:
            return
        try:
            build(db, report)
            db.commit()
        except Exception:
            logger.exception("Kengash hisoboti #%s yaratilmadi", report_id)
            db.rollback()
            report = db.get(CouncilReport, report_id)
            if report is not None:
                report.status = FAILED
                report.error = "PDF yaratishda xatolik"
                db.commit()
