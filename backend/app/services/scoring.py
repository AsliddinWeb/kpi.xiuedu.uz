"""Nizom chegaralari bo'yicha ball hisoblash: bandcha -> band -> yo'nalish -> jami."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ariza import Ariza, ArizaStatus
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.models.kpi_template import KpiTemplate
from app.models.leader_recommendation import LeaderRecommendation
from app.models.user import User
from app.nizom.definition import LEADERSHIP


@dataclass
class TemplateTree:
    categories: list[KpiCategory]
    indicators: dict[int, KpiIndicator]
    sub_items: dict[int, KpiIndicatorSubItem]

    def category_of(self, indicator_id: int) -> KpiCategory:
        category_id = self.indicators[indicator_id].kpi_category_id
        return next(c for c in self.categories if c.id == category_id)


def load_tree(db: Session, template_id: int) -> TemplateTree:
    categories = list(db.scalars(
        select(KpiCategory).where(KpiCategory.kpi_template_id == template_id).order_by(KpiCategory.order_index)
    ).all())
    indicators = db.scalars(
        select(KpiIndicator).where(KpiIndicator.kpi_category_id.in_([c.id for c in categories]))
        .order_by(KpiIndicator.order_index)
    ).all()
    subs = db.scalars(
        select(KpiIndicatorSubItem).where(KpiIndicatorSubItem.kpi_indicator_id.in_([i.id for i in indicators]))
        .order_by(KpiIndicatorSubItem.order_index)
    ).all()
    return TemplateTree(categories, {i.id: i for i in indicators}, {s.id: s for s in subs})


@dataclass
class Usage:
    """Bitta o'qituvchining davr ichida allaqachon olgan ballari, har bir daraja bo'yicha."""

    by_sub: dict[int, float] = field(default_factory=lambda: defaultdict(float))
    by_indicator: dict[int, float] = field(default_factory=lambda: defaultdict(float))
    by_category: dict[int, float] = field(default_factory=lambda: defaultdict(float))

    def room(self, tree: TemplateTree, indicator_id: int, sub_item_id: int | None) -> float:
        """Shu band bo'yicha yana qancha ball qo'yish mumkin. 0 bo'lsa baholash yopilgan."""
        indicator = tree.indicators[indicator_id]
        category = tree.category_of(indicator_id)
        limits = [
            indicator.max_score - self.by_indicator[indicator_id],
            category.max_score - self.by_category[category.id],
        ]
        if sub_item_id in tree.sub_items:
            limits.append(tree.sub_items[sub_item_id].max_score - self.by_sub[sub_item_id])
        return max(0.0, round(min(limits), 2))


def load_usages(db: Session, tree: TemplateTree, user_ids: list[int], period: str) -> dict[int, Usage]:
    usages: dict[int, Usage] = {uid: Usage() for uid in user_ids}
    if not user_ids or not tree.indicators:
        return usages
    rows = db.execute(
        select(Ariza.user_id, Ariza.kpi_indicator_id, Ariza.sub_item_id, Ariza.awarded_score).where(
            Ariza.user_id.in_(user_ids), Ariza.period == period, Ariza.status == ArizaStatus.scored,
            Ariza.deleted_at.is_(None), Ariza.kpi_indicator_id.in_(tree.indicators),
        )
    ).all()
    for user_id, indicator_id, sub_item_id, score in rows:
        usage = usages[user_id]
        score = score or 0.0
        usage.by_indicator[indicator_id] += score
        if sub_item_id:
            usage.by_sub[sub_item_id] += score
    for usage in usages.values():
        _roll_up(tree, usage)
    return usages


def _roll_up(tree: TemplateTree, usage: Usage) -> None:
    """Chegaralarni pastdan yuqoriga qo'llaydi (jadval almashganda eski ball yangi chegaradan oshishi mumkin)."""
    for indicator_id, raw in list(usage.by_indicator.items()):
        indicator_subs = [s for s in tree.sub_items.values() if s.kpi_indicator_id == indicator_id]
        if indicator_subs:
            over = sum(max(0.0, usage.by_sub[s.id] - s.max_score) for s in indicator_subs)
            raw -= over
            for sub in indicator_subs:
                usage.by_sub[sub.id] = min(usage.by_sub[sub.id], sub.max_score)
        usage.by_indicator[indicator_id] = round(min(raw, tree.indicators[indicator_id].max_score), 2)
    for indicator_id, total in usage.by_indicator.items():
        usage.by_category[tree.category_of(indicator_id).id] += total
    for category in tree.categories:
        usage.by_category[category.id] = round(min(usage.by_category[category.id], category.max_score), 2)


