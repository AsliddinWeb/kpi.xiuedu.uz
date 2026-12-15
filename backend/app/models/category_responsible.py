from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CategoryResponsible(Base):
    """Yo'nalish bo'yicha mas'ul: hujjatni tekshirib xulosa beradi (ball qo'ymaydi).

    Shablonga emas, yo'nalish kodiga bog'langan - bitta biriktirish ikkala jadvalga
    (darajali/darajasiz) va barcha o'quv yillariga amal qiladi."""

    __tablename__ = "category_responsibles"
    __table_args__ = (UniqueConstraint("category_code", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category_code: Mapped[str] = mapped_column(String(30), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    # HEMIS'dagi bo'lim boshlig'i sifatida avtomatik biriktirilgan: lavozimdan ketsa, o'zi olib tashlanadi.
    from_hemis: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
