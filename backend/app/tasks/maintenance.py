"""Har kungi avtomatik ishlar (celery beat, app/worker.py)."""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.core.config import settings
from app.db.base import SessionLocal
from app.models.user import User
from app.models.user_session import UserSession
from app.services.hemis_rest import try_sync_user
from app.services.teacher import refresh_all_assignments
from app.worker import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="hemis.sync_all")
def sync_all_from_hemis() -> dict:
    if not settings.hemis_api_token:
        logger.warning("HEMIS_API_TOKEN sozlanmagan - kunlik sinxronlash o'tkazib yuborildi")
        return {"synced": 0, "failed": 0}
    synced = failed = 0
    with SessionLocal() as db:
        ids = db.scalars(
            select(User.id).where(User.is_active.is_(True), User.hemis_employee_id_number.is_not(None))
        ).all()
        for user_id in ids:
            if try_sync_user(db, db.get(User, user_id), timeout=20):
                synced += 1
            else:
                failed += 1
            db.commit()  # bitta xodimdagi xato qolganlariga ta'sir qilmasin
    logger.info("HEMIS kunlik sinxronlash: %s ta yangilandi, %s ta xato", synced, failed)
    return {"synced": synced, "failed": failed}


@celery_app.task(name="nizom.refresh_assignments")
def refresh_assignments() -> int:
    with SessionLocal() as db:
        changed = refresh_all_assignments(db)
        db.commit()
    return changed


@celery_app.task(name="auth.purge_sessions")
def purge_sessions() -> int:
    """Muddati 30 kundan oldin tugagan sessiya yozuvlari (kirishlar tarixi audit jurnalida qoladi)."""
    with SessionLocal() as db:
        result = db.execute(
            delete(UserSession).where(UserSession.expires_at < datetime.now(timezone.utc) - timedelta(days=30))
        )
        db.commit()
    return result.rowcount
