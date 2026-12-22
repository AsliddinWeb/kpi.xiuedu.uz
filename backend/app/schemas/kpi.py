from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models.company_settings import PeriodType


class SubItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    letter: str | None
    key: str | None
    label: str
    max_score: float
    per_author_cap: float | None


class IndicatorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str | None
    key: str | None
    name: str
    max_score: float
    split_by_authors: bool
    requires_file: bool
    hints: list[str] = []
    sub_items: list[SubItemOut] = []


class CategoryOut(BaseModel):
    id: int
    code: str | None
    name: str
    max_score: float
    is_bonus_category: bool
    indicators: list[IndicatorOut]


class KpiTemplateSummary(BaseModel):
    id: int
    name: str
    annex_code: str
    academic_year: str
    track: str | None
    is_active: bool
    period_type: PeriodType
    total_max_score: float
    teacher_count: int


class KpiTemplateOut(KpiTemplateSummary):
    has_arizalar: bool
    categories: list[CategoryOut]


class SubItemIn(BaseModel):
    """id bo'lsa - mavjud bandcha tahrirlanadi, bo'lmasa - yangi qo'shiladi."""

    id: int | None = None
    letter: str | None = Field(default=None, max_length=5)
    label: str = Field(min_length=1, max_length=4000)
    max_score: float = Field(gt=0, le=100)
    per_author_cap: float | None = Field(default=None, gt=0, le=100)


class IndicatorIn(BaseModel):
    id: int | None = None
    number: str | None = Field(default=None, max_length=10)
    name: str = Field(min_length=1, max_length=4000)
    max_score: float = Field(gt=0, le=100)
    split_by_authors: bool = False
    requires_file: bool = True
    # Faqat rahbariyat bandida (bonus yo'nalish) bandchalar bo'ladi; boshqa bandlarda a/b/c/d - tavsiya.
    sub_items: list[SubItemIn] = Field(default=[], max_length=50)
    # None - tavsiyalar o'zgarmaydi.
    hints: list[Annotated[str, Field(max_length=1000)]] | None = Field(default=None, max_length=30)


class CategoryIn(BaseModel):
    id: int
    max_score: float = Field(gt=0, le=100)
    indicators: list[IndicatorIn] = Field(min_length=1, max_length=100)


class KpiTemplateUpdate(BaseModel):
    """Yo'nalishlar ro'yxati o'zgarmaydi (ularga mas'ullar biriktirilgan), ichidagi bandlar tahrirlanadi."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    categories: list[CategoryIn] | None = None
