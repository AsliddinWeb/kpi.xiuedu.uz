"""Shaxsiy ish reja: tuzish -> kafedra mudiri kelishadi -> prorektor tasdiqlaydi -> semestr tahlili -> yillik hisobot."""

from dataclasses import asdict
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import MONITOR_ROLES, can_manage_employee, get_current_user
from app.core.i18n import get_locale, t
from app.core.periods import academic_year_start, current_academic_year, plan_report_opens, review_opens
from app.db.session import get_db
from app.models.department import Department
from app.models.position import Position
from app.models.user import User, UserRole
from app.models.work_plan import WorkPlan, WorkPlanStatus
from app.models.work_plan_event import WorkPlanEvent
from app.models.work_plan_item import ItemState, WorkPlanItem
from app.nizom.work_types import BY_KEY, CUSTOM, MENTORING, METHODICAL, RECOMMENDED_TEACHING_HOURS, RESEARCH, TEACHING, WORK_TYPES
from app.schemas.work_plan import (
    CatalogOut, CommentIn, DecisionIn, ItemDone, ItemIn, ReviewIn, SubmitIn, WorkPlanCreate, WorkPlanOut, WorkPlanRow, WorkTypeOut,
)
from app.services.arizalar import by_id
from app.services.audit import log_action
from app.services.hemis_rest import HemisRestError, refresh_plan_hours
from app.services.notifications import notify, settle, user_ids_with_roles
from app.services.scoring import load_tree, template_id_for
from app.services.work_plan import (
    EDITABLE, approver_roles, can_approve, evaluate, is_head, is_waiting_for, kpi_targets, lesson_items, serialize,
)

router = APIRouter(prefix="/work-plans", tags=["work-plans"])

HREF = "/dashboard/work-plan"
MINE = f"{HREF}?mine=1"  # mudirga o'z rejasi ochilsin, xodimlarniki emas
REQUIRED_SECTIONS = (TEACHING, METHODICAL, RESEARCH, MENTORING)
"""3076-son qoidalar 2-bandi: rejada o'quv yuklamasi va shu uch turdagi ishlar bo'lishi shart."""


def _fail(code: int, key: str, request: Request, **values) -> HTTPException:
    return HTTPException(status_code=code, detail=t(key, get_locale(request), **values))


def _load(db: Session, plan_id: int, viewer: User, request: Request, *, lock: bool = False) -> tuple[WorkPlan, User]:
    plan = db.get(WorkPlan, plan_id, with_for_update=lock)
    owner = db.get(User, plan.user_id) if plan else None
    if plan is None or not (
        viewer.id == owner.id or viewer.role in MONITOR_ROLES or can_manage_employee(viewer, owner)
    ):
        raise _fail(404, "work_plan_not_found", request)
    return plan, owner


def _load_item(db: Session, item_id: int, viewer: User, request: Request) -> tuple[WorkPlanItem, WorkPlan, User]:
    item = db.get(WorkPlanItem, item_id)
    if item is None:
        raise _fail(404, "work_plan_not_found", request)
    plan, owner = _load(db, item.work_plan_id, viewer, request, lock=True)
    return item, plan, owner


def _own(plan: WorkPlan, user: User, request: Request) -> None:
    if plan.user_id != user.id:
        raise _fail(403, "not_enough_permissions", request)


def _event(db: Session, plan: WorkPlan, actor: User, action: str, comment: str | None = None, **extra) -> None:
    db.add(WorkPlanEvent(
        work_plan_id=plan.id, actor_id=actor.id, action=action, comment=comment or None,
        created_at=datetime.now(timezone.utc), **extra,
    ))
    log_action(db, actor.id, action, "work_plan", plan.id)


def _approvers(db: Session, owner: User) -> list[int]:
    return [uid for uid in user_ids_with_roles(db, *approver_roles(owner)) if uid != owner.id]


def _tell(db: Session, plan: WorkPlan, owner: User, kind: str, *, to_owner: bool = False, to_approver: bool = False) -> None:
    if to_owner:
        targets, href = [owner.id], MINE
    else:
        targets = _approvers(db, owner) if to_approver or not owner.manager_id else [owner.manager_id]
        href = f"{HREF}/{plan.id}"
    notify(db, targets, kind, {"name": owner.full_name, "period": plan.period}, href)


