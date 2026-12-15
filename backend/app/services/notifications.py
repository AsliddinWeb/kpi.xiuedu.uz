from collections.abc import Iterable
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.user import User, UserRole


# Bildirishnomalar sahifasidagi bo'limlar. Yangi `kind` shu ro'yxatga va messages/*.json ga qo'shiladi.
GROUPS: dict[str, tuple[str, ...]] = {
    "documents": ("ariza_submitted", "ariza_returned", "ariza_verified", "ariza_verified_closed", "ariza_ready_to_score", "ariza_rescore", "ariza_rereview"),
    "scores": ("ariza_scored", "recommendation_given", "result_approved", "result_reopened"),
    "plans": (
        "plan_submitted", "plan_agreed", "plan_approved", "plan_returned", "plan_item_proposed", "plan_item_accepted",
        "plan_item_rejected", "plan_reviewed", "plan_reported", "plan_report_accepted", "plan_report_returned",
    ),
    "acts": ("act_requested", "act_opened", "act_approved", "act_rejected"),
    "system": (
        "responsible_assigned", "template_assigned", "correction_plan_started", "correction_plan_closed",
        "force_majeure_declared", "force_majeure_acknowledged", "force_majeure_rejected", "force_majeure_resolved",
        "incentive_given", "incentive_revoked", "role_assigned", "role_needed", "duty_needed",
    ),
}
# Shunchaki xabar emas, odamdan ish kutilayotgan turlar.
ACTIONABLE = {
    "ariza_submitted", "ariza_returned", "ariza_ready_to_score", "ariza_rescore", "ariza_rereview", "act_requested", "plan_submitted",
    "plan_returned", "plan_item_proposed", "plan_reported", "plan_report_returned", "role_needed", "duty_needed", "force_majeure_declared",
}
GROUP_OF = {kind: group for group, kinds in GROUPS.items() for kind in kinds}


def notify(db: Session, user_ids: Iterable[int], kind: str, params: dict, href: str | None = None) -> None:
    for user_id in set(user_ids):
        db.add(Notification(user_id=user_id, kind=kind, params=params, href=href, needs_action=kind in ACTIONABLE))


def settle(db: Session, kinds: Iterable[str], href: str, user_ids: Iterable[int] | None = None) -> None:
    """Ish bajarildi: shu ish haqidagi xabarlar hammada yopiladi (boshqa mas'ul bajargan bo'lsa ham)."""
    query = update(Notification).where(
        Notification.kind.in_(list(kinds)), Notification.href == href, Notification.needs_action.is_(True)
    )
    if user_ids is not None:
        query = query.where(Notification.user_id.in_(list(user_ids)))
    db.execute(query.values(needs_action=False, read_at=func.coalesce(Notification.read_at, datetime.now(timezone.utc))))


def user_ids_with_roles(db: Session, *roles: UserRole) -> list[int]:
    return list(db.scalars(select(User.id).where(User.role.in_(roles), User.is_active.is_(True))).all())
