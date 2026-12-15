"""Arizalarni ko'rish huquqi, o'qish va umumiy amallar (bir nechta API shu yerdan foydalanadi)."""

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import MONITOR_ROLES, can_manage_employee, review_categories
from app.models.ariza import Ariza, ArizaStatus
from app.models.ariza_event import ArizaEvent
from app.models.ariza_file import ArizaFile
from app.models.correction_act import CorrectionAct, CorrectionActStatus
from app.models.department import Department
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.position import Position
from app.models.user import User
from app.schemas.ariza import ArizaDetailOut, ArizaDuplicateOut, ArizaEventOut, ArizaFileOut, ArizaOut
from app.services.scoring import load_tree, load_usages


def own_href(ariza_id: int) -> str:
    return f"/dashboard/my-kpi?ariza={ariza_id}"


def review_href(ariza_id: int) -> str:
    return f"/dashboard/review?ariza={ariza_id}"


def score_href(ariza_id: int) -> str:
    return f"/dashboard/scoring?ariza={ariza_id}"


def by_id(db: Session, model, ids) -> dict:
    ids = {i for i in ids if i is not None}
    return {row.id: row for row in db.scalars(select(model).where(model.id.in_(ids))).all()} if ids else {}


def category_code_of(db: Session, ariza: Ariza) -> str | None:
    return db.scalar(
        select(KpiCategory.code).join(KpiIndicator, KpiIndicator.kpi_category_id == KpiCategory.id)
        .where(KpiIndicator.id == ariza.kpi_indicator_id)
    )


def can_view(db: Session, viewer: User, ariza: Ariza) -> bool:
    if viewer.id == ariza.user_id or viewer.role in MONITOR_ROLES:
        return True
    if category_code_of(db, ariza) in review_categories(db, viewer):
        return True
    owner = db.get(User, ariza.user_id)
    return owner is not None and can_manage_employee(viewer, owner)


def add_event(db: Session, ariza: Ariza, actor: User, action: str, comment: str | None = None, score: float | None = None) -> None:
    db.add(ArizaEvent(
        ariza_id=ariza.id, actor_id=actor.id, action=action, comment=comment, score=score,
        created_at=datetime.now(timezone.utc),
    ))


def pending_act_ariza_ids():
    """Akt qarorini kutayotgan hujjatlar: ular vaqtincha navbatda turmaydi."""
    return select(CorrectionAct.ariza_id).where(
        CorrectionAct.status == CorrectionActStatus.pending, CorrectionAct.ariza_id.is_not(None)
    )


def has_pending_act(db: Session, ariza_id: int) -> bool:
    return db.scalar(
        select(CorrectionAct.id).where(
            CorrectionAct.ariza_id == ariza_id, CorrectionAct.status == CorrectionActStatus.pending
        )
    ) is not None


