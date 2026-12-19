from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Section = Literal["summary", "faculties", "departments", "categories", "documents", "top", "employees"]
SECTIONS: tuple[str, ...] = ("summary", "faculties", "departments", "categories", "documents", "top", "employees")


class CouncilReportCreate(BaseModel):
    period: str = Field(pattern=r"^\d{4}-\d{4}$")
    title: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=1500)
    faculty_id: int | None = None
    department_id: int | None = None
    track: Literal["all", "titled", "untitled"] = "all"
    approved_only: bool = False
    # Faqat hujjatlar statistikasiga ta'sir qiladi; ball o'quv yili bo'yicha jamlanadi.
    date_from: date | None = None
    date_to: date | None = None
    sections: list[Section] = Field(default=list(SECTIONS), min_length=1)
    top_n: int = Field(default=10, ge=3, le=50)
    employee_sort: Literal["score", "name", "department"] = "score"

    @model_validator(mode="after")
    def _dates(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from > date_to")
        self.sections = [s for s in SECTIONS if s in self.sections]
        return self


class CouncilReportOut(BaseModel):
    id: int
    number: str | None
    status: str
    period: str
    title: str
    filters: dict
    summary: dict
    created_at: datetime
    completed_at: datetime | None
    created_by: str | None
    created_by_id: int
    pages: int | None
    size_bytes: int | None
    sha256: str | None
    verify_url: str
    error: str | None


class CouncilReportVerifyOut(BaseModel):
    """QR orqali ochiladigan ochiq sahifa: hisobot haqiqiyligi. Xodimlar ro'yxati yo'q."""

    number: str | None
    status: str
    title: str
    period: str
    organization: str | None
    created_at: datetime
    completed_at: datetime | None
    created_by: str | None
    created_by_role: str | None
    scope: list[str]
    summary: dict
    pages: int | None
    size_bytes: int | None
    sha256: str | None
