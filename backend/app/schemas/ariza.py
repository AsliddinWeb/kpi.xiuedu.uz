from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

# Har bir qadamda izoh majburiy: probeldan iborat izoh qabul qilinmaydi.
Comment = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=4000)]


class ArizaFileOut(BaseModel):
    id: int
    original_filename: str
    content_type: str | None
    size_bytes: int | None
    uploaded_at: datetime


class ArizaEventOut(BaseModel):
    action: str
    actor_name: str
    comment: str | None
    score: float | None
    created_at: datetime


class ArizaDuplicateOut(BaseModel):
    ariza_id: int
    user_full_name: str
    title: str
    same_user: bool


class ArizaOut(BaseModel):
    id: int
    period: str
    status: str
    title: str
    employee_comment: str | None
    link_url: str | None
    authors_count: int
    co_authors: str | None
    submitted_at: datetime

    user_id: int
    user_full_name: str
    user_department: str | None
    user_position: str | None
    user_image: str | None
    user_track: str | None

    category_code: str | None
    category_name: str
    category_max: float
    category_awarded: float
    indicator_id: int
    indicator_number: str | None
    indicator_name: str
    indicator_max: float
    split_by_authors: bool
    sub_item_id: int | None
    sub_item_letter: str | None
    sub_item_label: str | None
    per_author_cap: float | None
    max_score: float
    room: float
    """Shu band bo'yicha yana qo'yish mumkin bo'lgan ball; 0 - baholash yopilgan."""

    reviewer_name: str | None
    reviewer_comment: str | None
    reviewed_at: datetime | None
    raw_score: float | None
    awarded_score: float | None
    scorer_name: str | None
    scorer_comment: str | None
    scored_at: datetime | None

    files: list[ArizaFileOut]
    has_pending_act: bool


class ArizaDetailOut(ArizaOut):
    events: list[ArizaEventOut]
    duplicates: list[ArizaDuplicateOut]


class ArizaPage(BaseModel):
    total: int
    items: list[ArizaOut]


class ReviewRequest(BaseModel):
    decision: Literal["pass", "return"]
    comment: Comment


class ScoreRequest(BaseModel):
    raw_score: float = Field(ge=0, le=100, allow_inf_nan=False)
    comment: Comment


class ActCreate(BaseModel):
    ariza_id: int | None = None
    recommendation_id: int | None = None
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=4000)]


class ActDecision(BaseModel):
    approve: bool
    comment: Comment


class ActOut(BaseModel):
    id: int
    number: str | None
    kind: Literal["ariza", "recommendation"]
    ariza_id: int | None
    snapshot: dict
    reason: str
    status: str
    requested_by_id: int
    requested_by_name: str
    requested_at: datetime
    decided_by_name: str | None
    decided_at: datetime | None
    decision_comment: str | None
    can_decide: bool


class RecommendationRow(BaseModel):
    user_id: int
    full_name: str
    department_name: str | None
    position_title: str | None
    image_url: str | None
    track: str | None
    base_score: float
    """Tavsiya balisiz to'plangan ball (100 balldan)."""
    recommendation_id: int | None
    score: float | None
    comment: str | None
    given_at: datetime | None
    has_pending_act: bool
    is_final: bool
    """Yillik natija tasdiqlangan: endi ball qo'yilmaydi."""


class RecommendationSheet(BaseModel):
    period: str
    slot: str
    max_score: float
    open_from: str
    open_until: str
    is_open: bool
    rows: list[RecommendationRow]


class RecommendationCreate(BaseModel):
    user_ids: list[int] = Field(min_length=1, max_length=2000)
    score: float = Field(ge=0, le=2.5, allow_inf_nan=False)
    comment: Comment


class ResponsibleUser(BaseModel):
    id: int
    full_name: str
    email: str
    department_name: str | None


class ResponsibleOut(BaseModel):
    category_code: str
    users: list[ResponsibleUser]


class ResponsibleUpdate(BaseModel):
    user_ids: list[int] = Field(max_length=50)


class NotificationOut(BaseModel):
    id: int
    kind: str
    group: str
    params: dict
    href: str | None
    created_at: datetime
    is_read: bool
    needs_action: bool


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    has_more: bool
    unread: dict[str, int]


class MarkReadRequest(BaseModel):
    ids: list[int] | None = Field(default=None, max_length=200)
    group: Literal["documents", "scores", "plans", "acts", "system"] | None = None
    read: bool = True


class BadgesOut(BaseModel):
    unread: int
    returned: int
    review: int
    score: int
    acts: int
    recommend: int
    plans: int
