import secrets
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models.user import AuthProvider, User, UserRole
from app.services import sessions
from app.services.teacher import person_name

# Field set requested from HEMIS's OAuth resource-owner endpoint
# (oauth/api/user) - matches the "employee" scope shown in HEMIS's own
# reference integration (github.com/homidjonov/hemis-oauth).
HEMIS_PROFILE_FIELDS = (
    "id,uuid,employee_id_number,type,roles,name,login,email,picture,"
    "firstname,surname,patronymic,birth_date,university_id,phone"
)


class HemisOAuthError(Exception):
    """Raised when the HEMIS authorize/token exchange or profile fetch fails."""


class HemisAccessDenied(Exception):
    """HEMIS hisobi haqiqiy, lekin bu tizimga kirishga haqli emas."""


def build_authorize_url(state: str) -> str:
    params = {
        "client_id": settings.hemis_client_id,
        "redirect_uri": settings.hemis_redirect_uri,
        "response_type": "code",
        "state": state,
    }
    return f"{settings.hemis_base_url}/oauth/authorize?{urlencode(params)}"


def exchange_code_for_token(code: str) -> str:
    """POST the authorization code to HEMIS's token endpoint, return the access token."""
    response = httpx.post(
        f"{settings.hemis_base_url}/oauth/access-token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "client_id": settings.hemis_client_id,
            "client_secret": settings.hemis_client_secret,
            "redirect_uri": settings.hemis_redirect_uri,
        },
        headers={"Accept": "application/json"},
        timeout=15,
    )
    if response.status_code != 200:
        raise HemisOAuthError(f"token exchange failed: {response.status_code}")
    body = response.json()
    access_token = body.get("access_token")
    if not access_token:
        raise HemisOAuthError("token exchange response missing access_token")
    return access_token


def fetch_hemis_profile(access_token: str) -> dict[str, Any]:
    response = httpx.get(
        f"{settings.hemis_base_url}/oauth/api/user",
        params={"fields": HEMIS_PROFILE_FIELDS},
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        timeout=15,
    )
    if response.status_code != 200:
        raise HemisOAuthError(f"profile fetch failed: {response.status_code}")
    body = response.json()
    # HEMIS's data endpoints commonly wrap the payload as {"success": true, "data": {...}}.
    return body.get("data", body) if isinstance(body, dict) else body


def _parse_birth_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc).date()
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except (ValueError, TypeError, OSError):
        return None


def _display_name(profile: dict[str, Any]) -> str:
    name = profile.get("name")
    if name:
        return person_name(str(name))
    parts = [profile.get("surname"), profile.get("firstname"), profile.get("patronymic")]
    joined = " ".join(str(p) for p in parts if p)
    return person_name(joined) or str(profile.get("login") or profile.get("email") or "HEMIS foydalanuvchisi")


# HEMIS hisobi email orqali bog'lanishi mumkin bo'lgan rollar. Boshqaruv rollari faqat
# HEMIS tomonidan beriladigan xodim ID raqami bo'yicha bog'lanadi - aks holda HEMIS'da
# emailini o'zgartirgan odam rahbar hisobini egallab olishi mumkin edi.
EMAIL_LINKABLE_ROLES = (UserRole.employee,)


def find_or_create_user(db: Session, profile: dict[str, Any]) -> User:
    """HEMIS profilini lokal foydalanuvchiga bog'laydi (uuid -> xodim ID -> email) yoki yangi
    hisob yaratadi. Lavozim, kafedra, daraja, jadval va rol keyingi qadamda xodimlar ro'yxatidan olinadi
    (services/hemis_rest.py, services/duties.py): bu profildagi ma'lumotga rol bermaymiz."""
    if str(profile.get("type") or "employee").lower() == "student":
        raise HemisAccessDenied("student")

    hemis_uuid = str(profile.get("uuid") or "") or None
    employee_number = str(profile.get("employee_id_number") or "") or None
    email = (profile.get("email") or "").strip().lower() or None
    if not hemis_uuid and not employee_number:
        raise HemisAccessDenied("no_identifier")

    user = None
    if hemis_uuid:
        user = db.scalar(select(User).where(User.hemis_uuid == hemis_uuid))
    if user is None and employee_number:
        user = db.scalar(
            select(User).where(User.hemis_employee_id_number == employee_number, User.hemis_uuid.is_(None))
        )
    email_owner = db.scalar(select(User).where(User.email == email)) if email else None
    if user is None and email_owner is not None:
        if email_owner.hemis_uuid is not None or email_owner.role not in EMAIL_LINKABLE_ROLES:
            raise HemisAccessDenied("email_taken")
        user = email_owner

    if user is None:
        user = User(
            email=email or f"hemis-{hemis_uuid or employee_number}@hemis.local",
            password_hash=hash_password(secrets.token_urlsafe(32)),
            full_name=_display_name(profile),
            role=UserRole.employee,
        )
        db.add(user)

    if user.auth_provider != AuthProvider.hemis and user.role not in (UserRole.super_admin, UserRole.admin):
        # Hisobni ochgan administrator bilgan parol endi ishlamaydi: shaxsni faqat HEMIS tasdiqlaydi.
        user.password_hash = hash_password(secrets.token_urlsafe(32))
        user.must_change_password = False
        if user.id:
            sessions.revoke_all(db, user.id)
    user.auth_provider = AuthProvider.hemis
    user.hemis_uuid = hemis_uuid or user.hemis_uuid
    user.hemis_employee_id_number = employee_number or user.hemis_employee_id_number
    user.full_name = _display_name(profile)
    user.hemis_login = profile.get("login") or user.hemis_login
    user.hemis_type = profile.get("type") or user.hemis_type
    roles = profile.get("roles")
    if roles is not None:
        names = [str(r.get("name") or r.get("code")) if isinstance(r, dict) else str(r) for r in roles] if isinstance(roles, list) else [str(roles)]
        user.hemis_roles = ",".join(names)[:500]
    user.hemis_first_name = profile.get("firstname") or user.hemis_first_name
    user.hemis_surname = profile.get("surname") or user.hemis_surname
    user.hemis_patronymic = profile.get("patronymic") or user.hemis_patronymic
    user.hemis_birth_date = _parse_birth_date(profile.get("birth_date")) or user.hemis_birth_date
    if profile.get("university_id") is not None:
        user.hemis_university_id = str(profile.get("university_id"))
    user.hemis_phone = profile.get("phone") or user.hemis_phone
    user.hemis_email = email or user.hemis_email
    user.hemis_picture_url = profile.get("picture") or user.hemis_picture_url
    user.hemis_last_synced_at = datetime.now(timezone.utc)

    db.flush()
    return user
