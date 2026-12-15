import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import capabilities_of, get_current_user
from app.core.config import settings
from app.core.i18n import get_locale, t
from app.core.rate_limit import limiter
from app.core.security import (
    burn_password_check,
    create_challenge_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    match_totp,
    new_totp_secret,
    totp_uri,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.user_session import UserSession
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    MeOut,
    SessionOut,
    TotpCode,
    TotpLoginRequest,
    TotpSetupOut,
    UserOut,
)
from app.services import sessions
from app.services.audit import log_action
from app.services.hemis_oauth import (
    HemisAccessDenied,
    HemisOAuthError,
    build_authorize_url,
    exchange_code_for_token,
    fetch_hemis_profile,
    find_or_create_user,
)
from app.services.duties import has_duty
from app.services.notifications import notify, user_ids_with_roles
from app.services.hemis_rest import try_sync_user
from app.services.photos import refresh_photo
from app.services.teacher import assign_template

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

HEMIS_STATE_COOKIE = "hemis_oauth_state"
CHALLENGE_COOKIE = "login_challenge"
ADMIN_ROLES = ("super_admin", "admin")


def _error(code: int, key: str, request: Request) -> HTTPException:
    return HTTPException(status_code=code, detail=t(key, get_locale(request)))


def _me(db: Session, user: User) -> MeOut:
    return MeOut(**UserOut.model_validate(user).model_dump(), capabilities=capabilities_of(db, user))


def _register_failure(db: Session, user: User, reason: str) -> None:
    user.failed_login_count += 1
    if user.failed_login_count >= settings.login_max_attempts:
        user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=settings.login_lock_minutes)
        user.failed_login_count = 0
        log_action(db, user.id, "account_locked", "user", user.id)
    log_action(db, user.id, "login_failed", "user", user.id, details={"reason": reason})
    db.commit()


def _is_locked(user: User) -> bool:
    return user.locked_until is not None and sessions.utc(user.locked_until) > datetime.now(timezone.utc)


@router.post("/login", response_model=LoginResponse)
@limiter.limit("20/minute")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> LoginResponse:
    """Email + parol: faqat HEMIS hisobi bo'lmagan mahalliy (boshqaruv) hisoblari uchun."""
    user = db.scalar(select(User).where(User.email == payload.email.lower()).with_for_update())
    if user is None or not user.is_active:
        burn_password_check(payload.password)
        log_action(db, None, "login_failed", "user", None, details={"reason": "unknown_user"})
        db.commit()
        raise _error(401, "invalid_credentials", request)
    if _is_locked(user):
        burn_password_check(payload.password)
        raise _error(429, "account_locked", request)
    if not verify_password(payload.password, user.password_hash):
        _register_failure(db, user, "password")
        raise _error(401, "invalid_credentials", request)

    if user.totp_enabled:
        response.set_cookie(CHALLENGE_COOKIE, create_challenge_token(user.id), max_age=300, **sessions.cookie_kwargs())
        db.commit()
        return LoginResponse(status="totp_required")

    sessions.open_session(db, user, response, "password")
    db.commit()
    return LoginResponse(status="ok", user=UserOut.model_validate(user))


