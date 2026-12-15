from datetime import datetime, timedelta, timezone

from fastapi import Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_token, new_opaque_token
from app.models.user import User
from app.models.user_session import UserSession
from app.services.audit import log_action, request_origin

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "session_refresh"
# Oldingi versiya shu nomni "/" yo'li bilan qo'ygan; nomi bir xil bo'lsa brauzer ikkalasini yuboradi va eskisi ustun keladi.
LEGACY_REFRESH_COOKIE = "refresh_token"
REFRESH_PATH = "/api/v1/auth"
# Bir vaqtda ochilgan ikki varaq bitta refresh tokenni yuborishi mumkin - bu o'g'irlik emas.
ROTATION_GRACE = timedelta(seconds=30)


def utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def cookie_kwargs(path: str = "/") -> dict:
    return dict(httponly=True, secure=settings.cookie_secure, samesite="lax", path=path)


def set_session_cookies(response: Response, user_id: int, session_id: str, refresh_token: str | None) -> None:
    response.set_cookie(
        ACCESS_COOKIE, create_access_token(user_id, session_id),
        max_age=settings.jwt_access_expire_minutes * 60, **cookie_kwargs(),
    )
    response.delete_cookie(LEGACY_REFRESH_COOKIE, **cookie_kwargs())
    if refresh_token is not None:
        response.set_cookie(
            REFRESH_COOKIE, refresh_token, max_age=settings.jwt_refresh_expire_days * 86400, **cookie_kwargs(REFRESH_PATH)
        )


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, **cookie_kwargs())
    response.delete_cookie(REFRESH_COOKIE, **cookie_kwargs(REFRESH_PATH))
    response.delete_cookie(LEGACY_REFRESH_COOKIE, **cookie_kwargs())


def open_session(db: Session, user: User, response: Response, method: str) -> UserSession:
    now = datetime.now(timezone.utc)
    ip, user_agent = request_origin.get()
    refresh_token = new_opaque_token()
    session = UserSession(
        id=new_opaque_token(), user_id=user.id, refresh_hash=hash_token(refresh_token), ip_address=ip,
        user_agent=user_agent, created_at=now, last_seen_at=now,
        expires_at=now + timedelta(days=settings.jwt_refresh_expire_days),
    )
    db.add(session)
    user.last_login_at = now
    user.failed_login_count = 0
    user.locked_until = None
    log_action(db, user.id, "login", "user", user.id, details={"method": method})
    set_session_cookies(response, user.id, session.id, refresh_token)
    return session


def is_live(session: UserSession | None) -> bool:
    if session is None or session.revoked_at is not None:
        return False
    now = datetime.now(timezone.utc)
    idle_limit = utc(session.last_seen_at) + timedelta(minutes=settings.session_idle_minutes)
    return now < utc(session.expires_at) and now < idle_limit


def rotate(db: Session, refresh_token: str) -> tuple[UserSession, str | None] | None:
    """Refresh tokenni almashtiradi. (sessiya, yangi token); poyga holatida token None (cookie allaqachon yangi)."""
    token_hash = hash_token(refresh_token)
    now = datetime.now(timezone.utc)
    session = db.scalar(select(UserSession).where(UserSession.refresh_hash == token_hash).with_for_update())
    if session is None:
        reused = db.scalar(select(UserSession).where(UserSession.previous_refresh_hash == token_hash))
        if reused is None or reused.revoked_at is not None:
            return None
        if reused.rotated_at and now - utc(reused.rotated_at) < ROTATION_GRACE and is_live(reused):
            return reused, None
        reused.revoked_at = now
        log_action(db, reused.user_id, "session_token_reuse", "user", reused.user_id)
        db.commit()
        return None
    if not is_live(session):
        return None
    new_token = new_opaque_token()
    session.previous_refresh_hash = token_hash
    session.refresh_hash = hash_token(new_token)
    session.rotated_at = now
    session.last_seen_at = now
    return session, new_token


def revoke_all(db: Session, user_id: int, *, except_id: str | None = None) -> None:
    query = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if except_id:
        query = query.where(UserSession.id != except_id)
    db.execute(query.values(revoked_at=datetime.now(timezone.utc)))
