"""O'qituvchi toifasini (darajali/darajasiz) aniqlash va Nizom jadvalini avtomatik biriktirish."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.periods import current_academic_year
from app.models.ariza import Ariza
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.position import Position
from app.models.user import AcademicDegree, User
from app.services.audit import log_action
from app.services.notifications import notify
from app.services.nizom_templates import ensure_templates

# Darajasiz jadval faqat assistent va stajyor o'qituvchilarga; qolgan barcha o'qituvchilar - darajali.
# HEMIS'da yozilishi har xil: Stajyor, Stajer, Stajor, Stajiyor, Стажёр, Стажер; Assistent, Asistent, Assistant.
_UNTITLED_WORDS = r"as+is+t[ae]nt|staj[a-z]{0,3}r\b|ас+ис+т[еа]нт|стаж[а-яё]{0,3}р\b"
_UNTITLED = re.compile(_UNTITLED_WORDS, re.IGNORECASE)
_TEACHING = re.compile(
    _UNTITLED_WORDS + r"|o.?qituvchi|dotsent|professor|kafedra mudiri|"
    r"преподаватель|доцент|профессор|заведующий кафедрой|ўқитувчи|ўқитувчиси",
    re.IGNORECASE,
)
_APOSTROPHES = str.maketrans({c: "'" for c in "‘’ʻʼ`´"})


def normalize_title(title: str | None) -> str:
    return " ".join((title or "").translate(_APOSTROPHES).split())


def person_name(name: str | None) -> str:
    """HEMIS ism-sharifni bosh harflarda beradi: KARIMOVA O'G'ILOY ALI QIZI -> Karimova O'g'iloy Ali qizi."""
    text = normalize_title(name)
    if not text.isupper():
        return text
    words = ["-".join(part.capitalize() for part in word.split("-")) for word in text.split()]
    return " ".join(w.lower() if i and w.lower() in ("qizi", "o'g'li", "ogli", "o'gli", "kizi", "ugli") else w for i, w in enumerate(words))


def is_teaching_position(title: str | None) -> bool:
    return bool(_TEACHING.search(normalize_title(title)))


def is_untitled_position(title: str | None) -> bool:
    return bool(_UNTITLED.search(normalize_title(title)))


def _teaching_titles(db: Session, user: User) -> list[str]:
    titles = [p.get("position") for p in (user.hemis_positions or []) if p.get("is_teaching")]
    if titles:
        return titles
    position = db.get(Position, user.position_id) if user.position_id else None
    fallback = user.hemis_staff_position_name or (position.title if position else None)
    return [fallback] if is_teaching_position(fallback) else []


def detect_track(db: Session, user: User) -> str:
    titles = _teaching_titles(db, user)
    # Bir nechta lavozimda dars bersa va ulardan biri darajali bo'lsa, darajali jadval qo'llanadi.
    if titles and all(is_untitled_position(title) for title in titles):
        return "untitled"
    return "titled"


def has_degree_conflict(user: User) -> bool:
    """Lavozimi assistent/stajyor, lekin HEMISda ilmiy darajasi bor - administrator e'tiboriga."""
    return user.kpi_track == "untitled" and user.academic_degree != AcademicDegree.none


# Darajasiz jadvalda "Darslik yoki o'quv qo'llanma" bitta band: o'quv qo'llanma hujjatlari shunga ko'chadi.
KEY_ALIASES = {"study_guide": "textbook"}


def _remap_arizalar(db: Session, user: User, new_template_id: int, period: str) -> int:
    """Toifa yil o'rtasida o'zgarsa, arizalarni yangi jadvalning ma'nosi bir xil bandlariga ko'chiradi.

    Mos bandi yo'q arizalar eski bandida tarix sifatida qoladi; ularning soni qaytariladi."""
    indicators = db.scalars(
        select(KpiIndicator).join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .where(KpiCategory.kpi_template_id == new_template_id)
    ).all()
    by_key = {i.key: i for i in indicators if i.key}
    subs = db.scalars(
        select(KpiIndicatorSubItem).where(KpiIndicatorSubItem.kpi_indicator_id.in_([i.id for i in indicators]))
    ).all()
    sub_by_key = {s.key: s for s in subs if s.key}
    has_subs = {s.kpi_indicator_id for s in subs}
    target_ids = {i.id for i in indicators}

    unmatched = 0
    for ariza in db.scalars(
        select(Ariza).where(Ariza.user_id == user.id, Ariza.period == period, Ariza.deleted_at.is_(None))
    ).all():
        if ariza.kpi_indicator_id in target_ids:
            continue
        old = db.get(KpiIndicator, ariza.kpi_indicator_id)
        old_sub = db.get(KpiIndicatorSubItem, ariza.sub_item_id) if ariza.sub_item_id else None
        target = by_key.get(old.key) or by_key.get(KEY_ALIASES.get(old.key))
        target_sub = sub_by_key.get(old_sub.key) if old_sub else None
        if target is None or (target.id in has_subs and target_sub is None):
            unmatched += 1
            continue
        ariza.kpi_indicator_id = target.id
        ariza.sub_item_id = target_sub.id if target_sub else None
    return unmatched


def assign_template(db: Session, user: User, *, has_subjects: bool | None = None) -> bool:
    """Foydalanuvchi toifasi va jadvalini qayta hisoblaydi. O'zgargan bo'lsa True.

    Roli muhim emas: prorektor yoki bo'lim boshlig'i ham dars bersa, jadval biriktiriladi."""
    if has_subjects is not None or user.hemis_positions is not None:
        user.is_teacher = bool(_teaching_titles(db, user)) or bool(has_subjects)
    elif not user.is_teacher:
        user.is_teacher = bool(_teaching_titles(db, user))

    if not user.track_locked:
        user.kpi_track = detect_track(db, user) if user.is_teacher else None

    period = current_academic_year()
    new_template_id = None
    if user.is_teacher and user.kpi_track:
        new_template_id = ensure_templates(db, period)[user.kpi_track].id

    old_template_id = user.kpi_template_id
    if old_template_id == new_template_id:
        return False
    user.kpi_template_id = new_template_id
    details = {"old_template_id": old_template_id, "new_template_id": new_template_id, "track": user.kpi_track}
    if new_template_id:
        details["unmatched_arizalar"] = _remap_arizalar(db, user, new_template_id, period)
        db.flush()
        from app.services.scoring import recompute_kpi_result

        recompute_kpi_result(db, user.id, period)
        notify(db, [user.id], "template_assigned", {"track": user.kpi_track, "period": period}, "/dashboard/my-kpi")
    log_action(db, None, "assign_template", "user", user.id, details=details)
    return True


def refresh_all_assignments(db: Session) -> int:
    ensure_templates(db)
    return sum(assign_template(db, user) for user in db.scalars(select(User).where(User.is_active.is_(True))).all())



