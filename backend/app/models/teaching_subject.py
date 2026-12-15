from sqlalchemy import JSON, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TeachingSubject(Base):
    """O'qituvchi dars beradigan fan - HEMIS dars jadvalidan har sinxronlashda yangilanadi."""

    __tablename__ = "teaching_subjects"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    education_year: Mapped[str] = mapped_column(String(9), nullable=False)
    hemis_subject_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    semester: Mapped[str | None] = mapped_column(String(100), nullable=True)
    training_types: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    groups: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    lessons_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
