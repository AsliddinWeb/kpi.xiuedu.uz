from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ArizaEvent(Base):
    """Ariza tarixi: har bir qadam kim tomonidan, qachon va qanday izoh bilan bajarilgani. Faqat qo'shiladi."""

    __tablename__ = "ariza_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    ariza_id: Mapped[int] = mapped_column(ForeignKey("arizalar.id"), index=True, nullable=False)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
