"""Shaxsiy ish reja: huquqlar, bajarilish hisobi va kutilayotgan KPI bali."""

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.periods import plan_report_opens, review_opens
from app.models.ariza import Ariza, ArizaStatus
from app.models.department import Department
from app.models.position import Position
from app.models.teaching_subject import TeachingSubject
from app.models.user import User, UserRole
from app.models.work_plan import WorkPlan, WorkPlanStatus
from app.models.work_plan_event import WorkPlanEvent
from app.models.work_plan_item import ItemState, WorkPlanItem
from app.nizom.work_types import BY_KEY, LESSON, SECTIONS, TEACHING
from app.schemas.work_plan import EventOut, ItemOut, KpiTargetOut, SectionOut, WorkPlanOut
from app.services.arizalar import by_id
from app.services.scoring import TemplateTree, Usage, _roll_up, load_tree, template_id_for

ACADEMIC_HOURS_PER_LESSON = 2
RUNNING = (WorkPlanStatus.approved, WorkPlanStatus.reported, WorkPlanStatus.closed)
EDITABLE = (WorkPlanStatus.draft, WorkPlanStatus.returned)


def is_head(owner: User, user: User) -> bool:
    """Kafedra mudiri: rejani kelishadi, semestr yakunida ko'rib chiqadi, yillik hisobotni qabul qiladi.

    Mudiri belgilanmagan xodimda (masalan, mudirning o'zida) bu vazifani tasdiqlovchi bajaradi.
    """
    return owner.manager_id == user.id if owner.manager_id else can_approve(owner, user)


def approver_roles(owner: User) -> tuple[UserRole, ...]:
    if owner.role == UserRole.prorektor_oquv:
        return UserRole.rector, UserRole.prorektor_birinchi
    return (UserRole.prorektor_oquv,)


def can_approve(owner: User, user: User) -> bool:
    """Rejani o'quv ishlari prorektori tasdiqlaydi; prorektorning o'zinikini - rektor yoki birinchi prorektor."""
    if user.id == owner.id:
        return False
    return user.role in approver_roles(owner)


def is_waiting_for(plan: WorkPlan, owner: User, user: User) -> bool:
    if plan.status in (WorkPlanStatus.submitted, WorkPlanStatus.reported):
        return is_head(owner, user)
    return plan.status == WorkPlanStatus.agreed and can_approve(owner, user)


def report_returned(db: Session, plan: WorkPlan) -> bool:
    """Yillik hisobot qaytarilgan va hali qayta topshirilmagan."""
    last = db.scalar(select(WorkPlanEvent.action).where(
        WorkPlanEvent.work_plan_id == plan.id, WorkPlanEvent.action.in_(["reported", "report_returned", "report_accepted"])
    ).order_by(WorkPlanEvent.id.desc()).limit(1))
    return last == "report_returned"


def waiting_count(db: Session, user: User) -> int:
    """Menyudagi son: menga kelgan rejalar, hisobotlar va yil davomidagi qo'shimchalar."""
    rows = db.execute(
        select(WorkPlan, User).join(User, User.id == WorkPlan.user_id).where(WorkPlan.status.in_(
            [WorkPlanStatus.submitted, WorkPlanStatus.agreed, WorkPlanStatus.reported, WorkPlanStatus.approved]
        ))
    ).all()
    mine = {p.id for p, owner in rows if is_waiting_for(p, owner, user)}
    headed = [p.id for p, owner in rows if p.status == WorkPlanStatus.approved and is_head(owner, user)]
    if headed:
        mine |= set(db.scalars(select(WorkPlanItem.work_plan_id).where(
            WorkPlanItem.work_plan_id.in_(headed), WorkPlanItem.state == ItemState.proposed
        )).all())
    # Tuzatishga qaytarilgan o'z rejasi ham kutayotgan ish.
    for plan in db.scalars(select(WorkPlan).where(
        WorkPlan.user_id == user.id, WorkPlan.status.in_([WorkPlanStatus.returned, WorkPlanStatus.approved])
    )).all():
        if plan.status == WorkPlanStatus.returned or report_returned(db, plan):
            mine.add(plan.id)
    return len(mine)


def lesson_items(db: Session, user_id: int, period: str) -> list[dict]:
    """HEMIS dars jadvalidagi fanlar: reja o'quv yuklamasi qatorlari bilan boshlanadi."""
    rows = db.scalars(select(TeachingSubject).where(
        TeachingSubject.user_id == user_id, TeachingSubject.education_year == period
    ).order_by(TeachingSubject.semester, TeachingSubject.name)).all()
    items = []
    for row in rows:
        digits = "".join(c for c in (row.semester or "") if c.isdigit())
        semester = 0 if not digits else (1 if int(digits) % 2 else 2)
        items.append({
            "section": TEACHING, "work_type": LESSON, "title": row.name, "semester": semester,
            "quantity": row.lessons_count * ACADEMIC_HOURS_PER_LESSON,
        })
    return items


