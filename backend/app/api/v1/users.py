import io
import secrets
from datetime import datetime, timezone

import openpyxl
from openpyxl.styles import Font
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import MONITOR_ROLES, get_current_user, require_role
from app.core.i18n import get_locale, t
from app.core.rate_limit import limiter, user_or_ip
from app.core.security import hash_password, password_problem, verify_password
from app.db.session import get_db
from app.models.category_responsible import CategoryResponsible
from app.models.department import Department
from app.models.position import Position
from app.models.user import AcademicDegree, User, UserRole
from app.models.user_photo import UserPhoto
from app.schemas.auth import PasswordChange, UserOut, UserPreferencesUpdate
from app.schemas.employee import (
    PRIVILEGED_ROLES,
    EmployeeCreate,
    EmployeeUpdate,
    ImportRowResult,
    ImportSummary,
    PasswordResetOut,
    RestrictRequest,
)
from app.services import duties, hemis_rest, sessions
from app.services.audit import log_action
from app.services.notifications import settle
from app.services.teacher import assign_template

router = APIRouter(prefix="/users", tags=["users"])

IMPORT_REQUIRED_COLUMNS = {"email", "full_name", "role"}
# Namuna fayli o'zbekcha; eski inglizcha sarlavhali fayllar ham qabul qilinadi.
IMPORT_HEADERS = {
    "email": "Elektron pochta", "full_name": "F.I.Sh.", "role": "Rol", "department": "Bo'linma",
    "position": "Lavozim", "manager_email": "Rahbar pochtasi",
}
IMPORT_ROLES = {"xodim": "employee", "rahbar": "manager"}
MAX_IMPORT_SIZE = 5 * 1024 * 1024


def _check_password(password: str, locale: str, *identity: str | None) -> None:
    problem = password_problem(password, *identity)
    if problem:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t(problem, locale))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _department_and_descendant_ids(db: Session, department_id: int) -> list[int]:
    """A department plus every descendant (e.g. a faculty plus all of its kafedras)."""
    all_departments = db.scalars(select(Department)).all()
    children_by_parent: dict[int, list[int]] = {}
    for d in all_departments:
        if d.parent_department_id is not None:
            children_by_parent.setdefault(d.parent_department_id, []).append(d.id)

    ids = [department_id]
    frontier = [department_id]
    while frontier:
        current = frontier.pop()
        for child_id in children_by_parent.get(current, []):
            if child_id not in ids:
                ids.append(child_id)
                frontier.append(child_id)
    return ids


@router.get("", response_model=list[UserOut])
def list_users(
    faculty_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    if current_user.role in MONITOR_ROLES:
        query = select(User)
        if faculty_id is not None:
            department_ids = _department_and_descendant_ids(db, faculty_id)
            query = query.where(User.department_id.in_(department_ids))
        users = db.scalars(query).all()
    elif current_user.role == UserRole.manager:
        users = db.scalars(
            select(User).where((User.manager_id == current_user.id) | (User.id == current_user.id))
        ).all()
    else:
        users = [current_user]

    return [UserOut.model_validate(u) for u in users]


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    if payload.theme_preference is not None:
        current_user.theme_preference = payload.theme_preference
    if payload.sidebar_collapsed is not None:
        current_user.sidebar_collapsed = payload.sidebar_collapsed
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.patch("/me/password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute", key_func=user_or_ip)
def change_own_password(
    payload: PasswordChange,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    locale = get_locale(request)
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("incorrect_current_password", locale))

    _check_password(payload.new_password, locale, current_user.email, current_user.full_name)
    if verify_password(payload.new_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("password_same_as_old", locale))

    current_user.password_hash = hash_password(payload.new_password)
    current_user.password_changed_at = _now()
    current_user.must_change_password = False
    sessions.revoke_all(db, current_user.id, except_id=request.state.session_id)
    log_action(db, current_user.id, "change_password", "user", current_user.id)
    db.commit()


@router.post("/me/hemis-sync", response_model=UserOut)
@limiter.limit("5/minute", key_func=user_or_ip)
def sync_me_from_hemis(
    request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> UserOut:
    """O'qituvchi o'z ma'lumotini HEMIS'dan hozir yangilaydi (kirishda bu avtomatik bajariladi)."""
    return _hemis_sync(db, current_user, current_user, get_locale(request))


def _validate_assignment(
    db: Session,
    locale: str,
    department_id: int | None,
    position_id: int | None,
    manager_id: int | None,
) -> None:
    if department_id is not None and db.get(Department, department_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("department_not_found", locale))

    if position_id is not None:
        position = db.get(Position, position_id)
        if position is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("position_not_found", locale))
        if department_id is not None and position.department_id != department_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=t("position_department_mismatch", locale)
            )

    if manager_id is not None and db.get(User, manager_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("manager_not_found", locale))


