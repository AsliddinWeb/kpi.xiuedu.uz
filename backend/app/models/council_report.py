from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

PENDING, COMPLETED, FAILED = "pending", "completed", "failed"


class CouncilReport(Base):
    """Universitet kengashi uchun PDF hisobot. QR kod `token` orqali ochiq tekshirish sahifasiga olib boradi."""

    __tablename__ = "council_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    # Taxmin qilib bo'lmaydigan kalit: QR va tekshirish havolasida faqat shu turadi, id emas.
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default=PENDING, nullable=False)
    period: Mapped[str] = mapped_column(String(9), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    filters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # Tekshirish sahifasida ko'rsatiladigan umumiy raqamlar (shaxsiy ma'lumot yo'q).
    summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
