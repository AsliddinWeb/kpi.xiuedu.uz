"""HEMIS REST API (server-server, statik token): xodim lavozimlari, darajasi va otadigan fanlari."""

import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.periods import academic_year_start, current_academic_year
from app.models.department import Department, DepartmentType
from app.models.position import Position
from app.models.teaching_subject import TeachingSubject
from app.models.user import AcademicDegree, User
from app.models.work_plan import WorkPlan, WorkPlanStatus
from app.services.audit import log_action
from app.services.duties import sync_duties
from app.services.photos import refresh_photo
from app.services.teacher import assign_template, is_teaching_position, normalize_title, person_name

logger = logging.getLogger(__name__)

PAGE_LIMIT = 200
MAX_PAGES = 20


class HemisRestError(Exception):
    """Raised when the HEMIS REST directory API call fails or isn't configured."""


def _classifier_name(value: Any) -> str | None:
    if isinstance(value, dict) and value.get("name"):
        return normalize_title(str(value["name"]))
    return None


def _payload(body: dict[str, Any]) -> dict[str, Any]:
    """HEMIS hujjatida `data` goh obyekt, goh bitta elementli ro'yxat - ikkalasini ham qabul qilamiz."""
    data = body.get("data")
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return next((e for e in data if isinstance(e, dict) and isinstance(e.get("items"), list)), {})
    return {}


