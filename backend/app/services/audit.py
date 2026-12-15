from contextvars import ContextVar

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog

# Har so'rov uchun (ip, user_agent) - middleware o'rnatadi (app/core/middleware.py).
request_origin: ContextVar[tuple[str | None, str | None]] = ContextVar("request_origin", default=(None, None))


def log_action(
    db: Session, user_id: int | None, action: str, entity: str, entity_id: int | None = None, details: dict | None = None
) -> None:
    """Queues an audit_log row on the given session; persists with the caller's own commit."""
    ip, user_agent = request_origin.get()
    db.add(AuditLog(
        user_id=user_id, action=action, entity=entity, entity_id=entity_id,
        ip_address=ip, user_agent=user_agent, details=details,
    ))
