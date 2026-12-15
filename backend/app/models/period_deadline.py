from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PeriodDeadline(Base):
    """Last day to submit arizalar for a period; force-majeure extensions (Nizom 5) push it out per user."""

    __tablename__ = "period_deadlines"

    id: Mapped[int] = mapped_column(primary_key=True)
    period: Mapped[str] = mapped_column(String(9), unique=True, nullable=False)
    ariza_deadline: Mapped[date] = mapped_column(Date, nullable=False)
    # Rahbariyat tavsiya balini qo'yish davri; bo'sh bo'lsa o'quv yili yakuni (1-may - 31-avgust).
    recommendation_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    recommendation_until: Mapped[date | None] = mapped_column(Date, nullable=True)