def _check_hemis_number(db: Session, number: str | None, locale: str, user_id: int | None = None) -> None:
    if number and db.scalar(select(User.id).where(User.hemis_employee_id_number == number, User.id != (user_id or 0))):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=t("hemis_number_taken", locale))


def _hemis_sync(db: Session, user: User, actor: User, locale: str) -> UserOut:
    if not user.hemis_employee_id_number:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("hemis_sync_no_identifier", locale))
    try:
        hemis_rest.sync_user(db, user, actor_id=actor.id)
    except hemis_rest.HemisRestError as exc:
        db.rollback()
        user = db.get(User, user.id)
        user.hemis_sync_error = str(exc)[:300]
        db.commit()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> UserOut:
    locale = get_locale(request)

    if payload.role in PRIVILEGED_ROLES and current_user.role != UserRole.super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))

    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("email_already_exists", locale))

    _validate_assignment(db, locale, payload.department_id, payload.position_id, payload.manager_id)
    _check_password(payload.password, locale, email, payload.full_name)
    _check_hemis_number(db, payload.hemis_employee_id_number, locale)

    user = User(
        email=email,
        must_change_password=True,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole(payload.role),
        role_locked=payload.role != "employee",
        department_id=payload.department_id,
        position_id=payload.position_id,
        manager_id=payload.manager_id,
        is_teacher=bool(payload.is_teacher),
        hemis_employee_id_number=payload.hemis_employee_id_number,
        academic_degree=AcademicDegree(payload.academic_degree),
        bonus_fund_override=payload.bonus_fund_override,
    )
    db.add(user)
    db.flush()
    assign_template(db, user)
    log_action(db, current_user.id, "create", "user", user.id, details={"role": payload.role})
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/import-template")
def download_import_template(
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> StreamingResponse:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Xodimlar"
    sheet.append(list(IMPORT_HEADERS.values()))
    sheet.append(["aziza@example.com", "Aziza Karimova", "Xodim", "Matematika kafedrasi", "Dotsent", "mudir@example.com"])
    for column in "ABCDEF":
        sheet[f"{column}1"].font = Font(bold=True)
        sheet.column_dimensions[column].width = 26

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=xodimlar_shablon.xlsx"},
    )


@router.post("/import", response_model=ImportSummary)
async def import_employees(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> ImportSummary:
    locale = get_locale(request)

    raw = await file.read(MAX_IMPORT_SIZE + 1)
    if len(raw) > MAX_IMPORT_SIZE:
        raise HTTPException(status_code=413, detail=t("file_too_large", locale))
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
        sheet = workbook.active
        sheet_rows = sheet.iter_rows(values_only=True)
        header_row = next(sheet_rows)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("excel_unreadable", locale))

    plain = str.maketrans("\u2018\u2019\u02bb\u02bc`", "'''''")
    known = {title.lower(): key for key, title in IMPORT_HEADERS.items()}
    header_index = {
        known.get(str(name).translate(plain).strip().lower(), str(name).strip().lower()): idx for idx, name in enumerate(header_row) if name is not None
    }
    if not IMPORT_REQUIRED_COLUMNS.issubset(header_index.keys()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("excel_missing_columns", locale))

    def cell(row: tuple, column: str) -> str:
        idx = header_index.get(column)
        if idx is None or idx >= len(row) or row[idx] is None:
            return ""
        return str(row[idx]).strip()

    departments_by_name = {d.name.strip().lower(): d for d in db.scalars(select(Department)).all()}
    positions_by_key = {
        (p.department_id, p.title.strip().lower()): p for p in db.scalars(select(Position)).all()
    }

    results: list[ImportRowResult] = []
    created_count = 0

    for index, raw_row in enumerate(sheet_rows, start=2):
        if raw_row is None or all(value is None for value in raw_row):
            continue
        row = {
            "email": cell(raw_row, "email"),
            "full_name": cell(raw_row, "full_name"),
            "role": cell(raw_row, "role"),
            "department": cell(raw_row, "department"),
            "position": cell(raw_row, "position"),
            "manager_email": cell(raw_row, "manager_email"),
        }
        email = (row.get("email") or "").strip().lower()
        full_name = (row.get("full_name") or "").strip()
        role_raw = (row.get("role") or "").strip().lower()
        role_raw = IMPORT_ROLES.get(role_raw, role_raw)
        department_name = (row.get("department") or "").strip()
        position_title = (row.get("position") or "").strip()
        manager_email = (row.get("manager_email") or "").strip().lower()

        if "@" not in email or not full_name or max(len(email), len(full_name)) > 255:
            results.append(ImportRowResult(row=index, email=email, status="error", error=t("row_missing_required_fields", locale)))
            continue

        if role_raw not in ("manager", "employee"):
            results.append(ImportRowResult(row=index, email=email, status="error", error=t("invalid_role", locale)))
            continue

        if db.scalar(select(User).where(User.email == email)) is not None:
            results.append(
                ImportRowResult(row=index, email=email, status="error", error=t("email_already_exists", locale))
            )
            continue

        department_id = None
        if department_name:
            department = departments_by_name.get(department_name.lower())
            if department is None:
                results.append(
                    ImportRowResult(row=index, email=email, status="error", error=t("department_not_found", locale))
                )
                continue
            department_id = department.id

        position_id = None
        if position_title:
            position = positions_by_key.get((department_id, position_title.lower())) if department_id else None
            if position is None:
                results.append(
                    ImportRowResult(row=index, email=email, status="error", error=t("position_not_found", locale))
                )
                continue
            position_id = position.id

        manager_id = None
        if manager_email:
            manager = db.scalar(select(User).where(User.email == manager_email))
            if manager is None:
                results.append(
                    ImportRowResult(row=index, email=email, status="error", error=t("manager_not_found", locale))
                )
                continue
            manager_id = manager.id

        temporary_password = _temporary_password()
        user = User(
            email=email,
            password_hash=hash_password(temporary_password),
            must_change_password=True,
            full_name=full_name,
            role=UserRole(role_raw),
            role_locked=role_raw != "employee",
            department_id=department_id,
            position_id=position_id,
            manager_id=manager_id,
        )
        db.add(user)
        db.flush()
        assign_template(db, user)
        log_action(db, current_user.id, "create", "user", user.id)

        created_count += 1
        results.append(
            ImportRowResult(row=index, email=email, status="created", temporary_password=temporary_password)
        )

    db.commit()

    return ImportSummary(total=len(results), created=created_count, failed=len(results) - created_count, results=results)


