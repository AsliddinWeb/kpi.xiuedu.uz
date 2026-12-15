from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.periods import default_recommendation_window
from app.models.force_majeure import ForceMajeureDeclaration, ForceMajeureStatus
from app.models.kpi_result import KpiResult
from app.models.leader_recommendation import LeaderRecommendation
from app.models.period_deadline import PeriodDeadline
from app.models.user import User
from app.nizom.definition import LEADER_SLOTS

FORCE_MAJEURE_NOTICE_DAYS = 5
"""Nizom 5: fors-major haqida 5 ish kuni ichida xabar beriladi."""

FORCE_MAJEURE_LONG_DAYS = 183
"""Nizom 5: 6 oydan uzoq davom etsa, majburiyatlar qayta ko'rib chiqiladi."""

INCENTIVE_THRESHOLD_RATIO = 1.5
"""Nizom 4.3: minimal balldan kamida 50% yuqori (minimal 60 -> 90+) natija rag'batga tavsiya etiladi."""


def working_days_between(start: date, end: date) -> int:
    """start dan keyingi kundan end gacha bo'lgan dushanba-juma kunlari soni."""
    return sum(1 for i in range(1, (end - start).days + 1) if (start + timedelta(days=i)).weekday() < 5)


def force_majeure_extension_days(db: Session, user_id: int, period: str) -> int:
    """Largest extension from accepted declarations covering this user (or the whole org) in the period."""
    days = db.scalars(
        select(ForceMajeureDeclaration.extension_days).where(
            ForceMajeureDeclaration.period == period,
            # Yakunlangandan keyin ham berilgan kunlar saqlanadi; rad etilganida extension_days = 0.
            ForceMajeureDeclaration.status != ForceMajeureStatus.pending,
            (ForceMajeureDeclaration.affected_user_id == user_id) | (ForceMajeureDeclaration.affected_user_id.is_(None)),
        )
    ).all()
    return max(days, default=0)


def effective_ariza_deadline(db: Session, user_id: int, period: str) -> tuple[date | None, int, date | None]:
    """Returns (base deadline, extension days, effective deadline); all None/0 when no deadline is configured."""
    row = db.scalar(select(PeriodDeadline).where(PeriodDeadline.period == period))
    if row is None:
        return None, 0, None
    extension = force_majeure_extension_days(db, user_id, period)
    return row.ariza_deadline, extension, row.ariza_deadline + timedelta(days=extension)


def missing_recommendations(db: Session, period: str) -> dict[int, list[str]]:
    """Hali tavsiya bali qo'ymagan rahbarlar: user_id -> rollar. Tavsiya davri o'tgan bo'lsa, kutilmaydi.

    Faqat amalda band bo'lgan rahbar lavozimlari hisobga olinadi; rahbar o'ziga o'zi ball qo'ymaydi.
    """
    if date.today() > recommendation_window(db, period)[1]:
        return {}
    leaders: dict[str, set[int]] = {}
    for user_id, role in db.execute(
        select(User.id, User.role).where(User.is_active.is_(True), User.role.in_(list(LEADER_SLOTS)))
    ).all():
        leaders.setdefault(role.value, set()).add(user_id)
    given = set(db.execute(
        select(LeaderRecommendation.user_id, LeaderRecommendation.slot).where(LeaderRecommendation.period == period)
    ).all())
    missing = {}
    for user_id in db.scalars(select(KpiResult.user_id).where(KpiResult.period == period)).all():
        slots = [s for s in LEADER_SLOTS if leaders.get(s, set()) - {user_id} and (user_id, s) not in given]
        if slots:
            missing[user_id] = slots
    return missing


def recommendation_window(db: Session, period: str) -> tuple[date, date]:
    row = db.scalar(select(PeriodDeadline).where(PeriodDeadline.period == period))
    default_from, default_until = default_recommendation_window(period)
    if row is None:
        return default_from, default_until
    return row.recommendation_from or default_from, row.recommendation_until or default_until