def serialize(db: Session, rows: list[Ariza]) -> list[ArizaOut]:
    if not rows:
        return []
    ids = [a.id for a in rows]
    indicators = by_id(db, KpiIndicator, (a.kpi_indicator_id for a in rows))
    categories = by_id(db, KpiCategory, (i.kpi_category_id for i in indicators.values()))
    subs = by_id(db, KpiIndicatorSubItem, (a.sub_item_id for a in rows))
    users = by_id(db, User, [u for a in rows for u in (a.user_id, a.reviewer_id, a.scored_by_id)])
    owners = [users[a.user_id] for a in rows]
    departments = by_id(db, Department, (u.department_id for u in owners))
    positions = by_id(db, Position, (u.position_id for u in owners))
    files: dict[int, list[ArizaFile]] = defaultdict(list)
    for f in db.scalars(
        select(ArizaFile).where(ArizaFile.ariza_id.in_(ids), ArizaFile.removed_at.is_(None)).order_by(ArizaFile.id)
    ).all():
        files[f.ariza_id].append(f)
    pending = set(db.scalars(
        select(CorrectionAct.ariza_id).where(
            CorrectionAct.ariza_id.in_(ids), CorrectionAct.status == CorrectionActStatus.pending
        )
    ).all())

    # Qolgan sig'im: har bir (jadval, davr) uchun bir marta hisoblanadi.
    groups: dict[tuple[int, str], set[int]] = defaultdict(set)
    for a in rows:
        groups[(categories[indicators[a.kpi_indicator_id].kpi_category_id].kpi_template_id, a.period)].add(a.user_id)
    trees, usages = {}, {}
    for (template_id, period), user_ids in groups.items():
        tree = trees.setdefault(template_id, load_tree(db, template_id))
        for user_id, usage in load_usages(db, tree, list(user_ids), period).items():
            usages[(template_id, period, user_id)] = usage

    result = []
    for a in rows:
        indicator = indicators[a.kpi_indicator_id]
        category = categories[indicator.kpi_category_id]
        sub = subs.get(a.sub_item_id)
        owner = users[a.user_id]
        usage = usages[(category.kpi_template_id, a.period, a.user_id)]
        reviewer, scorer = users.get(a.reviewer_id), users.get(a.scored_by_id)
        result.append(ArizaOut(
            id=a.id, period=a.period, status=a.status.value, title=a.title or indicator.name,
            employee_comment=a.employee_comment, link_url=a.link_url, authors_count=a.authors_count,
            co_authors=a.co_authors, submitted_at=a.submitted_at,
            user_id=owner.id, user_full_name=owner.full_name,
            user_department=departments[owner.department_id].name if owner.department_id in departments else None,
            user_position=positions[owner.position_id].title if owner.position_id in positions else owner.hemis_staff_position_name,
            user_image=owner.hemis_image_url or owner.hemis_picture_url, user_track=owner.kpi_track,
            category_code=category.code, category_name=category.name, category_max=category.max_score,
            category_awarded=usage.by_category[category.id],
            indicator_id=indicator.id, indicator_number=indicator.number, indicator_name=indicator.name,
            indicator_max=indicator.max_score, split_by_authors=indicator.split_by_authors,
            sub_item_id=a.sub_item_id, sub_item_letter=sub.letter if sub else None,
            sub_item_label=sub.label if sub else None, per_author_cap=sub.per_author_cap if sub else None,
            max_score=sub.max_score if sub else indicator.max_score,
            room=usage.room(trees[category.kpi_template_id], indicator.id, a.sub_item_id),
            reviewer_name=reviewer.full_name if reviewer else None, reviewer_comment=a.reviewer_comment,
            reviewed_at=a.reviewed_at, raw_score=a.raw_score, awarded_score=a.awarded_score,
            scorer_name=scorer.full_name if scorer else None, scorer_comment=a.scorer_comment, scored_at=a.scored_at,
            files=[
                ArizaFileOut(
                    id=f.id, original_filename=f.original_filename, content_type=f.content_type,
                    size_bytes=f.size_bytes, uploaded_at=f.uploaded_at,
                ) for f in files[a.id]
            ],
            has_pending_act=a.id in pending,
        ))
    return result


def serialize_detail(db: Session, ariza: Ariza, viewer: User) -> ArizaDetailOut:
    events = db.scalars(select(ArizaEvent).where(ArizaEvent.ariza_id == ariza.id).order_by(ArizaEvent.id)).all()
    actors = by_id(db, User, (e.actor_id for e in events))
    return ArizaDetailOut(
        **serialize(db, [ariza])[0].model_dump(),
        events=[
            ArizaEventOut(
                action=e.action, actor_name=actors[e.actor_id].full_name, comment=e.comment, score=e.score,
                created_at=e.created_at,
            ) for e in events
        ],
        # Boshqa o'qituvchining ishi haqidagi ogohlantirish faqat tekshiruvchilarga ko'rinadi.
        duplicates=find_duplicates(db, ariza) if viewer.id != ariza.user_id else [],
    )


def find_duplicates(db: Session, ariza: Ariza) -> list[ArizaDuplicateOut]:
    """Xuddi shu fayl boshqa arizada ham bormi (bir ishni ikki marta hisoblatishning oldini olish)."""
    hashes = select(ArizaFile.sha256).where(
        ArizaFile.ariza_id == ariza.id, ArizaFile.removed_at.is_(None), ArizaFile.sha256.is_not(None)
    )
    rows = db.scalars(
        select(Ariza).where(
            Ariza.id != ariza.id, Ariza.deleted_at.is_(None),
            Ariza.id.in_(select(ArizaFile.ariza_id).where(ArizaFile.sha256.in_(hashes), ArizaFile.removed_at.is_(None))),
        )
    ).all()
    users = by_id(db, User, (a.user_id for a in rows))
    return [
        ArizaDuplicateOut(
            ariza_id=a.id, user_full_name=users[a.user_id].full_name, title=a.title, same_user=a.user_id == ariza.user_id
        ) for a in rows
    ]


OPEN_STATUSES = (ArizaStatus.submitted, ArizaStatus.returned)
