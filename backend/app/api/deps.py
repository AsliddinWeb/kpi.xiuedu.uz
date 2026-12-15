from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.i18n import get_locale, t
from app.core.security import decode_token
from app.db.session import get_db
from app.models.category_responsible import CategoryResponsible
from app.models.user import User, UserRole
from app.models.user_session import UserSession
from app.nizom.definition import LEADER_SLOTS, REVIEWABLE_CATEGORY_CODES
from app.services import sessions
from app.services.duties import has_duty, needs_direction

CONFIG_ROLES = ("super_admin", "admin")
"""Tizimni sozlaydi va aktlarni hal qiladi, lekin xulosa bermaydi va ball qo'ymaydi."""

RECTOR_ROLES = ("rector", "prorektor_birinchi", "prorektor_oquv", "prorektor_xalqaro")
"""Nizom 25-band: rektor va 3 prorektor - kuzatadi va yil yakunida tavsiya bali beradi."""

QUALITY_ROLE = "quality_control"
"""Ta'lim sifatini nazorat qilish bo'limi: xulosa berilgan ishlarga ball qo'yadi."""

OVERSIGHT_ROLES = CONFIG_ROLES + RECTOR_ROLES
MONITOR_ROLES = OVERSIGHT_ROLES + (QUALITY_ROLE,)

# Majburiy qadam (parol almashtirish, 2FA yoqish) bajarilmaguncha faqat shu yo'llar ochiq.
_SETUP_PATHS = ("/api/v1/auth/", "/api/v1/users/me")
_TOUCH_INTERVAL = timedelta(seconds=60)


def requires_totp_setup(user: User) -> bool:
    return settings.admin_2fa_required and user.role in CONFIG_ROLES and not user.totp_enabled


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    locale = get_locale(request)

    def deny(key: str) -> HTTPException:
        return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=t(key, locale))

    token = request.cookies.get(sessions.ACCESS_COOKIE)
    if not token:
        raise deny("not_authenticated")
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        raise deny("invalid_token")
    if payload.get("type") != "access":
        raise deny("invalid_token_type")

    session = db.get(UserSession, payload.get("sid") or "")
    if not sessions.is_live(session) or str(session.user_id) != payload["sub"]:
        raise deny("invalid_token")
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise deny("user_not_found_or_inactive")

    now = datetime.now(timezone.utc)
    if now - sessions.utc(session.last_seen_at) > _TOUCH_INTERVAL:
        session.last_seen_at = now
        db.commit()
    request.state.session_id = session.id

    if not request.url.path.startswith(_SETUP_PATHS):
        if user.must_change_password:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("password_change_required", locale))
        if requires_totp_setup(user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("totp_setup_required", locale))
    return user


def require_role(*roles: str):
    def dependency(request: Request, current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", get_locale(request))
            )
        return current_user

    return dependency


def can_manage_employee(current_user: User, target_user: User) -> bool:
    """Admin - barchani, rahbar (kafedra mudiri) - faqat o'z xodimlarini."""
    if current_user.role in CONFIG_ROLES:
        return True
    return current_user.role == UserRole.manager and target_user.manager_id == current_user.id


def review_categories(db: Session, user: User) -> list[str]:
    """Foydalanuvchi mas'ul etib biriktirilgan yo'nalish kodlari. Rolga bog'liq emas."""
    codes = set(db.scalars(select(CategoryResponsible.category_code).where(CategoryResponsible.user_id == user.id)).all())
    return [code for code in REVIEWABLE_CATEGORY_CODES if code in codes]


def capabilities_of(db: Session, user: User) -> dict:
    """Interfeys menyusi shu huquqlardan yig'iladi: bitta odam bir necha vazifani bajarishi mumkin."""
    role = user.role.value
    return {
        "can_teach": user.is_teacher and user.kpi_template_id is not None,
        "review_categories": review_categories(db, user),
        "can_score": role == QUALITY_ROLE,
        "recommend_slot": role if role in LEADER_SLOTS else None,
        "is_admin": role in CONFIG_ROLES,
        "can_monitor": role in MONITOR_ROLES,
        # Yo'nalish bo'limi boshlig'ining o'qituvchilari yo'q - unga jamoa menyusi ham kerak emas.
        "has_team": role == "manager" and db.scalar(
            select(User.id).where(User.manager_id == user.id, User.is_active.is_(True)).limit(1)
        ) is not None,
        "must_change_password": user.must_change_password,
        "must_setup_totp": requires_totp_setup(user),
        "needs_direction": needs_direction(user),
        "has_duty": has_duty(db, user),
    }
