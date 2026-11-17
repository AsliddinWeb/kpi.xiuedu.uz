from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.force_majeure import ForceMajeureDeclaration, ForceMajeureStatus
from app.models.period_deadline import PeriodDeadline

FORCE_MAJEURE_NOTICE_DAYS = 5
"""Nizom 5: the affected party must notify within 5 days of the event."""

INCENTIVE_THRESHOLD_RATIO = 1.5
"""Nizom 4.3: a score at least 50% above the position's minimal ball (min 60 -> 90+) qualifies for a recommendation."""


def force_majeure_extension_days(db: Session, user_id: int, period: str) -> int:
    """Largest extension from acknowledged declarations covering this user (or the whole org) in the period."""
    days = db.scalars(
        select(ForceMajeureDeclaration.extension_days).where(
            ForceMajeureDeclaration.period == period,
            ForceMajeureDeclaration.status == ForceMajeureStatus.acknowledged,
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
