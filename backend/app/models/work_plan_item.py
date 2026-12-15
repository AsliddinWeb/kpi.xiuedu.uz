import enum
from datetime import date

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ItemState(str, enum.Enum):
    active = "active"
    proposed = "proposed"  # yil davomida qo'shilgan, mudir roziligini kutmoqda
    rejected = "rejected"


class WorkPlanItem(Base):
    __tablename__ = "work_plan_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_plan_id: Mapped[int] = mapped_column(ForeignKey("work_plans.id"), index=True, nullable=False)
    section: Mapped[str] = mapped_column(String(20), nullable=False)
    # app/nizom/work_types.py kaliti yoki "custom"
    work_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    # 1, 2 - semestr; 0 - butun yil davomida
    semester: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quantity: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Nizom jadvalidagi band kaliti va shu banddan kutilayotgan ball. Kalit toifa almashsa ham o'zgarmaydi.
    kpi_key: Mapped[str | None] = mapped_column(String(60), nullable=True)
    planned_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    state: Mapped[ItemState] = mapped_column(
        SAEnum(ItemState, name="work_plan_item_state", native_enum=False, length=20), default=ItemState.active, nullable=False
    )
    added_later: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    done_quantity: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    done_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
