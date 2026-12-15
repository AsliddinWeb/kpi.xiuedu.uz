"""Rolni HEMIS xodimlar bo'limidagi lavozimdan avtomatik aniqlash.

Manba - server kaliti bilan olinadigan xodimlar ro'yxati (hemis_rest.py): uni xodimning o'zi o'zgartira olmaydi.
Administrator rollari bu yerdan hech qachon berilmaydi. `role_locked` - rolni administrator qo'lda belgilagan,
avtomatika tegmaydi."""

import re

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models.category_responsible import CategoryResponsible
from app.models.department import Department, DepartmentType
from app.models.user import AuthProvider, User, UserRole
from app.nizom.definition import INTERNATIONAL, METHODICAL, SCIENCE, SOCIAL
from app.services import sessions
from app.services.audit import log_action
from app.services.notifications import notify, user_ids_with_roles


# Ikki bosqichli nazorat: ball qo'yuvchi (sifat bo'limi), akt va natijani tasdiqlovchi (administrator) va rektor
# yo'nalish mas'uli bo'lmaydi.
RESPONSIBLE_ROLES = {
    UserRole.employee, UserRole.manager, UserRole.prorektor_birinchi, UserRole.prorektor_oquv, UserRole.prorektor_xalqaro,
}


def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


_DEPUTY = _rx(r"o.?rinbosar|yordamchi|maslahatchi|kotib|заместител|помощник|советник|секретар")
_PROREKTOR = _rx(r"prorektor|проректор")
# Faqat alohida so'z: "Direktor"/"Директор" ham "rektor" bilan tugaydi, lekin rektor emas.
_RECTOR = _rx(r"\brektori?\b|\bректора?\b")
# Nizomdagi 3 ta prorektor. Tartib muhim: "birinchi prorektor" nomida boshqa yo'nalish ham yozilgan bo'lishi mumkin.
_PROREKTOR_KINDS = (
    (_rx(r"birinchi|первый"), UserRole.prorektor_birinchi),
    (_rx(r"xalqaro|ilmiy|международн|научн"), UserRole.prorektor_xalqaro),
    (_rx(r"o.?quv|учебн"), UserRole.prorektor_oquv),
)
_HEAD = _rx(r"mudiri?\b|\bdekani?\b|boshlig.?i?\b|\bdirektori?\b|заведующ|декан|начальник|директор")
_ACADEMIC_UNIT = _rx(r"kafedra|fakultet|dekan|кафедр|факультет|декан")
_QUALITY_UNIT = _rx(r"sifat.*nazorat|nazorat.*sifat|контрол.*качеств")
_DIRECTION_UNITS = (
    (_rx(r"ma.?naviy|духовн"), SOCIAL),
    (_rx(r"xalqaro|международн"), INTERNATIONAL),
    (_rx(r"uslubiy|методическ"), METHODICAL),
    (_rx(r"\bilmiy|научн"), SCIENCE),
)


def _active_jobs(user: User) -> list[tuple[str, str]]:
    return [(p.get("position") or "", p.get("department") or "") for p in user.hemis_positions or [] if p.get("active", True)]


def _is_head(title: str) -> bool:
    return bool(_HEAD.search(title)) and not _DEPUTY.search(title)


def _leads_kpi_unit(title: str, unit: str) -> bool:
    """Kafedra, fakultet yoki Nizom yo'nalishiga javob beradigan bo'lim. Ombor mudiri bu yerga kirmaydi."""
    text = f"{title} {unit}"
    return _is_head(title) and (bool(_ACADEMIC_UNIT.search(text)) or any(rule.search(unit) for rule, _ in _DIRECTION_UNITS))


def role_from_jobs(jobs: list[tuple[str, str]]) -> UserRole:
    """Bir necha lavozimi bo'lsa, eng yuqori vakolatlisi olinadi. Dars berishi bunga bog'liq emas."""
    found = set()
    for title, unit in jobs:
        if _DEPUTY.search(title):
            continue
        if _PROREKTOR.search(title):
            found.add(next((role for rule, role in _PROREKTOR_KINDS if rule.search(title)), None))
        elif _RECTOR.search(title):
            found.add(UserRole.rector)
        elif _QUALITY_UNIT.search(unit):
            found.add(UserRole.quality_control)
        elif _leads_kpi_unit(title, unit):
            found.add(UserRole.manager)
    order = (UserRole.rector, *(role for _, role in _PROREKTOR_KINDS), UserRole.quality_control, UserRole.manager)
    return next((role for role in order if role in found), UserRole.employee)