@router.patch("/{user_id}", response_model=UserOut)
def update_employee(
    user_id: int,
    payload: EmployeeUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> UserOut:
    locale = get_locale(request)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", locale))

    target_is_privileged = user.role.value in PRIVILEGED_ROLES or user.role == UserRole.super_admin
    new_role_is_privileged = payload.role is not None and payload.role in PRIVILEGED_ROLES
    if (target_is_privileged or new_role_is_privileged) and current_user.role != UserRole.super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))

    _validate_assignment(db, locale, payload.department_id, payload.position_id, payload.manager_id)
    if payload.manager_id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("manager_self", locale))

    before = {"role": user.role.value, "is_active": user.is_active, "kpi_track": user.kpi_track}
    fields_set = payload.model_fields_set
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role_locked = payload.role != "auto"
        if user.role_locked:
            user.role = UserRole(payload.role)
    if "department_id" in fields_set:
        user.department_id = payload.department_id
    if "position_id" in fields_set:
        user.position_id = payload.position_id
    if "manager_id" in fields_set:
        user.manager_id = payload.manager_id
    if payload.academic_degree is not None:
        user.academic_degree = AcademicDegree(payload.academic_degree)
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if "bonus_fund_override" in fields_set:
        user.bonus_fund_override = payload.bonus_fund_override

    relinked = "hemis_employee_id_number" in fields_set and payload.hemis_employee_id_number != user.hemis_employee_id_number
    if relinked:
        _check_hemis_number(db, payload.hemis_employee_id_number, locale, user.id)
        # Boshqa odamga bog'lanadi: eski HEMIS hisobi endi bu yerga kira olmaydi.
        user.hemis_employee_id_number = payload.hemis_employee_id_number
        user.hemis_uuid = user.hemis_positions = None
    if payload.is_teacher is not None and not user.hemis_positions:
        user.is_teacher = payload.is_teacher
    if payload.kpi_track is not None:
        user.track_locked = payload.kpi_track != "auto"
        if user.track_locked:
            user.kpi_track = payload.kpi_track
            user.is_teacher = True
    db.flush()
    assign_template(db, user)
    duties.sync_duties(db, user)
    if user.role not in duties.RESPONSIBLE_ROLES:
        # Ball qo'yuvchi yoki tasdiqlovchi xulosa bera olmaydi: eski biriktiruvi ham bekor bo'ladi.
        db.execute(delete(CategoryResponsible).where(CategoryResponsible.user_id == user.id))
    after = {"role": user.role.value, "is_active": user.is_active, "kpi_track": user.kpi_track}
    if payload.role is not None or not user.is_active:
        settle(db, ["role_needed", "duty_needed"], f"/dashboard/employees/{user.id}")
    if before["role"] != after["role"] or not user.is_active or relinked:
        # Huquqi o'zgargan odam yangi huquq bilan qaytadan kiradi.
        sessions.revoke_all(db, user.id)
    log_action(db, current_user.id, "update", "user", user.id, details={"before": before, "after": after})
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


