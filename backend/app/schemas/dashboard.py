from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.ariza import ArizaOut


class TeamMemberSummary(BaseModel):
    user_id: int
    full_name: str
    email: str
    role: str
    latest_period: str | None
    latest_status: str | None
    latest_score: float | None


class OrganizationSummary(BaseModel):
    total_employees: int
    total_departments: int
    total_positions: int
    results_computed: int
    results_approved: int
    average_score: float | None


class DepartmentComparisonRow(BaseModel):
    department_id: int
    department_name: str
    employee_count: int
    average_score: float | None


class PipelineRow(BaseModel):
    category_code: str
    submitted: int
    returned: int
    verified: int
    scored: int


class OverviewOut(BaseModel):
    period: str
    teachers_titled: int
    teachers_untitled: int
    average_score: float | None
    pipeline: list[PipelineRow]
    groups: dict[str, int]
    pending_acts: int
    active_correction_plans: int
    active_force_majeure: int
    sync_errors: int
    unassigned_categories: list[str]


class LeaderboardRow(BaseModel):
    user_id: int
    full_name: str
    department_name: str | None
    position_title: str | None
    total_score: float
    template_max_score: float


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    code: str | None
    semester: str | None
    training_types: list[str]
    groups: list[str]
    lessons_count: int


class TeacherProfileOut(BaseModel):
    user_id: int
    full_name: str
    image_url: str | None
    department_name: str | None
    position_title: str | None
    academic_degree_name: str | None
    academic_rank_name: str | None
    employee_number: str | None
    track: str | None
    track_locked: bool
    degree_conflict: bool
    positions: list[dict]
    subjects: list[SubjectOut]
    hemis_linked: bool
    synced_at: datetime | None
    sync_error: str | None


class MyKpiSubItem(BaseModel):
    id: int
    letter: str | None
    label: str
    max_score: float
    per_author_cap: float | None
    awarded: float
    room: float
    # 25-band bandchalari uchun: qaysi rahbar beradi va uning izohi.
    leader_slot: str | None
    leader_comment: str | None


class MyKpiIndicator(BaseModel):
    id: int
    number: str | None
    name: str
    max_score: float
    awarded: float
    room: float
    split_by_authors: bool
    requires_file: bool
    # Bandga bitta umumiy hujjat yuklanadi; bular faqat nima yuklash mumkinligi haqida tavsiya.
    hints: list[str] = []
    sub_items: list[MyKpiSubItem]
    arizalar: list[ArizaOut]


class MyKpiCategory(BaseModel):
    id: int
    code: str | None
    name: str
    max_score: float
    awarded: float
    is_bonus: bool
    indicators: list[MyKpiIndicator]


class MyKpiOut(BaseModel):
    period: str
    profile: TeacherProfileOut
    template_name: str | None
    total_score: float
    total_max: float
    minimal_score: float | None
    performance_group: str | None
    result_approved: bool
    deadline: date | None
    can_submit: bool
    is_restricted: bool
    categories: list[MyKpiCategory]
    other_arizalar: list[ArizaOut]
    """Joriy jadvalda mos bandi yo'q (eski shablon yoki toifa almashgan) arizalar - faqat tarix."""
