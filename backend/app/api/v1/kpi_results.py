from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import MONITOR_ROLES, get_current_user, require_role
from app.core.i18n import get_locale, t
from app.db.session import get_db
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.models.user import User
from app.schemas.kpi_result import ApproveResultRequest, KpiResultOut
from app.services.audit import log_action
from app.services.governance import missing_recommendations, recommendation_window
from app.services.notifications import notify
from app.services.scoring import unfinished_counts

router = APIRouter(prefix="/kpi-results", tags=["kpi-results"])


def _to_out(result: KpiResult, unfinished: int = 0, missing: list[str] | None = None) -> KpiResultOut:
    return KpiResultOut(
        id=result.id,
        user_id=result.user_id,
        kpi_template_id=result.kpi_template_id,
        period=result.period,
        total_score=result.total_score,
        category_breakdown=result.category_breakdown,
        status=result.status.value,
        approval_comment=result.approval_comment,
        approved_at=result.approved_at,
        computed_at=result.computed_at,
        unfinished=unfinished,
        missing_leaders=missing or [],
    )


@router.get("", response_model=list[KpiResultOut])
def list_kpi_results(
    request: Request,
    user_id: int | None = None,
    period: str | None = None,
    status_filter: KpiResultStatus | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[KpiResultOut]:
    locale = get_locale(request)
    query = select(KpiResult)

    if user_id is not None:
        if current_user.id != user_id and current_user.role not in MONITOR_ROLES:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))
        query = query.where(KpiResult.user_id == user_id)
    elif current_user.role not in MONITOR_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))

    if period:
        query = query.where(KpiResult.period == period)
    if status_filter:
        query = query.where(KpiResult.status == status_filter)
    results = db.scalars(query).all()
    unfinished = {p: unfinished_counts(db, p) for p in {r.period for r in results}}
    missing = {p: missing_recommendations(db, p) for p in unfinished}
    return [
        _to_out(r, unfinished[r.period].get(r.user_id, 0), [] if r.status == KpiResultStatus.approved else missing[r.period].get(r.user_id))
        for r in results
    ]


@router.patch("/{result_id}/approve", response_model=KpiResultOut)
def approve_kpi_result(
    result_id: int,
    payload: ApproveResultRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> KpiResultOut:
    locale = get_locale(request)
    result = db.get(KpiResult, result_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("kpi_result_not_found", locale))

    if result.status == KpiResultStatus.approved:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=t("result_already_approved", locale))
    if result.user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("own_result_forbidden", locale))

    # Nizom 1.5: natija o'quv yili yakunida va barcha hujjatlar ko'rib bo'lingandan keyin tasdiqlanadi.
    start, _ = recommendation_window(db, result.period)
    if date.today() < start:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=t("result_year_not_ended", locale, date=f"{start:%d.%m.%Y}"))
    unfinished = unfinished_counts(db, result.period).get(result.user_id, 0)
    if unfinished:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=t("result_has_unfinished", locale, n=unfinished))
    missing = missing_recommendations(db, result.period).get(result.user_id)
    if missing:
        names = ", ".join(t(f"slot_{slot}", locale) for slot in missing)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=t("result_waits_leaders", locale, names=names))

    result.status = KpiResultStatus.approved
    result.approval_comment = payload.comment
    result.approved_at = datetime.now(timezone.utc)

    notify(db, [result.user_id], "result_approved", {"period": result.period, "score": result.total_score}, "/dashboard/my-kpi")
    log_action(db, current_user.id, "approve", "kpi_result", result.id, details={"score": result.total_score})
    db.commit()
    db.refresh(result)
    return _to_out(result)