def kpi_targets(tree: TemplateTree | None) -> dict[str, KpiTargetOut]:
    """O'qituvchining Nizom jadvalidagi ball to'plash mumkin bo'lgan bandlar: kalit -> band."""
    targets: dict[str, KpiTargetOut] = {}
    if tree is None:
        return targets
    for indicator in tree.indicators.values():
        category = tree.category_of(indicator.id)
        if category.is_bonus_category or not indicator.key:
            continue
        subs = [s for s in tree.sub_items.values() if s.kpi_indicator_id == indicator.id]
        base = {"category_code": category.code, "indicator_id": indicator.id, "number": indicator.number}
        if not subs:
            targets[indicator.key] = KpiTargetOut(
                key=indicator.key, label=indicator.name, max_score=indicator.max_score, **base
            )
        for sub in subs:
            targets[sub.key] = KpiTargetOut(
                key=sub.key, sub_item_id=sub.id, letter=sub.letter, label=sub.label,
                max_score=min(sub.max_score, indicator.max_score), **base,
            )
    return targets


def _accepted_documents(db: Session, plan: WorkPlan) -> dict[int | tuple[int, int], list[float]]:
    """Mas'ul qabul qilgan ishlar: (band, bandcha) -> ballari (hali baholanmagani 0)."""
    found = defaultdict(list)
    rows = db.execute(select(Ariza.kpi_indicator_id, Ariza.sub_item_id, Ariza.awarded_score).where(
        Ariza.user_id == plan.user_id, Ariza.period == plan.period, Ariza.deleted_at.is_(None),
        Ariza.status.in_([ArizaStatus.verified, ArizaStatus.scored]),
    )).all()
    for indicator_id, sub_item_id, score in rows:
        found[indicator_id, sub_item_id].append(score or 0.0)
    return found


def _spread(total: float, items: list[WorkPlanItem]) -> dict[int, float]:
    """Umumiy bajarilgan miqdorni bir xil qatorlarga navbat bilan bo'ladi; ortig'i oxirgisiga yoziladi."""
    shares = {}
    for index, item in enumerate(items):
        share = total if index == len(items) - 1 else min(total, item.quantity)
        shares[item.id] = round(share, 2)
        total -= share
    return shares


@dataclass
class Evaluation:
    items: list[ItemOut]
    sections: list[SectionOut]
    expected_score: float
    earned_score: float
    percent: int


def evaluate(db: Session, plan: WorkPlan, owner: User, trees: dict[int, TemplateTree] | None = None) -> Evaluation:
    """`trees` - ro'yxatlarda bitta Nizom jadvalini har o'qituvchi uchun qayta o'qimaslik uchun umumiy xotira."""
    trees = {} if trees is None else trees
    rows = list(db.scalars(
        select(WorkPlanItem).where(WorkPlanItem.work_plan_id == plan.id).order_by(WorkPlanItem.semester, WorkPlanItem.id)
    ).all())
    template_id = template_id_for(db, owner, plan.period)
    if template_id and template_id not in trees:
        trees[template_id] = load_tree(db, template_id)
    tree = trees.get(template_id)
    targets = kpi_targets(tree)
    documents = _accepted_documents(db, plan)

    auto: dict[int, float] = {}
    active = [r for r in rows if r.state == ItemState.active]
    by_subject, by_target = defaultdict(list), defaultdict(list)
    for row in active:
        if row.work_type == LESSON:
            by_subject[row.title.casefold()].append(row)
        elif row.kpi_key in targets:
            by_target[row.kpi_key].append(row)
    hours = defaultdict(float)
    for name, value in (plan.hemis_hours or {}).items():
        hours[name.casefold()] += value
    for name, group in by_subject.items():
        if name in hours:
            auto |= _spread(hours[name], group)
    for key, group in by_target.items():
        target = targets[key]
        auto |= _spread(len(documents.get((target.indicator_id, target.sub_item_id), [])), group)

    expected, earned = Usage(), Usage()
    for key, group in by_target.items():
        target = targets[key]
        for usage, value in (
            (expected, sum(r.planned_score or 0 for r in group)),
            (earned, sum(documents.get((target.indicator_id, target.sub_item_id), []))),
        ):
            usage.by_indicator[target.indicator_id] += value
            if target.sub_item_id:
                usage.by_sub[target.sub_item_id] += value

    out = []
    for row in rows:
        work = BY_KEY.get(row.work_type)
        automatic = auto.get(row.id)
        # Dars soati faqat HEMIS'dan olinadi; qolganida o'qituvchi belgilagani bilan hujjatlar sonining kattasi.
        done = automatic if row.work_type == LESSON and automatic is not None else max(row.done_quantity, automatic or 0)
        out.append(ItemOut(
            id=row.id, section=row.section, work_type=row.work_type, number=work.number if work else None,
            work_name=work.name if work else None, unit=work.unit if work else "dona",
            evidence=work.evidence if work else None, title=row.title, semester=row.semester, quantity=row.quantity,
            unit_hours=work.hours if work else None,
            hours=round(row.quantity * work.hours, 2) if work and work.hours else None,
            due_date=row.due_date, kpi=targets.get(row.kpi_key), planned_score=row.planned_score,
            state=row.state.value, added_later=row.added_later, done=done,
            done_auto=automatic is not None if row.work_type == LESSON else bool(automatic) and automatic >= row.done_quantity,
            done_quantity=row.done_quantity, done_note=row.done_note, decision_note=row.decision_note,
            percent=min(100, round(done / row.quantity * 100)) if row.quantity else 0,
        ))

    sections, percents = [], []
    for code in SECTIONS:
        mine = [i for i in out if i.section == code and i.state == ItemState.active.value]
        # O'quv yuklamasi soat bo'yicha, qolgan bo'limlar ishlar soni bo'yicha o'lchanadi.
        weights = [(i.hours or 1) if code == TEACHING else 1 for i in mine]
        percent = round(sum(i.percent * w for i, w in zip(mine, weights)) / sum(weights)) if mine else 0
        if mine:
            percents.append(percent)
        sections.append(SectionOut(
            code=code, items=len(mine), percent=percent, hours=round(sum(i.hours or 0 for i in mine), 2),
            hours_by_semester=[round(sum(i.hours or 0 for i in mine if i.semester == s), 2) for s in (0, 1, 2)],
        ))

    def total(usage: Usage) -> float:
        if tree is None:
            return 0
        _roll_up(tree, usage)
        return round(sum(usage.by_category.values()), 2)

    return Evaluation(out, sections, total(expected), total(earned), round(sum(percents) / len(percents)) if percents else 0)


