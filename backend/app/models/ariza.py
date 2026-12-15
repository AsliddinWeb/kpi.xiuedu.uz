import enum
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy import func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ArizaStatus(str, enum.Enum):
    """submitted -> (mas'ul xulosasi) -> verified | returned -> (ta'lim sifati bo'limi) -> scored."""

    submitted = "submitted"
    returned = "returned"
    verified = "verified"
    scored = "scored"


class Ariza(Base):
    """Bitta dalil: o'qituvchi Nizom bandi (yoki bandchasi) bo'yicha yuklagan bitta ish.

    Bir band bo'yicha arizalar soni cheklanmagan; hisobga olinadigan ball esa
    bandcha, band va yo'nalish chegaralaridan oshmaydi (services/scoring.py)."""

    __tablename__ = "arizalar"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    kpi_indicator_id: Mapped[int] = mapped_column(ForeignKey("kpi_indicators.id"), index=True, nullable=False)
    sub_item_id: Mapped[int | None] = mapped_column(ForeignKey("kpi_indicator_sub_items.id"), index=True, nullable=True)
    period: Mapped[str] = mapped_column(String(9), index=True, nullable=False)
    status: Mapped[ArizaStatus] = mapped_column(
        SAEnum(ArizaStatus, name="ariza_status"), default=ArizaStatus.submitted, index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    employee_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    link_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    authors_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    co_authors: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Mas'ul bo'lim xulosasi
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewer_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Ta'lim sifatini nazorat qilish bo'limi bahosi. raw_score - ishning to'liq bali,
    # awarded_score - mualliflarga bo'linib, chegaralarga keltirilgandan keyin hisobga olingani.
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    awarded_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    scored_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    scorer_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
