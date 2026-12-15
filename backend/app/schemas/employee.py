from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints

HemisNumber = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{3,20}$")]


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]

AcademicDegreeLiteral = Literal["none", "phd", "dsc", "dotsent", "professor"]

EmployeeRoleLiteral = Literal[
    "manager", "employee", "admin", "quality_control", "rector", "prorektor_birinchi", "prorektor_oquv", "prorektor_xalqaro"
]

# Roles only a super_admin ("Bosh administrator") may assign - see PRIVILEGED_ROLES check in users.py.
PRIVILEGED_ROLES = {"admin", "quality_control", "rector", "prorektor_birinchi", "prorektor_oquv", "prorektor_xalqaro"}


class EmployeeCreate(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)
    full_name: Name
    role: EmployeeRoleLiteral
    department_id: int | None = None
    position_id: int | None = None
    manager_id: int | None = None
    academic_degree: AcademicDegreeLiteral = "none"
    is_teacher: bool | None = None
    hemis_employee_id_number: HemisNumber | None = None
    bonus_fund_override: float | None = Field(default=None, ge=0)


class EmployeeUpdate(BaseModel):
    full_name: Name | None = None
    # "auto" - HEMIS lavozimidan; aks holda administrator belgilagan rol qulflanadi.
    role: EmployeeRoleLiteral | Literal["auto"] | None = None
    department_id: int | None = None
    position_id: int | None = None
    manager_id: int | None = None
    academic_degree: AcademicDegreeLiteral | None = None
    is_teacher: bool | None = None
    # "auto" - lavozimdan avtomatik aniqlash; aks holda administrator belgilagan toifa qulflanadi.
    kpi_track: Literal["auto", "titled", "untitled"] | None = None
    is_active: bool | None = None
    # Boshqaruv rollari HEMIS hisobiga faqat shu raqam orqali bog'lanadi (services/hemis_oauth.py).
    hemis_employee_id_number: HemisNumber | None = None
    bonus_fund_override: float | None = Field(default=None, ge=0)


class PasswordResetOut(BaseModel):
    temporary_password: str


class RestrictRequest(BaseModel):
    is_restricted: bool


class ImportRowResult(BaseModel):
    row: int
    email: str
    status: Literal["created", "error"]
    error: str | None = None
    temporary_password: str | None = None


class ImportSummary(BaseModel):
    total: int
    created: int
    failed: int
    results: list[ImportRowResult]