def _settle(db: Session, plan: WorkPlan, *kinds: str) -> None:
    """Shu reja bo'yicha kutilgan ish bajarildi: rahbarlardagi va egasidagi eslatmalar yopiladi."""
    settle(db, kinds, f"{HREF}/{plan.id}")
    settle(db, kinds, MINE, [plan.user_id])


def _open_proposals(db: Session, plan: WorkPlan) -> int:
    db.flush()
    return db.scalar(select(func.count()).select_from(WorkPlanItem).where(
        WorkPlanItem.work_plan_id == plan.id, WorkPlanItem.state == ItemState.proposed
    )) or 0


def _done(db: Session, plan: WorkPlan, viewer: User) -> WorkPlanOut:
    db.commit()
    db.refresh(plan)
    return serialize(db, plan, viewer)


@router.get("/catalog", response_model=CatalogOut)
def catalog(
    period: str | None = None, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CatalogOut:
    template_id = template_id_for(db, current_user, period or current_academic_year())
    targets = kpi_targets(load_tree(db, template_id)) if template_id else {}
    return CatalogOut(
        work_types=[WorkTypeOut(**{**asdict(w), "kpi": [k for k in w.kpi if k in targets]}) for w in WORK_TYPES],
        kpi_targets=list(targets.values()), recommended_teaching_hours=RECOMMENDED_TEACHING_HOURS,
    )


@router.get("", response_model=list[WorkPlanRow])
def list_team(
    period: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[WorkPlanRow]:
    """Mudir - o'z xodimlari, rahbariyat va nazorat - barcha o'qituvchilar rejalari."""
    period = period or current_academic_year()
    query = select(User).where(User.is_active.is_(True), User.is_teacher.is_(True), User.id != current_user.id)
    if current_user.role not in MONITOR_ROLES:
        query = query.where(User.manager_id == current_user.id)
    teachers = db.scalars(query.order_by(User.full_name)).all()
    plans = {
        p.user_id: p for p in db.scalars(
            select(WorkPlan).where(WorkPlan.period == period, WorkPlan.user_id.in_([u.id for u in teachers]))
        ).all()
    }
    departments = by_id(db, Department, (u.department_id for u in teachers))
    positions = by_id(db, Position, (u.position_id for u in teachers))
    reviews: dict[int, set[int]] = {}
    proposed: set[int] = set()
    if plans:
        ids = [p.id for p in plans.values()]
        for plan_id, semester in db.execute(select(WorkPlanEvent.work_plan_id, WorkPlanEvent.semester).where(
            WorkPlanEvent.work_plan_id.in_(ids), WorkPlanEvent.action == "reviewed"
        )).all():
            reviews.setdefault(plan_id, set()).add(semester)
        proposed = set(db.scalars(select(WorkPlanItem.work_plan_id).where(
            WorkPlanItem.work_plan_id.in_(ids), WorkPlanItem.state == ItemState.proposed
        )).all())

    rows, trees = [], {}
    for user in teachers:
        plan = plans.get(user.id)
        result = evaluate(db, plan, user, trees) if plan else None
        rows.append(WorkPlanRow(
            user_id=user.id, full_name=user.full_name,
            department=departments[user.department_id].name if user.department_id else None,
            position=positions[user.position_id].title if user.position_id else None,
            picture_url=user.hemis_image_url or user.hemis_picture_url,
            plan_id=plan.id if plan else None, status=plan.status.value if plan else None,
            percent=result.percent if result else 0, expected_score=result.expected_score if result else 0,
            teaching_hours=next(s.hours for s in result.sections if s.code == TEACHING) if result else 0,
            reviewed_semesters=sorted(reviews.get(plan.id, ())) if plan else [],
            waiting=bool(plan) and (
                is_waiting_for(plan, user, current_user)
                or (plan.status == WorkPlanStatus.approved and plan.id in proposed and is_head(user, current_user))
            ),
        ))
    return rows


@router.get("/mine", response_model=WorkPlanOut | None)
def my_plan(
    period: str | None = None, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> WorkPlanOut | None:
    plan = db.scalar(select(WorkPlan).where(
        WorkPlan.user_id == current_user.id, WorkPlan.period == (period or current_academic_year())
    ))
    return serialize(db, plan, current_user) if plan else None


@router.post("", response_model=WorkPlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(
    payload: WorkPlanCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> WorkPlanOut:
    if not current_user.is_teacher:
        raise _fail(403, "work_plan_teachers_only", request)
    if payload.period != current_academic_year():
        raise _fail(409, "work_plan_current_year_only", request)
    plan = WorkPlan(user_id=current_user.id, period=payload.period, status=WorkPlanStatus.draft)
    db.add(plan)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise _fail(409, "work_plan_already_exists", request)
    db.add_all(WorkPlanItem(work_plan_id=plan.id, **item) for item in lesson_items(db, current_user.id, payload.period))
    _event(db, plan, current_user, "created")
    return _done(db, plan, current_user)


@router.get("/{plan_id}", response_model=WorkPlanOut)
def get_plan(
    plan_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> WorkPlanOut:
    return serialize(db, _load(db, plan_id, current_user, request)[0], current_user)


def _item_values(
    db: Session, plan: WorkPlan, owner: User, payload: ItemIn, request: Request, old_due: date | None = None
) -> dict:
    last_day = date(academic_year_start(plan.period) + 1, 8, 31)
    if payload.due_date and payload.due_date != old_due and not date.today() <= payload.due_date <= last_day:
        raise _fail(422, "work_plan_bad_due", request, date=last_day.strftime("%d.%m.%Y"))
    work = BY_KEY.get(payload.work_type)
    if (work is None and payload.work_type != CUSTOM) or (work and work.section != payload.section):
        raise _fail(422, "work_plan_bad_type", request)
    if work is None and payload.section == TEACHING:
        raise _fail(422, "work_plan_bad_type", request)
    if work and work.max_quantity and payload.quantity > work.max_quantity:
        raise _fail(422, "work_plan_too_many", request, max=f"{work.max_quantity:g}", unit=work.unit)
    values = payload.model_dump()
    if payload.kpi_key:
        template_id = template_id_for(db, owner, plan.period)
        target = kpi_targets(load_tree(db, template_id)).get(payload.kpi_key) if template_id else None
        if target is None:
            raise _fail(422, "indicator_not_found", request)
        if (payload.planned_score or 0) > target.max_score:
            raise _fail(422, "work_plan_score_too_high", request, max=f"{target.max_score:g}".replace(".", ","))
    else:
        values["planned_score"] = None
    return values


@router.post("/{plan_id}/items", response_model=WorkPlanOut, status_code=status.HTTP_201_CREATED)
def add_item(
    plan_id: int, payload: ItemIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    """Tasdiqlangan rejaga yil davomida ish qo'shish mumkin (3076-son, 2-band) - mudir roziligi bilan."""
    plan, owner = _load(db, plan_id, current_user, request, lock=True)
    _own(plan, current_user, request)
    if plan.status not in (*EDITABLE, WorkPlanStatus.approved):
        raise _fail(409, "work_plan_locked", request)
    later = plan.status == WorkPlanStatus.approved
    item = WorkPlanItem(
        work_plan_id=plan.id, **_item_values(db, plan, owner, payload, request),
        added_later=later, state=ItemState.proposed if later else ItemState.active,
    )
    db.add(item)
    if later:
        _event(db, plan, current_user, "item_proposed", item.title)
        _tell(db, plan, owner, "plan_item_proposed")
    return _done(db, plan, current_user)


@router.put("/items/{item_id}", response_model=WorkPlanOut)
def update_item(
    item_id: int, payload: ItemIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    item, plan, owner = _load_item(db, item_id, current_user, request)
    _own(plan, current_user, request)
    again = plan.status == WorkPlanStatus.approved and item.state == ItemState.rejected
    if plan.status not in EDITABLE and not again:
        raise _fail(409, "work_plan_locked", request)
    for key, value in _item_values(db, plan, owner, payload, request, item.due_date).items():
        setattr(item, key, value)
    if again:  # rad etilgan taklif tuzatilib, yana rozilikka boradi
        item.state, item.decision_note = ItemState.proposed, None
        _event(db, plan, current_user, "item_proposed", item.title)
        _tell(db, plan, owner, "plan_item_proposed")
    else:
        log_action(db, current_user.id, "item_changed", "work_plan", plan.id, {"title": item.title})
    return _done(db, plan, current_user)


@router.delete("/items/{item_id}", response_model=WorkPlanOut)
def delete_item(
    item_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> WorkPlanOut:
    item, plan, _ = _load_item(db, item_id, current_user, request)
    _own(plan, current_user, request)
    if plan.status not in EDITABLE and (plan.status != WorkPlanStatus.approved or item.state == ItemState.active):
        raise _fail(409, "work_plan_locked", request)
    db.delete(item)
    log_action(db, current_user.id, "item_removed", "work_plan", plan.id, {"title": item.title})
    if not _open_proposals(db, plan):
        _settle(db, plan, "plan_item_proposed")
    return _done(db, plan, current_user)


@router.patch("/items/{item_id}/done", response_model=WorkPlanOut)
def mark_done(
    item_id: int, payload: ItemDone, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    item, plan, _ = _load_item(db, item_id, current_user, request)
    _own(plan, current_user, request)
    if plan.status != WorkPlanStatus.approved or item.state != ItemState.active:
        raise _fail(409, "work_plan_not_running", request)
    item.done_quantity, item.done_note = payload.done_quantity, (payload.done_note or "").strip() or None
    log_action(db, current_user.id, "item_done", "work_plan", plan.id, {"title": item.title, "quantity": payload.done_quantity})
    return _done(db, plan, current_user)


@router.post("/items/{item_id}/decide", response_model=WorkPlanOut)
def decide_item(
    item_id: int, payload: DecisionIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    item, plan, owner = _load_item(db, item_id, current_user, request)
    if not is_head(owner, current_user):
        raise _fail(403, "not_enough_permissions", request)
    if item.state != ItemState.proposed or plan.status != WorkPlanStatus.approved:
        raise _fail(409, "work_plan_wrong_step", request)
    item.state = ItemState.active if payload.approve else ItemState.rejected
    item.decision_note = None if payload.approve else payload.comment
    action = "item_accepted" if payload.approve else "item_rejected"
    _event(db, plan, current_user, action, f"{item.title}: {payload.comment}")
    if not _open_proposals(db, plan):
        _settle(db, plan, "plan_item_proposed")
    _tell(db, plan, owner, f"plan_{action}", to_owner=True)
    return _done(db, plan, current_user)


@router.post("/{plan_id}/submit", response_model=WorkPlanOut)
def submit_plan(
    plan_id: int, payload: SubmitIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    plan, owner = _load(db, plan_id, current_user, request, lock=True)
    _own(plan, current_user, request)
    if plan.status not in EDITABLE:
        raise _fail(409, "work_plan_wrong_step", request)
    present = set(db.scalars(select(WorkPlanItem.section).where(
        WorkPlanItem.work_plan_id == plan.id, WorkPlanItem.state == ItemState.active
    )).all())
    if any(section not in present for section in REQUIRED_SECTIONS):
        raise _fail(409, "work_plan_sections_missing", request)
    # Mudiri yo'q xodim (shu jumladan mudirning o'zi) rejasi to'g'ridan-to'g'ri tasdiqlovchiga boradi.
    plan.status = WorkPlanStatus.submitted if owner.manager_id else WorkPlanStatus.agreed
    _event(db, plan, current_user, "submitted", payload.comment)
    _settle(db, plan, "plan_returned")
    _tell(db, plan, owner, "plan_submitted")
    return _done(db, plan, current_user)


@router.post("/{plan_id}/decide", response_model=WorkPlanOut)
def decide_plan(
    plan_id: int, payload: DecisionIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    """Navbatdagi bosqich egasi: mudir kelishadi, prorektor tasdiqlaydi, mudir yillik hisobotni qabul qiladi."""
    plan, owner = _load(db, plan_id, current_user, request, lock=True)
    if not is_waiting_for(plan, owner, current_user):
        raise _fail(409, "work_plan_wrong_step", request)
    _settle(db, plan, "plan_submitted", "plan_reported")
    if plan.status == WorkPlanStatus.reported:
        if payload.approve and not db.scalar(select(WorkPlanEvent.id).where(
            WorkPlanEvent.work_plan_id == plan.id, WorkPlanEvent.action == "reviewed", WorkPlanEvent.semester == 2
        ).limit(1)):
            raise _fail(409, "work_plan_review_first", request)
        plan.status = WorkPlanStatus.closed if payload.approve else WorkPlanStatus.approved
        action = "report_accepted" if payload.approve else "report_returned"
    elif not payload.approve:
        plan.status, action = WorkPlanStatus.returned, "returned"
    elif plan.status == WorkPlanStatus.submitted:
        plan.status, action = WorkPlanStatus.agreed, "agreed"
        _tell(db, plan, owner, "plan_submitted", to_approver=True)
    else:
        plan.status, action = WorkPlanStatus.approved, "approved"
    _event(db, plan, current_user, action, payload.comment)
    _tell(db, plan, owner, f"plan_{action}", to_owner=True)
    return _done(db, plan, current_user)


@router.post("/{plan_id}/reopen", response_model=WorkPlanOut)
def reopen_plan(
    plan_id: int, payload: CommentIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    """Tasdiqlangan rejani tuzatishga qaytarish - faqat tasdiqlagan rahbar, izoh bilan."""
    plan, owner = _load(db, plan_id, current_user, request, lock=True)
    if not can_approve(owner, current_user):
        raise _fail(403, "not_enough_permissions", request)
    if plan.status != WorkPlanStatus.approved:
        raise _fail(409, "work_plan_wrong_step", request)
    plan.status = WorkPlanStatus.returned
    _settle(db, plan, "plan_item_proposed", "plan_report_returned")
    _event(db, plan, current_user, "returned", payload.comment)
    _tell(db, plan, owner, "plan_returned", to_owner=True)
    return _done(db, plan, current_user)


@router.post("/{plan_id}/review", response_model=WorkPlanOut)
def review_semester(
    plan_id: int, payload: ReviewIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    """Semestr yakunidagi oraliq tahlil (KPI Nizomi 2.2-band, 3076-son 4-band)."""
    plan, owner = _load(db, plan_id, current_user, request, lock=True)
    if not is_head(owner, current_user):
        raise _fail(403, "not_enough_permissions", request)
    if plan.status not in (WorkPlanStatus.approved, WorkPlanStatus.reported):
        raise _fail(409, "work_plan_wrong_step", request)
    opens = review_opens(plan.period, payload.semester)
    if date.today() < opens:
        raise _fail(409, "work_plan_review_too_early", request, date=opens.strftime("%d.%m.%Y"))
    _event(db, plan, current_user, "reviewed", payload.comment, semester=payload.semester, verdict=payload.verdict)
    _tell(db, plan, owner, "plan_reviewed", to_owner=True)
    return _done(db, plan, current_user)


@router.post("/{plan_id}/report", response_model=WorkPlanOut)
def submit_report(
    plan_id: int, payload: CommentIn, request: Request, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkPlanOut:
    """Yil yakunidagi shaxsiy hisobot - kafedra tasdig'iga (KPI Nizomi 2.2-band)."""
    plan, owner = _load(db, plan_id, current_user, request, lock=True)
    _own(plan, current_user, request)
    if plan.status != WorkPlanStatus.approved:
        raise _fail(409, "work_plan_wrong_step", request)
    if _open_proposals(db, plan):
        raise _fail(409, "work_plan_proposals_open", request)
    start = plan_report_opens(plan.period)
    if date.today() < start:
        raise _fail(409, "work_plan_report_too_early", request, date=start.strftime("%d.%m.%Y"))
    plan.status = WorkPlanStatus.reported
    _event(db, plan, current_user, "reported", payload.comment)
    _settle(db, plan, "plan_report_returned")
    _tell(db, plan, owner, "plan_reported")
    return _done(db, plan, current_user)


@router.post("/{plan_id}/hemis", response_model=WorkPlanOut)
def refresh_from_hemis(
    plan_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> WorkPlanOut:
    plan, owner = _load(db, plan_id, current_user, request)
    _own(plan, current_user, request)
    if plan.status == WorkPlanStatus.closed:
        raise _fail(409, "work_plan_locked", request)
    try:
        refresh_plan_hours(db, owner, plan.period)
    except HemisRestError:
        raise _fail(502, "work_plan_hemis_failed", request)
    log_action(db, current_user.id, "hours_refreshed", "work_plan", plan.id)
    return _done(db, plan, current_user)