def serialize(db: Session, plan: WorkPlan, viewer: User) -> WorkPlanOut:
    owner = db.get(User, plan.user_id)
    result = evaluate(db, plan, owner)
    events = db.scalars(select(WorkPlanEvent).where(WorkPlanEvent.work_plan_id == plan.id).order_by(WorkPlanEvent.id)).all()
    people = by_id(db, User, [e.actor_id for e in events])
    position = db.get(Position, owner.position_id) if owner.position_id else None
    department = db.get(Department, owner.department_id) if owner.department_id else None
    manager = db.get(User, owner.manager_id) if owner.manager_id else None
    lessons = {i.title.casefold() for i in result.items if i.work_type == LESSON and i.state == ItemState.active.value}
    approved = next((e for e in reversed(events) if e.action == "approved"), None) if plan.status in RUNNING else None
    return WorkPlanOut(
        id=plan.id, user_id=owner.id, user_full_name=owner.full_name, position=position.title if position else None,
        department=department.name if department else None, degree=owner.hemis_academic_degree_name,
        rank=owner.hemis_academic_rank_name, picture_url=owner.hemis_image_url or owner.hemis_picture_url,
        employment=owner.hemis_positions or [], head_name=manager.full_name if manager else None,
        approver_role=people[approved.actor_id].role.value if approved else approver_roles(owner)[0].value,
        minimal_score=position.minimal_score if position else None,
        period=plan.period, status=plan.status.value, created_at=plan.created_at, hemis_hours_at=plan.hemis_hours_at,
        hemis_unmatched=sorted(name for name in (plan.hemis_hours or {}) if name.casefold() not in lessons),
        report_from=plan_report_opens(plan.period), review_from=[review_opens(plan.period, n) for n in (1, 2)],
        items=result.items, sections=result.sections, percent=result.percent,
        expected_score=result.expected_score, earned_score=result.earned_score,
        events=[EventOut(
            action=e.action, actor_name=people[e.actor_id].full_name, actor_role=people[e.actor_id].role.value, comment=e.comment, semester=e.semester,
            verdict=e.verdict, created_at=e.created_at,
        ) for e in events],
        is_owner=viewer.id == owner.id,
        can_edit=viewer.id == owner.id and plan.status in EDITABLE,
        can_decide=is_waiting_for(plan, owner, viewer),
        can_review=plan.status in (WorkPlanStatus.approved, WorkPlanStatus.reported) and is_head(owner, viewer),
        can_reopen=plan.status == WorkPlanStatus.approved and can_approve(owner, viewer),
        can_report=viewer.id == owner.id and plan.status == WorkPlanStatus.approved,
    )


def classify(item: ItemOut) -> str:
    """Yillik umumlashma uchun: kam, bajarildi, ortig'i bilan."""
    if item.done < item.quantity:
        return "under"
    return "exceeded" if item.done > item.quantity else "met"