@router.post("/login/totp", response_model=LoginResponse)
@limiter.limit("10/minute")
def login_totp(payload: TotpLoginRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> LoginResponse:
    try:
        challenge = decode_token(request.cookies.get(CHALLENGE_COOKIE) or "")
    except jwt.PyJWTError:
        raise _error(401, "challenge_expired", request)
    if challenge["type"] != "2fa":
        raise _error(401, "challenge_expired", request)
    user = db.scalar(select(User).where(User.id == int(challenge["sub"])).with_for_update())
    if user is None or not user.is_active or not user.totp_enabled or not user.totp_secret_enc:
        raise _error(401, "challenge_expired", request)
    if _is_locked(user):
        raise _error(429, "account_locked", request)
    step = match_totp(decrypt_secret(user.totp_secret_enc), payload.code, user.totp_last_step)
    if step is None:
        _register_failure(db, user, "totp")
        raise _error(401, "totp_invalid", request)
    user.totp_last_step = step
    sessions.open_session(db, user, response, "password+totp")
    response.delete_cookie(CHALLENGE_COOKIE, path="/")
    db.commit()
    return LoginResponse(status="ok", user=UserOut.model_validate(user))


@router.post("/refresh", response_model=LoginResponse)
@limiter.limit("600/minute")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> LoginResponse:
    token = request.cookies.get(sessions.REFRESH_COOKIE)
    if not token:
        raise _error(401, "refresh_token_missing", request)
    rotated = sessions.rotate(db, token)
    if rotated is None:
        raise _error(401, "refresh_token_invalid", request)
    session, new_token = rotated
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise _error(401, "user_not_found_or_inactive", request)
    sessions.set_session_cookies(response, user.id, session.id, new_token)
    db.commit()
    return LoginResponse(status="ok", user=UserOut.model_validate(user))


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    session = None
    try:
        session = db.get(UserSession, decode_token(request.cookies.get(sessions.ACCESS_COOKIE) or "").get("sid"))
    except jwt.PyJWTError:
        token = request.cookies.get(sessions.REFRESH_COOKIE)
        if token:
            session = db.scalar(select(UserSession).where(UserSession.refresh_hash == sessions.hash_token(token)))
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        log_action(db, session.user_id, "logout", "user", session.user_id)
        db.commit()
    sessions.clear_session_cookies(response)
    return {"status": "ok"}


@router.get("/me", response_model=MeOut)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> MeOut:
    return _me(db, current_user)


# --- sessiyalar


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[SessionOut]:
    rows = db.scalars(
        select(UserSession).where(UserSession.user_id == current_user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.last_seen_at.desc())
    ).all()
    return [
        SessionOut(
            id=s.id[:12], ip_address=s.ip_address, user_agent=s.user_agent, created_at=s.created_at,
            last_seen_at=s.last_seen_at, is_current=s.id == request.state.session_id,
        )
        for s in rows if sessions.is_live(s)
    ]


@router.post("/sessions/revoke-others", status_code=status.HTTP_204_NO_CONTENT)
def revoke_other_sessions(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    sessions.revoke_all(db, current_user.id, except_id=request.state.session_id)
    log_action(db, current_user.id, "revoke_sessions", "user", current_user.id)
    db.commit()


# --- ikki bosqichli kirish


@router.post("/totp/setup", response_model=TotpSetupOut)
@limiter.limit("10/minute")
def totp_setup(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> TotpSetupOut:
    if current_user.totp_enabled:
        raise _error(400, "totp_already_enabled", request)
    secret = new_totp_secret()
    current_user.totp_secret_enc = encrypt_secret(secret)
    db.commit()
    return TotpSetupOut(secret=secret, uri=totp_uri(secret, current_user.email))


@router.post("/totp/enable", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
def totp_enable(payload: TotpCode, request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    if current_user.totp_enabled or not current_user.totp_secret_enc:
        raise _error(400, "totp_already_enabled" if current_user.totp_enabled else "totp_not_started", request)
    step = match_totp(decrypt_secret(current_user.totp_secret_enc), payload.code)
    if step is None:
        raise _error(400, "totp_invalid", request)
    current_user.totp_enabled = True
    current_user.totp_last_step = step
    sessions.revoke_all(db, current_user.id, except_id=request.state.session_id)
    log_action(db, current_user.id, "totp_enabled", "user", current_user.id)
    db.commit()


@router.post("/totp/disable", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
def totp_disable(payload: TotpCode, request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    if not current_user.totp_enabled:
        raise _error(400, "totp_not_started", request)
    if settings.admin_2fa_required and current_user.role in ADMIN_ROLES:
        raise _error(403, "totp_mandatory", request)
    if match_totp(decrypt_secret(current_user.totp_secret_enc), payload.code, current_user.totp_last_step) is None:
        raise _error(400, "totp_invalid", request)
    current_user.totp_enabled = False
    current_user.totp_secret_enc = None
    current_user.totp_last_step = None
    log_action(db, current_user.id, "totp_disabled", "user", current_user.id)
    db.commit()


# --- HEMIS


@router.get("/hemis/login")
@limiter.limit("300/minute")  # butun universitet bitta tashqi IP ortida bo'lishi mumkin
def hemis_login(request: Request) -> RedirectResponse:
    if not settings.hemis_client_id or not settings.hemis_redirect_uri:
        return RedirectResponse(f"{settings.frontend_base_url}/login?error=hemis_not_configured")
    state = secrets.token_urlsafe(32)
    redirect = RedirectResponse(build_authorize_url(state))
    redirect.set_cookie(HEMIS_STATE_COOKIE, state, max_age=600, **sessions.cookie_kwargs())
    return redirect


@router.get("/hemis/callback")
@limiter.limit("300/minute")
def hemis_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    def fail(reason: str) -> RedirectResponse:
        failed = RedirectResponse(f"{settings.frontend_base_url}/login?error={reason}")
        failed.delete_cookie(HEMIS_STATE_COOKIE, path="/")
        return failed

    if error or not code:
        return fail("hemis_denied")
    expected_state = request.cookies.get(HEMIS_STATE_COOKIE)
    if not expected_state or not state or not hmac.compare_digest(state, expected_state):
        return fail("hemis_state")

    try:
        profile = fetch_hemis_profile(exchange_code_for_token(code))
    except (HemisOAuthError, httpx.HTTPError, ValueError) as exc:
        logger.warning("HEMIS OAuth xatosi: %s", type(exc).__name__)
        return fail("hemis_failed")

    try:
        user = find_or_create_user(db, profile)
    except HemisAccessDenied as exc:
        db.rollback()
        log_action(db, None, "login_failed", "user", None, details={"reason": f"hemis_{exc}"})
        db.commit()
        return fail("hemis_student" if str(exc) == "student" else "hemis_conflict")
    if not user.is_active:
        db.rollback()
        return fail("hemis_inactive")

    # Har kirishda lavozim, kafedra, daraja va fanlar HEMIS'dan yangilanadi; toifa va jadval shundan kelib chiqadi.
    if not try_sync_user(db, user, timeout=6):
        refresh_photo(db, user, [user.hemis_image_url, user.hemis_picture_url], timeout=5)
        assign_template(db, user)
    elif not has_duty(db, user) and user.last_login_at is None:
        # Vazifasi aniqlanmagan xodim ham kiradi (masalan, baholashga jalb qilingan bo'lim xodimi).
        # Birinchi kirishida administratorlarga xabar boradi: kerak bo'lsa rol yoki yo'nalish biriktiradi.
        notify(
            db, user_ids_with_roles(db, UserRole.super_admin, UserRole.admin), "duty_needed",
            {"name": user.full_name}, f"/dashboard/employees/{user.id}",
        )

    if user.totp_enabled:
        # 2FA yoqilgan hisob HEMIS orqali kirganda ham ikkinchi bosqichdan o'tadi.
        db.commit()
        second_step = RedirectResponse(f"{settings.frontend_base_url}/login?step=totp")
        second_step.delete_cookie(HEMIS_STATE_COOKIE, path="/")
        second_step.set_cookie(CHALLENGE_COOKIE, create_challenge_token(user.id), max_age=300, **sessions.cookie_kwargs())
        return second_step

    redirect = RedirectResponse(f"{settings.frontend_base_url}/dashboard")
    redirect.delete_cookie(HEMIS_STATE_COOKIE, path="/")
    sessions.open_session(db, user, redirect, "hemis")
    db.commit()
    return redirect
