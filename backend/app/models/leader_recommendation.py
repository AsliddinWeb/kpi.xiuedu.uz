from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LeaderRecommendation(Base):
    """Nizom 25-band: rektor va 3 prorektorning har biri yil yakunida 0-2,5 ball beradi."""

    __tablename__ = "leader_recommendations"
    __table_args__ = (UniqueConstraint("user_id", "period", "slot"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    period: Mapped[str] = mapped_column(String(9), nullable=False)
    slot: Mapped[str] = mapped_column(String(50), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    given_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    given_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
