"""Nizomning ikki jadvalini bazada yaratish va har o'quv yili uchun avtomatik yangilash."""

import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.periods import current_academic_year
from app.models.company_settings import PeriodType
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.kpi_template import KpiTemplate
from app.nizom.definition import TABLES, Table

logger = logging.getLogger(__name__)


def template_for(db: Session, track: str, period: str) -> KpiTemplate | None:
    return db.scalar(
        select(KpiTemplate).where(
            KpiTemplate.track == track, KpiTemplate.academic_year == period, KpiTemplate.is_active.is_(True)
        )
    )


def _create_from_definition(db: Session, table: Table, period: str) -> KpiTemplate:
    template = KpiTemplate(
        track=table.track, annex_code=table.annex_code, name=table.name, academic_year=period,
        period_type=PeriodType.yearly, is_active=True,
    )
    db.add(template)
    db.flush()
    for c_index, category_def in enumerate(table.categories):
        category = KpiCategory(
            kpi_template_id=template.id, code=category_def.code, name=category_def.name,
            max_score=category_def.max_score, is_bonus_category=category_def.is_bonus, order_index=c_index,
        )
        db.add(category)
        db.flush()
        for i_index, indicator_def in enumerate(category_def.indicators):
            indicator = KpiIndicator(
                kpi_category_id=category.id, number=indicator_def.number, key=indicator_def.key,
                name=indicator_def.name, description="\n".join(indicator_def.hints) or None, max_score=indicator_def.max_score,
                split_by_authors=indicator_def.split_by_authors, requires_file=indicator_def.requires_file,
                order_index=i_index,
            )
            db.add(indicator)
            db.flush()
            for s_index, sub in enumerate(indicator_def.sub_items):
                db.add(KpiIndicatorSubItem(
                    kpi_indicator_id=indicator.id, letter=sub.letter, key=sub.key, label=sub.label,
                    max_score=sub.max_score, per_author_cap=sub.per_author_cap, order_index=s_index,
                ))
    return template


_COPY_SKIP = {"id", "kpi_template_id", "kpi_category_id", "kpi_indicator_id"}


def _copy(row, **overrides):
    values = {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in _COPY_SKIP}
    return type(row)(**{**values, **overrides})


def _clone(db: Session, source: KpiTemplate, period: str) -> KpiTemplate:
    """O'tgan yil jadvali (administrator kiritgan o'zgarishlari bilan) yangi o'quv yiliga."""
    template = _copy(source, academic_year=period, is_active=True)
    db.add(template)
    db.flush()
    for category in db.scalars(select(KpiCategory).where(KpiCategory.kpi_template_id == source.id)).all():
        new_category = _copy(category, kpi_template_id=template.id)
        db.add(new_category)
        db.flush()
        for indicator in db.scalars(select(KpiIndicator).where(KpiIndicator.kpi_category_id == category.id)).all():
            new_indicator = _copy(indicator, kpi_category_id=new_category.id)
            db.add(new_indicator)
            db.flush()
            for sub in db.scalars(
                select(KpiIndicatorSubItem).where(KpiIndicatorSubItem.kpi_indicator_id == indicator.id)
            ).all():
                db.add(_copy(sub, kpi_indicator_id=new_indicator.id))
    return template


def ensure_templates(db: Session, period: str | None = None) -> dict[str, KpiTemplate]:
    """Shu o'quv yili uchun ikkala jadval borligini kafolatlaydi. Takror chaqirish xavfsiz."""
    period = period or current_academic_year()
    result: dict[str, KpiTemplate] = {}
    for track, table in TABLES.items():
        existing = db.scalar(
            select(KpiTemplate).where(KpiTemplate.track == track, KpiTemplate.academic_year == period)
        )
        if existing is None:
            previous = db.scalar(
                select(KpiTemplate)
                .where(KpiTemplate.track == track, KpiTemplate.academic_year < period)
                .order_by(KpiTemplate.academic_year.desc())
            )
            try:
                with db.begin_nested():
                    existing = _clone(db, previous, period) if previous else _create_from_definition(db, table, period)
                logger.info("KPI jadvali yaratildi: %s %s", track, period)
            except IntegrityError:  # boshqa worker ulgurgan
                existing = template_for(db, track, period)
        result[track] = existing
    return result
