from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import MONITOR_ROLES, get_current_user, require_role
from app.core.i18n import get_locale, t
from app.core.periods import current_academic_year
from app.db.session import get_db
from app.models.incentive import Incentive, IncentiveStatus, IncentiveType
from app.models.kpi_result import KpiResult
from app.models.position import Position
from app.models.user import User
from app.schemas.governance import IncentiveCreate, IncentiveOut, IncentiveRecommendationOut, IncentiveRevoke
from app.services.audit import log_action
from app.services.notifications import notify
from app.services.governance import INCENTIVE_THRESHOLD_RATIO

router = APIRouter(prefix="/incentives", tags=["incentives"])


def _to_out(db: Session, incentive: Incentive) -> IncentiveOut:
    user = db.get(User, incentive.user_id)
    return IncentiveOut(
        id=incentive.id,
        user_id=incentive.user_id,
        user_full_name=user.full_name if user else "",
        period=incentive.period,
        type=incentive.type.value,
        title=incentive.title,
        description=incentive.description,
        amount=incentive.amount,
        decided_by_id=incentive.decided_by_id,
        decided_at=incentive.decided_at,
        status=incentive.status.value,
        revoked_at=incentive.revoked_at,
        revoked_reason=incentive.revoked_reason,
    )


@router.get("", response_model=list[IncentiveOut])
def list_incentives(
    request: Request,
    user_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[IncentiveOut]:
    locale = get_locale(request)
    query = select(Incentive)
    if user_id is not None:
        if current_user.id != user_id and current_user.role not in MONITOR_ROLES:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))
        query = query.where(Incentive.user_id == user_id)
    elif current_user.role not in MONITOR_ROLES:
        query = query.where(Incentive.user_id == current_user.id)

    incentives = db.scalars(query.order_by(Incentive.decided_at.desc())).all()
    return [_to_out(db, i) for i in incentives]


@router.get("/recommendations", response_model=list[IncentiveRecommendationOut])
def recommend_incentives(
    period: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> list[IncentiveRecommendationOut]:
    """Nizom 4.3: users whose score is >= 150% of their position's minimal_score and who have no active incentive yet."""
    period = period or current_academic_year()
    rewarded = set(
        db.scalars(
            select(Incentive.user_id).where(Incentive.period == period, Incentive.status == IncentiveStatus.active)
        ).all()
    )
    rows = db.execute(
        select(User, Position, KpiResult)
        .join(Position, Position.id == User.position_id)
        .join(KpiResult, (KpiResult.user_id == User.id) & (KpiResult.period == period))
        .where(Position.minimal_score.is_not(None), User.is_active.is_(True))
    ).all()
    out = []
    for user, position, result in rows:
        threshold = position.minimal_score * INCENTIVE_THRESHOLD_RATIO
        if user.id in rewarded or result.total_score < threshold:
            continue
        out.append(
            IncentiveRecommendationOut(
                user_id=user.id,
                full_name=user.full_name,
                position_title=position.title,
                minimal_score=position.minimal_score,
                current_score=result.total_score,
                threshold_score=threshold,
            )
        )
    return sorted(out, key=lambda r: r.current_score, reverse=True)


@router.post("", response_model=IncentiveOut, status_code=status.HTTP_201_CREATED)
def create_incentive(
    payload: IncentiveCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> IncentiveOut:
    locale = get_locale(request)
    if db.get(User, payload.user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", locale))
    try:
        incentive_type = IncentiveType(payload.type)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("invalid_status", locale))

    incentive = Incentive(
        user_id=payload.user_id,
        period=payload.period,
        type=incentive_type,
        title=payload.title,
        description=payload.description,
        amount=payload.amount,
        decided_by_id=current_user.id,
    )
    db.add(incentive)
    db.flush()

    notify(db, [incentive.user_id], "incentive_given", {"title": incentive.title}, "/dashboard/governance?tab=incentives")
    log_action(db, current_user.id, "create", "incentive", incentive.id)
    db.commit()
    db.refresh(incentive)
    return _to_out(db, incentive)


@router.patch("/{incentive_id}/revoke", response_model=IncentiveOut)
def revoke_incentive(
    incentive_id: int,
    payload: IncentiveRevoke,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> IncentiveOut:
    locale = get_locale(request)
    incentive = db.get(Incentive, incentive_id)
    if incentive is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("incentive_not_found", locale))
    if incentive.status == IncentiveStatus.revoked:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("incentive_already_revoked", locale))

    incentive.status = IncentiveStatus.revoked
    incentive.revoked_reason = payload.revoked_reason
    incentive.revoked_at = datetime.now(timezone.utc)

    notify(
        db, [incentive.user_id], "incentive_revoked", {"title": incentive.title, "comment": payload.revoked_reason},
        "/dashboard/governance?tab=incentives",
    )
    log_action(db, current_user.id, "revoke", "incentive", incentive.id)
    db.commit()
    db.refresh(incentive)
    return _to_out(db, incentive)
