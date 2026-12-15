from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

Section = Literal["teaching", "methodical", "research", "mentoring", "development"]
PERIOD = Field(pattern=r"^\d{4}-\d{4}$")
Comment = Field(min_length=3, max_length=2000)


class WorkPlanCreate(BaseModel):
    period: str = PERIOD


class ItemIn(BaseModel):
    section: Section
    work_type: str = Field(max_length=20)
    title: str = Field(min_length=2, max_length=500)
    semester: int = Field(default=0, ge=0, le=2)
    quantity: float = Field(gt=0, le=2000)
    due_date: date | None = None
    kpi_key: str | None = Field(default=None, max_length=60)
    planned_score: float | None = Field(default=None, ge=0, le=100)


class ItemDone(BaseModel):
    done_quantity: float = Field(ge=0, le=2000)
    done_note: str | None = Field(default=None, max_length=1000)


class SubmitIn(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


class DecisionIn(BaseModel):
    approve: bool
    comment: str = Comment


class ReviewIn(BaseModel):
    semester: Literal[1, 2]
    verdict: Literal["done", "partial", "not_done"]
    comment: str = Comment


class CommentIn(BaseModel):
    comment: str = Comment


class KpiTargetOut(BaseModel):
    key: str
    category_code: str | None
    indicator_id: int
    sub_item_id: int | None = None
    number: str | None
    letter: str | None = None
    label: str
    max_score: float


class WorkTypeOut(BaseModel):
    key: str
    section: str
    number: str
    name: str
    unit: str
    evidence: str
    hours: float | None
    max_quantity: float | None
    kpi: list[str]


class CatalogOut(BaseModel):
    work_types: list[WorkTypeOut]
    kpi_targets: list[KpiTargetOut]
    recommended_teaching_hours: int


class ItemOut(BaseModel):
    id: int
    section: str
    work_type: str
    number: str | None
    work_name: str | None
    unit: str
    evidence: str | None
    title: str
    semester: int
    quantity: float
    unit_hours: float | None
    hours: float | None
    due_date: date | None
    kpi: KpiTargetOut | None
    planned_score: float | None
    state: str
    added_later: bool
    done: float
    done_auto: bool
    done_quantity: float
    done_note: str | None
    decision_note: str | None
    percent: int


class SectionOut(BaseModel):
    code: str
    items: int
    percent: int
    hours: float
    hours_by_semester: list[float]


class EventOut(BaseModel):
    action: str
    actor_name: str
    actor_role: str
    comment: str | None
    semester: int | None
    verdict: str | None
    created_at: datetime


class WorkPlanOut(BaseModel):
    id: int
    user_id: int
    user_full_name: str
    position: str | None
    department: str | None
    degree: str | None
    rank: str | None
    picture_url: str | None
    employment: list[dict]
    head_name: str | None
    approver_role: str
    minimal_score: float | None
    period: str
    status: str
    created_at: datetime
    hemis_hours_at: datetime | None
    hemis_unmatched: list[str]
    """HEMIS'da o'tilgan, lekin rejada yo'q fanlar."""
    report_from: date
    review_from: list[date]
    items: list[ItemOut]
    sections: list[SectionOut]
    percent: int
    expected_score: float
    earned_score: float
    events: list[EventOut]
    is_owner: bool
    can_edit: bool
    can_decide: bool
    can_review: bool
    can_reopen: bool
    can_report: bool


class WorkPlanRow(BaseModel):
    """Jamoa ro'yxati: rejasi yo'q o'qituvchi ham ko'rinadi (plan_id = null)."""

    user_id: int
    full_name: str
    department: str | None
    position: str | None
    picture_url: str | None
    plan_id: int | None
    status: str | None
    percent: int
    teaching_hours: float
    expected_score: float
    reviewed_semesters: list[int]
    waiting: bool
