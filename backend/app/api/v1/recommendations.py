"""Nizom 25-band: yil yakunida rektor va prorektorlarning har biri har bir o'qituvchiga 0-2,5 ball beradi."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import RECTOR_ROLES, require_role
from app.core.i18n import get_locale, t
from app.core.periods import current_academic_year
from app.db.session import get_db
from app.models.correction_act import CorrectionAct, CorrectionActStatus
from app.models.department import Department
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.kpi_category import KpiCategory
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.models.kpi_template import KpiTemplate
from app.models.leader_recommendation import LeaderRecommendation
from app.models.position import Position
from app.models.user import User
from app.nizom.definition import LEADER_SLOTS
from app.schemas.ariza import RecommendationCreate, RecommendationRow, RecommendationSheet
from app.services.arizalar import by_id
from app.services.audit import log_action
from app.services.governance import recommendation_window
from app.services.notifications import notify
from app.services.scoring import is_result_approved, leader_total, recompute_kpi_result

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


def _teachers(db: Session, viewer: User, period: str) -> list[User]:
    return list(db.scalars(
        select(User).join(KpiTemplate, KpiTemplate.id == User.kpi_template_id)
        .where(User.is_active.is_(True), User.id != viewer.id, KpiTemplate.academic_year == period)
        .order_by(User.full_name)
    ).all())


def _slot_max(db: Session, user: User, slot: str) -> float:
    return db.scalar(
        select(KpiIndicatorSubItem.max_score).join(KpiIndicator, KpiIndicator.id == KpiIndicatorSubItem.kpi_indicator_id)
        .join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .where(KpiCategory.kpi_template_id == user.kpi_template_id, KpiIndicatorSubItem.key == LEADER_SLOTS[slot])
    ) or 2.5


def _sheet(db: Session, viewer: User, period: str) -> RecommendationSheet:
    slot = viewer.role.value
    teachers = _teachers(db, viewer, period)
    departments = by_id(db, Department, (u.department_id for u in teachers))
    positions = by_id(db, Position, (u.position_id for u in teachers))
    given = {
        r.user_id: r for r in db.scalars(
            select(LeaderRecommendation).where(LeaderRecommendation.period == period, LeaderRecommendation.slot == slot)
        ).all()
    }
    pending = set(db.scalars(
        select(CorrectionAct.recommendation_id).where(
            CorrectionAct.status == CorrectionActStatus.pending, CorrectionAct.recommendation_id.is_not(None)
        )
    ).all())
    results = {r.user_id: r for r in db.scalars(select(KpiResult).where(KpiResult.period == period)).all()}
    start, end = recommendation_window(db, period)
    rows = []
    for u in teachers:
        rec = given.get(u.id)
        rows.append(RecommendationRow(
            user_id=u.id, full_name=u.full_name,
            department_name=departments[u.department_id].name if u.department_id in departments else None,
            position_title=positions[u.position_id].title if u.position_id in positions else None,
            image_url=u.hemis_image_url or u.hemis_picture_url, track=u.kpi_track,
            base_score=round((results[u.id].total_score if u.id in results else 0.0) - leader_total(db, u.id, period), 2),
            recommendation_id=rec.id if rec else None, score=rec.score if rec else None,
            comment=rec.comment if rec else None, given_at=rec.given_at if rec else None,
            has_pending_act=bool(rec and rec.id in pending),
            is_final=u.id in results and results[u.id].status == KpiResultStatus.approved,
        ))
    return RecommendationSheet(
        period=period, slot=slot, max_score=2.5, open_from=start.isoformat(), open_until=end.isoformat(),
        is_open=start <= date.today() <= end, rows=rows,
    )


@router.get("", response_model=RecommendationSheet)
def get_sheet(
    db: Session = Depends(get_db), current_user: User = Depends(require_role(*RECTOR_ROLES))
) -> RecommendationSheet:
    return _sheet(db, current_user, current_academic_year())


@router.post("", response_model=RecommendationSheet)
def give_recommendations(
    payload: RecommendationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*RECTOR_ROLES)),
) -> RecommendationSheet:
    """Bir yoki bir nechta o'qituvchiga ball. Qo'yilgan ball faqat akt orqali o'zgaradi."""
    locale = get_locale(request)
    period, slot = current_academic_year(), current_user.role.value
    start, end = recommendation_window(db, period)
    if not start <= date.today() <= end:
        raise HTTPException(status_code=409, detail=t("recommendation_window_closed", locale))

    teachers = {u.id: u for u in _teachers(db, current_user, period)}
    for user_id in dict.fromkeys(payload.user_ids):
        teacher = teachers.get(user_id)
        if teacher is None:
            raise HTTPException(status_code=404, detail=t("user_not_found", locale))
        if payload.score > _slot_max(db, teacher, slot):
            raise HTTPException(status_code=400, detail=t("score_exceeds_max", locale))
        if is_result_approved(db, user_id, period):
            raise HTTPException(status_code=409, detail=f'{teacher.full_name}: {t("result_already_approved", locale)}')
        if db.scalar(select(LeaderRecommendation.id).where(
            LeaderRecommendation.user_id == user_id, LeaderRecommendation.period == period, LeaderRecommendation.slot == slot
        )) is not None:
            raise HTTPException(status_code=409, detail=f'{teacher.full_name}: {t("recommendation_exists", locale)}')
        rec = LeaderRecommendation(
            user_id=user_id, period=period, slot=slot, score=payload.score, comment=payload.comment,
            given_by_id=current_user.id,
        )
        db.add(rec)
        db.flush()
        recompute_kpi_result(db, user_id, period)
        notify(db, [user_id], "recommendation_given", {"slot": slot, "score": payload.score}, "/dashboard/my-kpi")
        log_action(db, current_user.id, "recommend", "user", user_id, details={"slot": slot, "score": payload.score})
    db.commit()
    return _sheet(db, current_user, period)