def _temporary_password() -> str:
    # Parol siyosatidagi barcha belgi turlari bo'lishi kafolatlanadi.
    return f"{secrets.token_urlsafe(12)}-Kp7"


def _manageable_target(db: Session, user_id: int, current_user: User, locale: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", locale))
    privileged = user.role.value in PRIVILEGED_ROLES or user.role == UserRole.super_admin
    if user.id == current_user.id or (privileged and current_user.role != UserRole.super_admin):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))
    return user


@router.post("/{user_id}/reset-password", response_model=PasswordResetOut)
def reset_password(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> PasswordResetOut:
    """Vaqtinchalik parol: foydalanuvchi birinchi kirishda almashtirishga majbur."""
    user = _manageable_target(db, user_id, current_user, get_locale(request))
    if user.auth_provider == "hemis":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("hemis_account_no_password", get_locale(request)))
    password = _temporary_password()
    user.password_hash = hash_password(password)
    user.password_changed_at = _now()
    user.must_change_password = True
    user.failed_login_count = 0
    user.locked_until = None
    sessions.revoke_all(db, user.id)
    log_action(db, current_user.id, "reset_password", "user", user.id)
    db.commit()
    return PasswordResetOut(temporary_password=password)


@router.post("/{user_id}/reset-totp", status_code=status.HTTP_204_NO_CONTENT)
def reset_totp(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin")),
) -> None:
    """Telefonini yo'qotgan foydalanuvchining 2FA'sini o'chirish (faqat bosh administrator)."""
    user = _manageable_target(db, user_id, current_user, get_locale(request))
    user.totp_enabled = False
    user.totp_secret_enc = user.totp_last_step = None
    sessions.revoke_all(db, user.id)
    log_action(db, current_user.id, "reset_totp", "user", user.id)
    db.commit()


@router.get("/removed", response_model=list[UserOut])
def list_removed_users(
    current_user: User = Depends(require_role("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    users = db.scalars(select(User).where(User.is_active.is_(False))).all()
    return [UserOut.model_validate(u) for u in users]


@router.get("/{user_id}/photo")
def get_photo(
    user_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Xodim rasmi (HEMIS'dan olingan nusxa). Rasm reyting va ro'yxatlarda ko'rinadi, shuning uchun
    tizimga kirgan har bir foydalanuvchiga ochiq; tizimdan tashqariga berilmaydi."""
    photo = db.get(UserPhoto, user_id)
    owner = db.get(User, user_id)
    if photo is None or owner is None or not owner.photo_version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", get_locale(request)))
    etag = f'"{owner.photo_version}"'
    headers = {"ETag": etag, "Cache-Control": "private, max-age=604800"}  # manzilda ?v= bor: rasm o'zgarsa manzil ham o'zgaradi
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(content=photo.content, media_type="image/jpeg", headers=headers)


@router.get("/{user_id}", response_model=UserOut)
def get_employee(
    user_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    locale = get_locale(request)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", locale))
    is_self = current_user.id == user.id
    is_admin = current_user.role in MONITOR_ROLES
    is_own_report = current_user.role == UserRole.manager and user.manager_id == current_user.id
    if not (is_self or is_admin or is_own_report):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))
    return UserOut.model_validate(user)


@router.post("/{user_id}/hemis-sync", response_model=UserOut)
def sync_employee_from_hemis(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> UserOut:
    """Pulls fresh data for this one employee from HEMIS's server-side REST
    directory (separate token from the OAuth login flow - see
    app/services/hemis_rest.py). Works for any employee with a known
    `hemis_employee_id_number`, regardless of whether they've logged in via
    HEMIS themselves recently."""
    locale = get_locale(request)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", locale))
    return _hemis_sync(db, user, current_user, locale)


@router.patch("/{user_id}/restrict", response_model=UserOut)
def set_restriction(
    user_id: int,
    payload: RestrictRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> UserOut:
    locale = get_locale(request)
    user = _manageable_target(db, user_id, current_user, locale)

    user.is_restricted = payload.is_restricted
    log_action(db, current_user.id, "restrict" if payload.is_restricted else "unrestrict", "user", user.id)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/{user_id}/restore", response_model=UserOut)
def restore_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> UserOut:
    locale = get_locale(request)
    user = _manageable_target(db, user_id, current_user, locale)

    user.is_active = True
    user.failed_login_count = 0
    user.locked_until = None
    log_action(db, current_user.id, "restore", "user", user.id)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