def _get_all(path: str, params: dict[str, Any], timeout: float) -> list[dict[str, Any]]:
    if not settings.hemis_api_token:
        raise HemisRestError("HEMIS_API_TOKEN sozlanmagan")
    items: list[dict[str, Any]] = []
    for page in range(1, MAX_PAGES + 1):
        try:
            response = httpx.get(
                f"{settings.hemis_rest_base_url}{path}",
                params={**params, "page": page, "limit": PAGE_LIMIT},
                headers={"Authorization": f"Bearer {settings.hemis_api_token}", "Accept": "application/json"},
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            raise HemisRestError(f"HEMIS bilan aloqa yo'q: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise HemisRestError(f"HEMIS javobi: HTTP {response.status_code}")
        try:
            data = _payload(response.json())
        except ValueError as exc:
            raise HemisRestError("HEMIS javobini o'qib bo'lmadi") from exc
        items.extend(data.get("items") or [])
        pagination = data.get("pagination") or {}
        if isinstance(pagination, list):
            pagination = pagination[0] if pagination else {}
        if page >= int(pagination.get("pageCount") or 1):
            break
    return items


TEACHER, STAFF = "teacher", "employee"


def fetch_employee_rows(employee_id_number: str, timeout: float = 10) -> list[dict[str, Any]]:
    """Xodimning barcha ish o'rinlari. HEMIS har bir lavozim uchun alohida qator qaytaradi, bir odam
    ham o'qituvchi, ham xodim (masalan bo'lim boshlig'i) bo'lishi mumkin. Qaysi qator qaysi ro'yxatdan
    kelgani `_kind`da saqlanadi: profil ma'lumoti o'qituvchilik qatoridan olinadi."""
    rows: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    for kind in (TEACHER, STAFF):
        for row in _get_all("/v1/data/employee-list", {"type": kind, "search": employee_id_number}, timeout):
            # `search` o'xshashlik bo'yicha ham topadi, shuning uchun faqat aynan mos raqam olinadi.
            if str(row.get("employee_id_number")) != str(employee_id_number):
                continue
            key = (row.get("meta_id") or row.get("id"), _classifier_name(row.get("staffPosition")), _department_name(row))
            if key in seen:
                continue
            seen.add(key)
            rows.append({**row, "_kind": kind})
    return rows


# `image` - HEMIS o'zi kesgan 320px nusxa (/static/crop/...), doim mavjud. `image_full` - asl yuklangan
# fayl (/static/uploads/...), HEMIS serverida ko'pincha 404 qaytaradi. Shuning uchun avval `image`.
PHOTO_FIELDS = ("image", "image_full")


def photo_candidates(rows: list[dict[str, Any]]) -> list[str]:
    return list(dict.fromkeys(str(r[f]) for r in rows for f in PHOTO_FIELDS if r.get(f)))


def _department_name(row: dict[str, Any]) -> str | None:
    department = row.get("department")
    return normalize_title(department.get("name")) if isinstance(department, dict) and department.get("name") else None


def is_teacher_row(row: dict[str, Any]) -> bool:
    if row.get("_kind") == TEACHER:
        return True
    kind = (_classifier_name(row.get("employeeType")) or "").lower()
    return "o'qituvchi" in kind or "teacher" in kind or "преподав" in kind


def fetch_teaching_subjects(hemis_employee_id: str, education_year: int, timeout: float = 10) -> list[dict[str, Any]]:
    return _get_all(
        "/v1/data/employee-subject-list", {"_employee": hemis_employee_id, "_education_year": education_year}, timeout
    )


def refresh_plan_hours(db: Session, user: User, period: str, timeout: float = 10) -> None:
    """Ish rejadagi "bajarildi" ustuni: o'quv yili boshidan bugungacha o'tilgan soatlar, fan bo'yicha."""
    plan = db.scalar(select(WorkPlan).where(WorkPlan.user_id == user.id, WorkPlan.period == period))
    if plan is None or plan.status == WorkPlanStatus.closed:
        return  # qabul qilingan hisobotdagi soatlar keyin o'zgarmaydi
    if not user.hemis_id:
        raise HemisRestError("Xodimning HEMIS ID raqami yo'q")
    rows = _get_all(
        "/v1/data/teacher-workload", {"_employee": user.hemis_id, "_education_year": academic_year_start(period)}, timeout
    )
    hours: dict[str, float] = {}
    for row in rows:
        name = normalize_title(str((row.get("subject") or {}).get("name") or ""))
        if name:
            hours[name] = hours.get(name, 0) + float(row.get("total_hours") or 0)
    plan.hemis_hours, plan.hemis_hours_at = hours, datetime.now(timezone.utc)


def _is_active_row(row: dict[str, Any]) -> bool:
    return row.get("active") is not False


def _main_row(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Profil ma'lumoti olinadigan qator: avval faol o'qituvchilik qatori (KPI o'qituvchi faoliyatini
    baholaydi), keyin asosiy ish joyi, keyin birinchi faol qator."""
    def rank(row: dict[str, Any]) -> tuple[bool, bool, bool]:
        form = (_classifier_name(row.get("employmentForm")) or "").lower()
        return (not _is_active_row(row), not is_teacher_row(row), "asosiy" not in form)

    return sorted(rows, key=rank)[0]


def _degree(degree_name: str | None, rank_name: str | None) -> AcademicDegree:
    degree, rank = (degree_name or "").lower(), (rank_name or "").lower()
    if "professor" in rank:
        return AcademicDegree.professor
    if "dsc" in degree or degree.startswith("fan doktori") or "doktor nauk" in degree:
        return AcademicDegree.dsc
    if "dotsent" in rank:
        return AcademicDegree.dotsent
    if "phd" in degree or "falsafa" in degree or "nomzod" in degree:
        return AcademicDegree.phd
    return AcademicDegree.none


_DEPARTMENT_TYPES = (("kafedra", DepartmentType.kafedra), ("fakultet", DepartmentType.faculty))


def _sync_department(db: Session, data: Any) -> Department | None:
    if not isinstance(data, dict) or not data.get("name"):
        return None
    name, hemis_id = normalize_title(str(data["name"])), str(data["id"]) if data.get("id") is not None else None
    department = db.scalar(select(Department).where(Department.hemis_id == hemis_id)) if hemis_id else None
    if department is None:
        department = db.scalar(
            select(Department).where(func.lower(Department.name) == name.lower(), Department.hemis_id.is_(None))
        )
    if department is None:
        type_text = f"{_classifier_name(data.get('structureType')) or ''} {name}".lower()
        kind = next((t for word, t in _DEPARTMENT_TYPES if word in type_text), DepartmentType.administrative)
        department = Department(name=name, department_type=kind)
        db.add(department)
    department.hemis_id = hemis_id or department.hemis_id
    department.name = name
    parent_id = data.get("parent")
    if parent_id and department.parent_department_id is None:
        parent = db.scalar(select(Department).where(Department.hemis_id == str(parent_id)))
        if parent is not None and parent is not department:
            department.parent_department_id = parent.id
    db.flush()
    return department


def _sync_position(db: Session, department: Department, title: str) -> Position:
    position = db.scalar(
        select(Position).where(Position.department_id == department.id, func.lower(Position.title) == title.lower())
    )
    if position is None:
        # Minimal ball me'yori lavozim nomiga bog'liq - boshqa kafedradagi shu lavozimdan olinadi.
        sample = db.scalar(
            select(Position).where(func.lower(Position.title) == title.lower(), Position.minimal_score.is_not(None))
        )
        position = Position(
            department_id=department.id, title=title,
            minimal_score=sample.minimal_score if sample else None, bonus_fund=sample.bonus_fund if sample else None,
        )
        db.add(position)
        db.flush()
    return position


_TRACKED = (
    "full_name", "department_id", "position_id", "academic_degree", "hemis_academic_degree_name",
    "hemis_academic_rank_name", "hemis_staff_position_name", "hemis_employment_status_name",
)


def apply_employee_rows(db: Session, user: User, rows: list[dict[str, Any]]) -> dict[str, list]:
    """HEMIS ma'lumotini ko'chiradi va o'zgargan maydonlarni qaytaradi: {maydon: [eski, yangi]}."""
    before = {f: getattr(user, f) for f in _TRACKED}
    active_rows = [r for r in rows if _is_active_row(r)] or rows
    main = _main_row(rows)

    if main.get("id") is not None:
        user.hemis_id = str(main["id"])
    if main.get("full_name"):
        user.full_name = person_name(str(main["full_name"]))
    # Rasm odamga tegishli, lekin ba'zi qatorlarda bo'sh keladi: avval asosiy qatordan, keyin boshqalaridan.
    user.hemis_image_url = next(iter(photo_candidates([main, *rows])), user.hemis_image_url)
    user.hemis_academic_degree_name = _classifier_name(main.get("academicDegree"))
    user.hemis_academic_rank_name = _classifier_name(main.get("academicRank"))
    user.hemis_staff_position_name = _classifier_name(main.get("staffPosition"))
    user.hemis_employment_status_name = _classifier_name(main.get("employeeStatus"))
    user.academic_degree = _degree(user.hemis_academic_degree_name, user.hemis_academic_rank_name)

    department = _sync_department(db, main.get("department"))
    if department is not None:
        user.hemis_department_name = department.name
        user.department_id = department.id
        if user.hemis_staff_position_name:
            user.position_id = _sync_position(db, department, user.hemis_staff_position_name).id

    positions = []
    for row in active_rows:
        title = _classifier_name(row.get("staffPosition"))
        row_department = row.get("department") if isinstance(row.get("department"), dict) else {}
        positions.append({
            "position": title,
            "department": normalize_title(row_department.get("name")) or None,
            "form": _classifier_name(row.get("employmentForm")),
            "rate": _classifier_name(row.get("employmentStaff")),
            "is_teaching": is_teaching_position(title) or is_teacher_row(row),
            "kind": TEACHER if is_teacher_row(row) else STAFF,
            "active": _is_active_row(row),
        })
    user.hemis_positions = positions

    def plain(value):
        return value.value if isinstance(value, AcademicDegree) else value

    return {
        f: [plain(before[f]), plain(getattr(user, f))] for f in _TRACKED if before[f] != getattr(user, f)
    }


def apply_subjects(db: Session, user: User, rows: list[dict[str, Any]], period: str) -> int:
    """Dars jadvalidagi qatorlarni fan + semestr bo'yicha jamlaydi."""
    merged: dict[tuple[str, str], TeachingSubject] = {}
    for row in rows:
        subject = row.get("subject") or {}
        if not subject.get("name"):
            continue
        semester = _classifier_name(row.get("semester")) or ""
        key = (str(subject.get("id") or subject["name"]), semester)
        item = merged.get(key)
        if item is None:
            item = merged[key] = TeachingSubject(
                user_id=user.id, education_year=period, hemis_subject_id=key[0][:64],
                name=normalize_title(str(subject["name"]))[:500], code=subject.get("code"), semester=semester or None,
                training_types=[], groups=[], lessons_count=0,
            )
        item.lessons_count += 1
        for attr, value in (("training_types", row.get("trainingType")), ("groups", row.get("group"))):
            name = _classifier_name(value)
            if name and name not in getattr(item, attr):
                getattr(item, attr).append(name)
    db.execute(delete(TeachingSubject).where(TeachingSubject.user_id == user.id, TeachingSubject.education_year == period))
    db.add_all(merged.values())
    return len(merged)


def sync_user(db: Session, user: User, *, timeout: float = 10, actor_id: int | None = None) -> dict[str, list]:
    """Bitta xodimni HEMIS bilan to'liq moslaydi. Commit chaqiruvchi zimmasida."""
    if not user.hemis_employee_id_number:
        raise HemisRestError("Xodimning HEMIS ID raqami yo'q")
    rows = fetch_employee_rows(user.hemis_employee_id_number, timeout)
    if not rows:
        raise HemisRestError("Xodim HEMIS'da topilmadi")

    changes = apply_employee_rows(db, user, rows)
    period = current_academic_year()
    has_subjects = False
    if user.hemis_id:
        has_subjects = apply_subjects(
            db, user, fetch_teaching_subjects(user.hemis_id, academic_year_start(period), timeout), period
        ) > 0
        try:
            refresh_plan_hours(db, user, period, timeout)
        except HemisRestError as exc:  # soatlar ikkinchi darajali: profil yangilanishini to'xtatmaydi
            logger.warning("HEMIS yuklamasi olinmadi (user=%s): %s", user.id, exc)
    # Ishlamagani tashlab ketiladi; oxirgi zaxira - HEMIS'ga kirishdagi profil rasmi (120px)
    refresh_photo(db, user, [*photo_candidates([_main_row(rows), *rows]), user.hemis_picture_url], timeout=min(timeout, 8))
    user.hemis_rest_synced_at = datetime.now(timezone.utc)
    user.hemis_sync_error = None
    db.flush()
    assign_template(db, user, has_subjects=has_subjects)
    sync_duties(db, user)
    if changes or actor_id:
        log_action(db, actor_id or user.id, "hemis_sync", "user", user.id, details={"changes": changes})
    return changes


def try_sync_user(db: Session, user: User, *, timeout: float = 10) -> bool:
    """Kirish paytida: HEMIS REST ishlamasa ham foydalanuvchi tizimga kira olishi kerak."""
    try:
        with db.begin_nested():
            sync_user(db, user, timeout=timeout)
        return True
    except HemisRestError as exc:
        user.hemis_sync_error = str(exc)[:300]
        logger.warning("HEMIS sinxronlash bajarilmadi (user=%s): %s", user.id, exc)
        return False
