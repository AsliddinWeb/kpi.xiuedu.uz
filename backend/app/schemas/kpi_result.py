from datetime import datetime

from app.schemas.ariza import Comment
from pydantic import BaseModel


class KpiResultOut(BaseModel):
    id: int
    user_id: int
    kpi_template_id: int
    period: str
    total_score: float
    category_breakdown: dict[str, float]
    status: str
    approval_comment: str | None
    approved_at: datetime | None
    computed_at: datetime
    missing_leaders: list[str] = []
    """Hali tavsiya bali qo'ymagan rahbarlar; davr tugaguncha natija ularsiz tasdiqlanmaydi."""
    unfinished: int = 0
    """Ko'rib chiqilmagan hujjatlar; 0 bo'lmaguncha natija tasdiqlanmaydi."""


class ApproveResultRequest(BaseModel):
    comment: Comment
