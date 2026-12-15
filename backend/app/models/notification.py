from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Notification(Base):
    """Foydalanuvchiga xabar. Matn frontendda `kind` + `params` dan uchala tilda yig'iladi."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    params: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    href: Mapped[str | None] = mapped_column(String(300), nullable=True)
    needs_action: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    """Odamdan ish kutilyapti; ish bajarilgach `settle` o'chiradi (o'qilgani bilan o'chmaydi)."""
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
