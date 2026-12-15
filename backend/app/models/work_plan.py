import enum
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WorkPlanStatus(str, enum.Enum):
    draft = "draft"
    submitted = "submitted"  # kafedra mudirida
    agreed = "agreed"  # mudir kelishgan, o'quv ishlari prorektorida
    approved = "approved"  # amalda
    returned = "returned"  # tuzatishga qaytarilgan
    reported = "reported"  # yillik hisobot topshirilgan, kafedrada
    closed = "closed"  # kafedra hisobotni tasdiqlagan


class WorkPlan(Base):
    """Professor-o'qituvchining yillik shaxsiy ish rejasi (3076-son qoidalar, KPI Nizomi 2.2-band)."""

    __tablename__ = "work_plans"
    __table_args__ = (UniqueConstraint("user_id", "period", name="uq_work_plan_user_period"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    period: Mapped[str] = mapped_column(String(9), nullable=False)
    status: Mapped[WorkPlanStatus] = mapped_column(
        SAEnum(WorkPlanStatus, name="work_plan_status", native_enum=False, length=20), default=WorkPlanStatus.draft, nullable=False
    )
    # HEMIS: o'quv yili boshidan beri har bir fandan o'tilgan soat {fan: soat}
    hemis_hours: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    hemis_hours_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