def needs_direction(user: User) -> bool:
    """HEMIS'da shunchaki "Prorektor" deb yozilgan: Nizomdagi uchtadan qaysi biri ekanini administrator belgilaydi."""
    return (
        user.role == UserRole.employee and not user.role_locked
        and any(_PROREKTOR.search(title) and not _DEPUTY.search(title) for title, _ in _active_jobs(user))
    )


def _directions(db: Session, user: User) -> set[str]:
    """Yo'nalishga javob beradigan bo'lim (kafedra emas) boshlig'i o'sha yo'nalish mas'uli bo'ladi."""
    found = set()
    for title, unit in _active_jobs(user):
        department = db.scalar(select(Department).where(Department.name == unit)) if unit and _is_head(title) else None
        if department is None or department.department_type != DepartmentType.administrative or _QUALITY_UNIT.search(unit):
            continue
        code = next((code for rule, code in _DIRECTION_UNITS if rule.search(unit)), None)
        if code:
            found.add(code)
    return found


def _headed_departments(db: Session, user: User) -> list[int]:
    units = [unit for title, unit in _active_jobs(user) if unit and _is_head(title)]
    return list(db.scalars(select(Department.id).where(Department.name.in_(units))).all())


def _link_team(db: Session, user: User) -> None:
    """Rahbari belgilanmagan o'qituvchi kafedra mudiriga biriktiriladi. Qo'lda belgilangan rahbarga tegilmaydi."""
    if user.role == UserRole.manager and not user.role_locked:
        db.execute(
            update(User).where(
                User.department_id.in_(_headed_departments(db, user)), User.manager_id.is_(None), User.id != user.id,
                User.is_teacher.is_(True), User.role == UserRole.employee,
            ).values(manager_id=user.id)
        )
    elif user.role == UserRole.employee and user.is_teacher and user.manager_id is None and user.department_id:
        for head in db.scalars(select(User).where(
            User.role == UserRole.manager, User.is_active.is_(True), User.hemis_positions.is_not(None), User.id != user.id
        ).order_by(User.id)).all():
            if user.department_id in _headed_departments(db, head):
                user.manager_id = head.id
                break


def sync_duties(db: Session, user: User) -> None:
    """Rol, yo'nalish mas'ulligi va jamoani lavozimga moslaydi."""
    # Faqat HEMIS orqali kirib shaxsi tasdiqlangan odamga: aks holda administrator o'zi ochgan hisobga
    # birovning HEMIS raqamini yozib, uning vakolatini olishi mumkin edi.
    if user.auth_provider != AuthProvider.hemis:
        return
    if not user.role_locked:
        old, new = user.role, role_from_jobs(_active_jobs(user))
        if old != new:
            user.role = new
            sessions.revoke_all(db, user.id)
            if old == UserRole.manager:
                db.execute(update(User).where(User.manager_id == user.id).values(manager_id=None))
            log_action(db, None, "auto_role", "user", user.id, details={
                "before": old.value, "after": new.value, "positions": [title for title, _ in _active_jobs(user)],
            })
            notify(
                db, user_ids_with_roles(db, UserRole.super_admin, UserRole.admin), "role_assigned",
                {"name": user.full_name, "role": new.value}, f"/dashboard/employees/{user.id}",
            )
        elif user.last_login_at is None and needs_direction(user):
            notify(
                db, user_ids_with_roles(db, UserRole.super_admin, UserRole.admin), "role_needed",
                {"name": user.full_name}, f"/dashboard/employees/{user.id}",
            )

        wanted = _directions(db, user) if user.role in RESPONSIBLE_ROLES else set()
        rows = db.scalars(select(CategoryResponsible).where(CategoryResponsible.user_id == user.id)).all()
        # Bo'shagan yo'nalish olib tashlanadi; mas'ul yo'q yo'nalishga bo'lim boshlig'i o'zi biriktiriladi.
        stale = [r.id for r in rows if r.from_hemis and r.category_code not in wanted]
        if stale:
            db.execute(delete(CategoryResponsible).where(CategoryResponsible.id.in_(stale)))
        taken = set(db.scalars(select(CategoryResponsible.category_code)).all())
        added = wanted - taken
        db.add_all(CategoryResponsible(category_code=code, user_id=user.id, from_hemis=True) for code in added)
        if stale or added:
            log_action(db, None, "auto_responsible", "user", user.id, details={"directions": sorted(wanted)})
    db.flush()
    _link_team(db, user)


def has_duty(db: Session, user: User) -> bool:
    """Tizimda biror ishi bormi. Yo'q bo'lsa (masalan, hisobchi) kirish ham kerak emas."""
    return (
        user.is_teacher or user.role != UserRole.employee or user.role_locked or needs_direction(user)
        or db.scalar(select(CategoryResponsible.id).where(CategoryResponsible.user_id == user.id).limit(1)) is not None
    )
