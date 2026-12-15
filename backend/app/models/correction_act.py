import enum
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CorrectionActStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class CorrectionAct(Base):
    """Xato bajarilgan amalni bekor qilish akti. Amal faqat administrator ruxsati bilan qaytariladi."""

    __tablename__ = "correction_acts"
    __table_args__ = tuple(
        # Bitta ariza/tavsiya bo'yicha bir vaqtda faqat bitta kutilayotgan akt.
        Index(name, column, unique=True, postgresql_where=condition, sqlite_where=condition)
        for name, column, condition in (
            ("uq_pending_act_ariza", "ariza_id", text("status = 'pending' AND ariza_id IS NOT NULL")),
            ("uq_pending_act_rec", "recommendation_id", text("status = 'pending' AND recommendation_id IS NOT NULL")),
        )
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str | None] = mapped_column(String(30), unique=True, nullable=True)
    ariza_id: Mapped[int | None] = mapped_column(ForeignKey("arizalar.id"), index=True, nullable=True)
    recommendation_id: Mapped[int | None] = mapped_column(
        ForeignKey("leader_recommendations.id", ondelete="SET NULL"), nullable=True
    )
    # Akt tuzilgan paytdagi holat nusxasi (kimga, qaysi band, status, ball) - amal qaytarilgandan keyin ham o'qiladi.
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[CorrectionActStatus] = mapped_column(
        SAEnum(CorrectionActStatus, name="correction_act_status"), default=CorrectionActStatus.pending, nullable=False
    )
    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