def _rooms(db: Session, statuses: list[ArizaStatus], period: str | None = None) -> list[tuple[int, int, float]]:
    """Ball qo'yilmagan hujjatlar: (hujjat, o'qituvchi, bandda qolgan ball)."""
    query = (
        select(Ariza.id, Ariza.user_id, Ariza.period, Ariza.kpi_indicator_id, Ariza.sub_item_id, KpiCategory.kpi_template_id)
        .join(KpiIndicator, KpiIndicator.id == Ariza.kpi_indicator_id)
        .join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .where(Ariza.status.in_(statuses), Ariza.deleted_at.is_(None))
    )
    if period:
        query = query.where(Ariza.period == period)
    groups = defaultdict(list)
    for row in db.execute(query).all():
        groups[row.kpi_template_id, row.period].append(row)
    rooms = []
    for (template_id, row_period), items in groups.items():
        tree = load_tree(db, template_id)
        usages = load_usages(db, tree, list({r.user_id for r in items}), row_period)
        rooms += [(r.id, r.user_id, usages[r.user_id].room(tree, r.kpi_indicator_id, r.sub_item_id)) for r in items]
    return rooms


def closed_ariza_ids(db: Session) -> list[int]:
    """Xulosadan o'tgan, lekin bandi maksimal ballga yetgani uchun endi baholanmaydigan hujjatlar.

    Holat saqlanmaydi: akt bilan ball bekor qilinsa, band yana ochiladi va hujjat navbatga o'zi qaytadi.
    """
    return [ariza_id for ariza_id, _, room in _rooms(db, [ArizaStatus.verified]) if room <= 0]


def unfinished_counts(db: Session, period: str) -> dict[int, int]:
    """Har bir o'qituvchining natijaga hali ta'sir qilishi mumkin bo'lgan, ko'rib chiqilmagan hujjatlari soni."""
    counts: dict[int, int] = defaultdict(int)
    for _, user_id, room in _rooms(db, [ArizaStatus.submitted, ArizaStatus.verified], period):
        if room > 0:
            counts[user_id] += 1
    return counts


def user_share(raw_score: float, authors_count: int, indicator: KpiIndicator, sub: KpiIndicatorSubItem | None) -> float:
    """Ishning to'liq balidan shu o'qituvchiga tegadigan ulush (chegaradan oldin)."""
    if not indicator.split_by_authors or authors_count <= 1:
        return round(raw_score, 2)
    share = raw_score / authors_count
    if sub is not None and sub.per_author_cap is not None:
        share = min(share, sub.per_author_cap)
    return round(share, 2)


def leader_total(db: Session, user_id: int, period: str) -> float:
    return round(sum(db.scalars(
        select(LeaderRecommendation.score).where(
            LeaderRecommendation.user_id == user_id, LeaderRecommendation.period == period
        )
    ).all()), 2)


def is_result_approved(db: Session, user_id: int, period: str) -> bool:
    return db.scalar(
        select(KpiResult.id).where(
            KpiResult.user_id == user_id, KpiResult.period == period, KpiResult.status == KpiResultStatus.approved
        )
    ) is not None


def _result_of(db: Session, user_id: int, period: str) -> KpiResult | None:
    return db.scalar(select(KpiResult).where(KpiResult.user_id == user_id, KpiResult.period == period))


def template_id_for(db: Session, user: User, period: str) -> int | None:
    """Shu davrda amal qilgan jadval: joriy yil uchun biriktirilgani, o'tgan yillar uchun o'sha yilgi natijadagisi."""
    current = db.get(KpiTemplate, user.kpi_template_id) if user.kpi_template_id else None
    if current is not None and current.academic_year == period:
        return current.id
    result = _result_of(db, user.id, period)
    return result.kpi_template_id if result else None


def recompute_kpi_result(db: Session, user_id: int, period: str) -> KpiResult | None:
    """Davr jadvali bo'yicha jamlanma natijani qayta hisoblaydi va saqlaydi."""
    user = db.get(User, user_id)
    db.flush()
    template_id = template_id_for(db, user, period) if user else None
    if template_id is None:
        return None
    tree = load_tree(db, template_id)
    usage = load_usages(db, tree, [user_id], period)[user_id]

    breakdown = {}
    for category in tree.categories:
        value = leader_total(db, user_id, period) if category.code == LEADERSHIP else usage.by_category[category.id]
        breakdown[str(category.id)] = round(min(value, category.max_score), 2)

    result = _result_of(db, user_id, period)
    if result is None:
        result = KpiResult(user_id=user_id, kpi_template_id=template_id, period=period)
        db.add(result)
    result.kpi_template_id = template_id
    result.computed_at = datetime.now(timezone.utc)
    result.category_breakdown = breakdown
    result.total_score = round(sum(breakdown.values()), 2)
    db.flush()
    return result


def performance_group(score: float, minimal: float | None) -> str | None:
    """Nizom 3.4 va 4.3: yuqori (me'yordan 50%+ ortiq), o'rtacha, past samaradorlik."""
    if not minimal:
        return None
    if score < minimal:
        return "low"
    return "high" if score >= minimal * 1.5 else "medium"
