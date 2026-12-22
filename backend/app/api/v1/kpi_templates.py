"""Nizom jadvallari. Har o'quv yili uchun ikkitasi (darajali, darajasiz) avtomatik yaratiladi;
administrator Nizom o'zgarganda matn va ballarni shu yerda yangilaydi."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CONFIG_ROLES, MONITOR_ROLES, get_current_user, require_role
from app.core.i18n import get_locale, t
from app.db.session import get_db
from app.models.ariza import Ariza
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.kpi_template import KpiTemplate
from app.models.user import User
from app.schemas.kpi import CategoryIn, CategoryOut, IndicatorOut, KpiTemplateOut, KpiTemplateSummary, KpiTemplateUpdate, SubItemOut
from app.services.audit import log_action
from app.services.nizom_templates import ensure_templates
from app.services.scoring import load_tree, recompute_kpi_result

router = APIRouter(prefix="/kpi-templates", tags=["kpi-templates"])


def _summary(db: Session, template: KpiTemplate) -> dict:
    total = db.scalar(select(func.sum(KpiCategory.max_score)).where(KpiCategory.kpi_template_id == template.id)) or 0
    teachers = db.scalar(
        select(func.count()).select_from(User).where(User.kpi_template_id == template.id, User.is_active.is_(True))
    ) or 0
    return dict(
        id=template.id, name=template.name, annex_code=template.annex_code, academic_year=template.academic_year,
        track=template.track, is_active=template.is_active, period_type=template.period_type,
        total_max_score=total, teacher_count=teachers,
    )


def _to_out(db: Session, template: KpiTemplate) -> KpiTemplateOut:
    tree = load_tree(db, template.id)
    categories = []
    for category in tree.categories:
        indicators = []
        for indicator in tree.indicators.values():
            if indicator.kpi_category_id != category.id:
                continue
            out = IndicatorOut.model_validate({**{
                f: getattr(indicator, f) for f in ("id", "number", "key", "name", "max_score", "split_by_authors", "requires_file", "hints")
            }})
            out.sub_items = [SubItemOut.model_validate(s) for s in tree.sub_items.values() if s.kpi_indicator_id == indicator.id]
            indicators.append(out)
        categories.append(CategoryOut(
            id=category.id, code=category.code, name=category.name, max_score=category.max_score,
            is_bonus_category=category.is_bonus_category, indicators=indicators,
        ))
    used = db.scalar(select(Ariza.id).where(Ariza.kpi_indicator_id.in_(tree.indicators)).limit(1)) if tree.indicators else None
    return KpiTemplateOut(**_summary(db, template), has_arizalar=used is not None, categories=categories)


@router.get("", response_model=list[KpiTemplateSummary])
def list_templates(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> list[KpiTemplateSummary]:
    templates = db.scalars(
        select(KpiTemplate).order_by(KpiTemplate.academic_year.desc(), KpiTemplate.track.nulls_last(), KpiTemplate.id)
    ).all()
    return [KpiTemplateSummary(**_summary(db, template)) for template in templates]


@router.get("/{template_id}", response_model=KpiTemplateOut)
def get_template(
    template_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> KpiTemplateOut:
    template = db.get(KpiTemplate, template_id)
    if template is None or (current_user.role not in MONITOR_ROLES and not template.is_active):
        raise HTTPException(status_code=404, detail=t("kpi_template_not_found", get_locale(request)))
    return _to_out(db, template)


def _validate(categories: list[CategoryIn], existing: dict[int, KpiCategory], locale: str) -> None:
    if {c.id for c in categories} != set(existing) or len(categories) != len(existing):
        raise HTTPException(status_code=400, detail=t("kpi_category_not_found", locale))
    if round(sum(c.max_score for c in categories if not existing[c.id].is_bonus_category), 2) != 100:
        raise HTTPException(status_code=400, detail=t("template_max_score_mismatch", locale))
    for category in categories:
        if round(sum(i.max_score for i in category.indicators), 2) != category.max_score:
            raise HTTPException(status_code=400, detail=t("category_max_score_mismatch", locale))
        for indicator in category.indicators:
            # Hujjat yuklanadigan bandda a/b/c/d alohida ballanmaydi (tavsiya); bandchalar faqat rahbariyat ballarida.
            if indicator.sub_items and not existing[category.id].is_bonus_category:
                raise HTTPException(status_code=400, detail=t("sub_items_only_bonus", locale))
            # Nizomda bandchalar yig'indisi band balidan ko'p bo'lishi mumkin, kam bo'lishi mumkin emas.
            if indicator.sub_items and round(sum(s.max_score for s in indicator.sub_items), 2) < indicator.max_score:
                raise HTTPException(status_code=400, detail=t("sub_items_below_indicator", locale))


def _delete_unused(db: Session, rows: list, column, locale: str) -> None:
    ids = [r.id for r in rows]
    if not ids:
        return
    in_use = db.scalar(select(Ariza.id).where(column.in_(ids)).limit(1)) is not None
    if in_use:
        raise HTTPException(status_code=409, detail=t("kpi_template_in_use", locale))
    for row in rows:
        db.delete(row)
    db.flush()


def _apply(db: Session, template: KpiTemplate, categories: list[CategoryIn], locale: str) -> None:
    tree = load_tree(db, template.id)
    _validate(categories, {c.id: c for c in tree.categories}, locale)
    kept_indicators, kept_subs = set(), set()
    for category_in in categories:
        category = next(c for c in tree.categories if c.id == category_in.id)
        category.max_score = category_in.max_score
        for order, indicator_in in enumerate(category_in.indicators):
            indicator = tree.indicators.get(indicator_in.id) if indicator_in.id else None
            if indicator_in.id and (indicator is None or indicator.kpi_category_id != category.id):
                raise HTTPException(status_code=404, detail=t("indicator_not_found", locale))
            if indicator is None:
                indicator = KpiIndicator(kpi_category_id=category.id, key=f"custom.{uuid.uuid4().hex[:12]}")
                db.add(indicator)
            for field in ("number", "name", "max_score", "split_by_authors", "requires_file"):
                setattr(indicator, field, getattr(indicator_in, field))
            if indicator_in.hints is not None:
                indicator.description = "\n".join(h.strip() for h in indicator_in.hints if h.strip()) or None
            indicator.order_index = order
            db.flush()
            kept_indicators.add(indicator.id)
            for sub_order, sub_in in enumerate(indicator_in.sub_items):
                sub = tree.sub_items.get(sub_in.id) if sub_in.id else None
                if sub_in.id and (sub is None or sub.kpi_indicator_id != indicator.id):
                    raise HTTPException(status_code=404, detail=t("indicator_not_found", locale))
                if sub is None:
                    sub = KpiIndicatorSubItem(kpi_indicator_id=indicator.id, key=f"custom.{uuid.uuid4().hex[:12]}")
                    db.add(sub)
                for field in ("letter", "label", "max_score", "per_author_cap"):
                    setattr(sub, field, getattr(sub_in, field))
                sub.order_index = sub_order
                db.flush()
                kept_subs.add(sub.id)
    _delete_unused(db, [s for s in tree.sub_items.values() if s.id not in kept_subs], Ariza.sub_item_id, locale)
    _delete_unused(db, [i for i in tree.indicators.values() if i.id not in kept_indicators], Ariza.kpi_indicator_id, locale)


@router.patch("/{template_id}", response_model=KpiTemplateOut)
def update_template(
    template_id: int,
    payload: KpiTemplateUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*CONFIG_ROLES)),
) -> KpiTemplateOut:
    locale = get_locale(request)
    template = db.get(KpiTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail=t("kpi_template_not_found", locale))
    if template.track is None or not template.is_active:
        raise HTTPException(status_code=409, detail=t("kpi_template_archived", locale))
    if payload.name is not None:
        template.name = payload.name
    if payload.categories is not None:
        _apply(db, template, payload.categories, locale)
        for user_id in db.scalars(select(User.id).where(User.kpi_template_id == template.id)).all():
            recompute_kpi_result(db, user_id, template.academic_year)
    log_action(db, current_user.id, "update", "kpi_template", template.id)
    db.commit()
    return _to_out(db, template)


@router.post("/ensure", response_model=list[KpiTemplateSummary])
def ensure_current(
    db: Session = Depends(get_db), current_user: User = Depends(require_role(*CONFIG_ROLES))
) -> list[KpiTemplateSummary]:
    """Joriy o'quv yili jadvallarini yaratadi va o'qituvchilarga qayta biriktiradi (odatda avtomatik bajariladi)."""
    from app.services.teacher import refresh_all_assignments

    ensure_templates(db)
    changed = refresh_all_assignments(db)
    log_action(db, current_user.id, "refresh_assignments", "kpi_template", None, details={"changed": changed})
    db.commit()
    return list_templates(db, current_user)
