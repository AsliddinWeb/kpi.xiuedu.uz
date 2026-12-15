from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    role_locked: bool
    auth_provider: str
    manager_id: int | None
    department_id: int | None
    position_id: int | None
    kpi_template_id: int | None
    academic_degree: str
    bonus_fund_override: float | None
    is_active: bool
    is_restricted: bool
    kpi_track: str | None
    track_locked: bool
    is_teacher: bool
    totp_enabled: bool
    theme_preference: str
    sidebar_collapsed: bool
    last_login_at: datetime | None
    created_at: datetime | None = None
    photo_url: str | None

    # HEMIS OAuth (per-login sync)
    hemis_login: str | None
    hemis_phone: str | None
    hemis_type: str | None
    hemis_birth_date: date | None
    hemis_picture_url: str | None
    hemis_last_synced_at: datetime | None

    # HEMIS REST API (admin-triggered resync) - see app/services/hemis_rest.py
    hemis_employee_id_number: str | None
    hemis_image_url: str | None
    hemis_academic_degree_name: str | None
    hemis_academic_rank_name: str | None
    hemis_staff_position_name: str | None
    hemis_employment_status_name: str | None
    hemis_department_name: str | None
    hemis_rest_synced_at: datetime | None
    hemis_sync_error: str | None
    # HEMIS'dagi barcha ish o'rinlari: [{position, department, form, rate, is_teaching, kind, active}]
    hemis_positions: list[dict] | None


class Capabilities(BaseModel):
    can_teach: bool
    review_categories: list[str]
    can_score: bool
    recommend_slot: str | None
    is_admin: bool
    can_monitor: bool
    has_team: bool
    must_change_password: bool
    must_setup_totp: bool
    needs_direction: bool
    has_duty: bool = True
    """HEMIS lavozimidan vazifa topilmadi va hali biriktirilmagan: kiradi, lekin ko'radigan ishi yo'q."""
    """HEMIS'da shunchaki "Prorektor": qaysi biri ekanini administrator belgilashi kutilmoqda."""


class MeOut(UserOut):
    capabilities: Capabilities


class LoginResponse(BaseModel):
    """status="totp_required" bo'lsa parol to'g'ri, endi 2-bosqich kodi kerak."""

    status: Literal["ok", "totp_required"]
    user: UserOut | None = None


class TotpCode(BaseModel):
    code: str = Field(pattern=r"^\s*\d{6}\s*$")


class TotpLoginRequest(TotpCode):
    pass


class TotpSetupOut(BaseModel):
    secret: str
    uri: str


class SessionOut(BaseModel):
    id: str
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    last_seen_at: datetime
    is_current: bool


class UserPreferencesUpdate(BaseModel):
    theme_preference: Literal["light", "dark"] | None = None
    sidebar_collapsed: bool | None = None


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)
