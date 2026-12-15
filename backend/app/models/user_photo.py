from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserPhoto(Base):
    """HEMIS'dagi rasmning tizimdagi nusxasi. Brauzer rasmni HEMIS'dan emas, shu yerdan oladi:
    HEMIS http yoki nisbiy manzil bersa ham, u ishlamay qolsa ham rasm ko'rinadi."""

    __tablename__ = "user_photos"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
