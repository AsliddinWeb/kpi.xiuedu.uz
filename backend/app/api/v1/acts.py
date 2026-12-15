"""Xato amalni qaytarish aktlari: izoh bilan tuziladi, faqat administrator ruxsati bilan kuchga kiradi."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import CONFIG_ROLES, MONITOR_ROLES, get_current_user, require_role, review_categories
from app.core.i18n import get_locale, t
from app.db.session import get_db
from app.models.ariza import Ariza, ArizaStatus
from app.models.category_responsible import CategoryResponsible
from app.models.correction_act import CorrectionAct, CorrectionActStatus
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.models.leader_recommendation import LeaderRecommendation
from app.models.user import User, UserRole
from app.schemas.ariza import ActCreate, ActDecision, ActOut
from app.services.arizalar import add_event, by_id, category_code_of, has_pending_act, own_href, review_href, score_href, serialize
from app.services.audit import log_action
from app.services.notifications import notify, settle, user_ids_with_roles
from app.services.scoring import closed_ariza_ids, recompute_kpi_result

router = APIRouter(prefix="/acts", tags=["acts"])


def _fail(code: int, key: str, request: Request) -> HTTPException:
    return HTTPException(status_code=code, detail=t(key, get_locale(request)))


def _subject_id(act: CorrectionAct) -> int | None:
    return act.snapshot.get("user_id")


def _href(act: CorrectionAct) -> str:
    return f"/dashboard/acts?act={act.id}"


def _about(act: CorrectionAct) -> dict:
    """Xabar nima haqidaligi: hujjat nomi yoki qaysi rahbarning tavsiya bali."""
    return {"title": act.snapshot["title"]} if act.ariza_id else {"slot": act.snapshot["slot"]}


def _can_decide(act: CorrectionAct, user: User) -> bool:
    """O'zi so'ragan yoki o'ziga tegishli aktni hech kim o'zi tasdiqlay olmaydi."""
    return (
        act.status == CorrectionActStatus.pending and user.role in CONFIG_ROLES
        and user.id not in (act.requested_by_id, _subject_id(act))
    )


def _to_out(db: Session, acts: list[CorrectionAct], viewer: User) -> list[ActOut]:
    users = by_id(db, User, [u for a in acts for u in (a.requested_by_id, a.decided_by_id)])
    return [
        ActOut(
            id=a.id, number=a.number, kind="ariza" if a.ariza_id else "recommendation", ariza_id=a.ariza_id,
            snapshot=a.snapshot, reason=a.reason, status=a.status.value, requested_by_id=a.requested_by_id,
            requested_by_name=users[a.requested_by_id].full_name, requested_at=a.requested_at,
            decided_by_name=users[a.decided_by_id].full_name if a.decided_by_id else None, decided_at=a.decided_at,
            decision_comment=a.decision_comment, can_decide=_can_decide(a, viewer),
        ) for a in acts
    ]


def _ariza_snapshot(db: Session, ariza: Ariza, user: User, request: Request) -> dict:
    """Aktni kim tuza oladi: oxirgi amalni bajargan tomon yoki bahodan norozi o'qituvchining o'zi."""
    if ariza.status == ArizaStatus.scored:
        allowed = user.role == UserRole.quality_control or user.id == ariza.user_id
    elif ariza.status in (ArizaStatus.verified, ArizaStatus.returned):
        allowed = category_code_of(db, ariza) in review_categories(db, user) and user.id != ariza.user_id
    else:
        raise _fail(409, "act_nothing_to_undo", request)
    if not allowed:
        raise _fail(403, "not_enough_permissions", request)
    data = serialize(db, [ariza])[0]
    keys = (
        "user_id", "user_full_name", "user_department", "user_position", "period", "status", "title", "category_code",
        "indicator_number", "indicator_name", "sub_item_letter", "sub_item_label", "raw_score", "awarded_score",
        "reviewer_name", "reviewer_comment", "scorer_name", "scorer_comment",
    )
    return {k: getattr(data, k) for k in keys}


@router.post("", response_model=ActOut, status_code=status.HTTP_201_CREATED)
def create_act(
    payload: ActCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> ActOut:
    if (payload.ariza_id is None) == (payload.recommendation_id is None):
        raise _fail(400, "act_target_required", request)

    if payload.ariza_id is not None:
        ariza = db.scalar(select(Ariza).where(Ariza.id == payload.ariza_id, Ariza.deleted_at.is_(None)).with_for_update())
        if ariza is None:
            raise _fail(404, "ariza_not_found", request)
        if has_pending_act(db, ariza.id):
            raise _fail(409, "ariza_has_pending_act", request)
        snapshot = _ariza_snapshot(db, ariza, current_user, request)
    else:
        rec = db.scalar(select(LeaderRecommendation).where(LeaderRecommendation.id == payload.recommendation_id).with_for_update())
        if rec is None or rec.slot != current_user.role.value:
            raise _fail(404, "recommendation_not_found", request)
        if db.scalar(select(CorrectionAct.id).where(
            CorrectionAct.recommendation_id == rec.id, CorrectionAct.status == CorrectionActStatus.pending
        )) is not None:
            raise _fail(409, "ariza_has_pending_act", request)
        teacher = db.get(User, rec.user_id)
        snapshot = {
            "user_id": teacher.id, "user_full_name": teacher.full_name, "period": rec.period, "slot": rec.slot,
            "awarded_score": rec.score, "comment": rec.comment,
        }

    act = CorrectionAct(
        ariza_id=payload.ariza_id, recommendation_id=payload.recommendation_id, snapshot=snapshot,
        reason=payload.reason, requested_by_id=current_user.id,
    )
    db.add(act)
    db.flush()
    act.number = f"AKT-{datetime.now(timezone.utc).year}-{act.id:04d}"
    if payload.ariza_id is not None:
        add_event(db, ariza, current_user, "act_requested", payload.reason)
    subject_id = snapshot["user_id"]
    if subject_id != current_user.id:
        notify(
            db, [subject_id], "act_opened", {"number": act.number, "name": current_user.full_name, **_about(act), "reason": payload.reason},
            own_href(act.ariza_id) if act.ariza_id else "/dashboard/acts",
        )
    admins = [i for i in user_ids_with_roles(db, UserRole.admin, UserRole.super_admin) if i != current_user.id]
    notify(db, admins, "act_requested", {"number": act.number, "name": current_user.full_name, **_about(act)}, _href(act))
    log_action(db, current_user.id, "create", "correction_act", act.id)
    db.commit()
    return _to_out(db, [act], current_user)[0]


@router.get("", response_model=list[ActOut])
def list_acts(
    status_filter: CorrectionActStatus | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ActOut]:
    query = select(CorrectionAct)
    if status_filter:
        query = query.where(CorrectionAct.status == status_filter)
    if current_user.role not in MONITOR_ROLES:
        own = select(Ariza.id).where(Ariza.user_id == current_user.id)
        query = query.where(or_(
            CorrectionAct.requested_by_id == current_user.id, CorrectionAct.ariza_id.in_(own),
            CorrectionAct.snapshot["user_id"].as_integer() == current_user.id,
        ))
    acts = list(db.scalars(query.order_by(CorrectionAct.id.desc()).limit(500)).all())
    return _to_out(db, acts, current_user)


@router.get("/{act_id}", response_model=ActOut)
def get_act(
    act_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> ActOut:
    act = db.get(CorrectionAct, act_id)
    if act is None or (
        current_user.role not in MONITOR_ROLES and current_user.id not in (act.requested_by_id, _subject_id(act))
    ):
        raise _fail(404, "act_not_found", request)
    return _to_out(db, [act], current_user)[0]


def _undo_ariza(db: Session, ariza: Ariza) -> None:
    if ariza.status == ArizaStatus.scored:
        ariza.status = ArizaStatus.verified
        ariza.raw_score = ariza.awarded_score = ariza.scored_by_id = ariza.scorer_comment = ariza.scored_at = None
    else:
        ariza.status = ArizaStatus.submitted
        ariza.reviewer_id = ariza.reviewer_comment = ariza.reviewed_at = None


def _notify_decision(db: Session, act: CorrectionAct, admin: User, payload: ActDecision) -> None:
    settle(db, ["act_requested"], _href(act))
    params = {"number": act.number, "comment": payload.comment, **_about(act)}
    told = {admin.id}
    if payload.approve and act.ariza_id:
        # Bekor qilingan qarorni qayta qabul qiladigan odamlar: ular uchun bu yangi ish.
        subject_id = _subject_id(act)
        again = {**params, "name": act.snapshot["user_full_name"]}
        if act.snapshot["status"] == ArizaStatus.scored.value:
            if act.ariza_id not in closed_ariza_ids(db):
                ids = set(user_ids_with_roles(db, UserRole.quality_control)) - {subject_id}
                notify(db, ids, "ariza_rescore", again, score_href(act.ariza_id))
                told |= ids
        else:
            settle(db, ["ariza_ready_to_score", "ariza_rescore"], score_href(act.ariza_id))
            settle(db, ["ariza_returned"], own_href(act.ariza_id))
            ids = set(db.scalars(
                select(CategoryResponsible.user_id).where(CategoryResponsible.category_code == act.snapshot["category_code"])
            ).all()) - {subject_id}
            notify(db, ids, "ariza_rereview", again, review_href(act.ariza_id))
            told |= ids
    for uid in {act.requested_by_id, _subject_id(act)} - told - {None}:
        own = uid == _subject_id(act) and act.ariza_id
        notify(db, [uid], "act_approved" if payload.approve else "act_rejected", params, own_href(act.ariza_id) if own else _href(act))


@router.post("/{act_id}/decide", response_model=ActOut)
def decide_act(
    act_id: int,
    payload: ActDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*CONFIG_ROLES)),
) -> ActOut:
    act = db.scalar(select(CorrectionAct).where(CorrectionAct.id == act_id).with_for_update())
    if act is None:
        raise _fail(404, "act_not_found", request)
    if act.status != CorrectionActStatus.pending:
        raise _fail(409, "act_already_decided", request)
    if not _can_decide(act, current_user):
        raise _fail(403, "act_self_decision", request)

    if act.ariza_id:
        ariza = db.scalar(select(Ariza).where(Ariza.id == act.ariza_id).with_for_update())
        add_event(db, ariza, current_user, "act_approved" if payload.approve else "act_rejected", payload.comment)
        if payload.approve:
            if ariza.deleted_at is not None or ariza.status.value != act.snapshot["status"]:
                raise _fail(409, "act_stale", request)
            _undo_ariza(db, ariza)
    elif payload.approve:
        rec = db.get(LeaderRecommendation, act.recommendation_id) if act.recommendation_id else None
        if rec is None:
            raise _fail(409, "act_stale", request)
        db.delete(rec)

    act.status = CorrectionActStatus.approved if payload.approve else CorrectionActStatus.rejected
    act.decided_by_id = current_user.id
    act.decided_at = datetime.now(timezone.utc)
    act.decision_comment = payload.comment

    if payload.approve:
        user_id, period = act.snapshot["user_id"], act.snapshot["period"]
        db.flush()
        result = db.scalar(select(KpiResult).where(KpiResult.user_id == user_id, KpiResult.period == period))
        if result is not None and result.status == KpiResultStatus.approved:
            # Tasdiqlangan yakuniy natija ham qayta ochiladi: tuzatishdan keyin yana tasdiqlanadi.
            result.status = KpiResultStatus.computed
            result.approved_at = result.approval_comment = None
            notify(db, [user_id], "result_reopened", {"period": period, "number": act.number}, "/dashboard/my-kpi")
        recompute_kpi_result(db, user_id, period)
    _notify_decision(db, act, current_user, payload)
    log_action(db, current_user.id, "approve" if payload.approve else "reject", "correction_act", act.id)
    db.commit()
    return _to_out(db, [act], current_user)[0]
