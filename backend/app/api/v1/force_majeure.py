from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CONFIG_ROLES, MONITOR_ROLES, get_current_user, require_role
from app.core.i18n import get_locale, t
from app.db.session import get_db
from app.models.force_majeure import ForceMajeureCategory, ForceMajeureDeclaration, ForceMajeureStatus
from app.models.period_deadline import PeriodDeadline
from app.models.user import User, UserRole
from app.schemas.governance import ForceMajeureCreate, ForceMajeureDecision, ForceMajeureOut, PeriodDeadlineIn, PeriodDeadlineOut
from app.services.audit import log_action
from app.services.files import file_response, store_upload
from app.services.governance import (
    FORCE_MAJEURE_LONG_DAYS,
    FORCE_MAJEURE_NOTICE_DAYS,
    effective_ariza_deadline,
    recommendation_window,
    working_days_between,
)
from app.services.notifications import notify, settle, user_ids_with_roles

router = APIRouter(prefix="/force-majeure", tags=["force-majeure"])

# Arizalar hujjatlari bilan bitta volume'da saqlanadi.
HREF = "/dashboard/governance?tab=forceMajeure"
DOCUMENTS_DIR = Path("/data/ariza-files/force-majeure")


def _to_out(db: Session, d: ForceMajeureDeclaration) -> ForceMajeureOut:
    affected = db.get(User, d.affected_user_id) if d.affected_user_id else None
    return ForceMajeureOut(
        id=d.id, declared_by_id=d.declared_by_id, declared_by_name=db.get(User, d.declared_by_id).full_name,
        affected_user_id=d.affected_user_id, affected_user_name=affected.full_name if affected else None,
        period=d.period, category=d.category.value, description=d.description, extension_days=d.extension_days,
        status=d.status.value, started_at=d.started_at, resolved_at=d.resolved_at, event_date=d.event_date,
        expected_end_date=d.expected_end_date,
        is_long_term=bool(
            d.event_date and d.expected_end_date and (d.expected_end_date - d.event_date).days > FORCE_MAJEURE_LONG_DAYS
        ),
        document_name=d.document_name, decision_comment=d.decision_comment, late_notice=d.late_notice,
    )


def _get(db: Session, declaration_id: int, request: Request) -> ForceMajeureDeclaration:
    declaration = db.get(ForceMajeureDeclaration, declaration_id)
    if declaration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("force_majeure_not_found", get_locale(request)))
    return declaration


@router.get("", response_model=list[ForceMajeureOut])
def list_force_majeure(
    period: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ForceMajeureOut]:
    query = select(ForceMajeureDeclaration)
    if period:
        query = query.where(ForceMajeureDeclaration.period == period)
    if current_user.role not in MONITOR_ROLES:
        query = query.where(
            (ForceMajeureDeclaration.affected_user_id == current_user.id)
            | (ForceMajeureDeclaration.declared_by_id == current_user.id)
            | (ForceMajeureDeclaration.affected_user_id.is_(None))
        )
    return [_to_out(db, d) for d in db.scalars(query.order_by(ForceMajeureDeclaration.started_at.desc())).all()]


@router.post("", response_model=ForceMajeureOut, status_code=status.HTTP_201_CREATED)
def declare_force_majeure(
    payload: ForceMajeureCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ForceMajeureOut:
    """Nizom 5: holatdan zarar ko'rgan tomonning o'zi xabar beradi. Boshqalar nomidan - faqat admin yoki rahbari."""
    locale = get_locale(request)
    affected_id = payload.affected_user_id
    if current_user.role not in CONFIG_ROLES:
        affected_id = affected_id or current_user.id
        if affected_id != current_user.id:
            target = db.get(User, affected_id)
            if current_user.role != UserRole.manager or target is None or target.manager_id != current_user.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))
    elif affected_id is not None and db.get(User, affected_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", locale))
    try:
        category = ForceMajeureCategory(payload.category)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("invalid_status", locale))

    declaration = ForceMajeureDeclaration(
        declared_by_id=current_user.id, affected_user_id=affected_id, period=payload.period, category=category,
        description=payload.description, event_date=payload.event_date, expected_end_date=payload.expected_end_date,
        late_notice=working_days_between(payload.event_date, date.today()) > FORCE_MAJEURE_NOTICE_DAYS,
    )
    db.add(declaration)
    db.flush()
    notify(
        db, [i for i in user_ids_with_roles(db, UserRole.admin, UserRole.super_admin) if i != current_user.id],
        "force_majeure_declared", {"name": current_user.full_name}, f"{HREF}&id={declaration.id}",
    )
    log_action(db, current_user.id, "declare", "force_majeure", declaration.id)
    db.commit()
    return _to_out(db, declaration)


@router.post("/{declaration_id}/document", response_model=ForceMajeureOut)
async def upload_document(
    declaration_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ForceMajeureOut:
    """Holatni tasdiqlovchi hujjat (Nizom 5: ma'lumotnoma, qaror va h.k.)."""
    declaration = _get(db, declaration_id, request)
    if declaration.declared_by_id != current_user.id or declaration.status != ForceMajeureStatus.pending:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", get_locale(request)))
    stored = await store_upload(file, DOCUMENTS_DIR, request)
    declaration.document_path, declaration.document_name = stored.path, stored.original_filename
    log_action(db, current_user.id, "upload_document", "force_majeure", declaration.id)
    db.commit()
    return _to_out(db, declaration)


@router.get("/{declaration_id}/document")
def download_document(
    declaration_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> FileResponse:
    declaration = _get(db, declaration_id, request)
    if current_user.role not in MONITOR_ROLES and current_user.id not in (declaration.declared_by_id, declaration.affected_user_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", get_locale(request)))
    if not declaration.document_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("file_not_found", get_locale(request)))
    return file_response(declaration.document_path, declaration.document_name, request, inline=True)


@router.patch("/{declaration_id}/acknowledge", response_model=ForceMajeureOut)
def acknowledge_force_majeure(
    declaration_id: int,
    payload: ForceMajeureDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*CONFIG_ROLES)),
) -> ForceMajeureOut:
    """Tan olish: ariza muddati shuncha kunga uzayadi."""
    settle(db, ["force_majeure_declared"], f"{HREF}&id={declaration_id}")
    declaration = _get(db, declaration_id, request)
    if declaration.status != ForceMajeureStatus.pending:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=t("invalid_status", get_locale(request)))
    declaration.status = ForceMajeureStatus.acknowledged
    declaration.extension_days = payload.extension_days
    declaration.decision_comment = payload.comment
    notify(
        db, {declaration.declared_by_id, declaration.affected_user_id} - {None, current_user.id},
        "force_majeure_acknowledged", {"days": payload.extension_days, "comment": payload.comment}, HREF,
    )
    log_action(db, current_user.id, "acknowledge", "force_majeure", declaration.id, details={"days": payload.extension_days})
    db.commit()
    return _to_out(db, declaration)


@router.patch("/{declaration_id}/resolve", response_model=ForceMajeureOut)
def resolve_force_majeure(
    declaration_id: int,
    payload: ForceMajeureDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*CONFIG_ROLES)),
) -> ForceMajeureOut:
    """Yakunlash (yoki kutilayotgan bildirishnomani asossiz deb yopish)."""
    declaration = _get(db, declaration_id, request)
    if declaration.status in (ForceMajeureStatus.resolved, ForceMajeureStatus.rejected):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=t("invalid_status", get_locale(request)))
    rejected = declaration.status == ForceMajeureStatus.pending
    declaration.status = ForceMajeureStatus.rejected if rejected else ForceMajeureStatus.resolved
    declaration.resolved_at = datetime.now(timezone.utc)
    declaration.decision_comment = payload.comment
    settle(db, ["force_majeure_declared"], f"{HREF}&id={declaration.id}")
    notify(
        db, {declaration.declared_by_id, declaration.affected_user_id} - {None, current_user.id},
        "force_majeure_rejected" if rejected else "force_majeure_resolved", {"comment": payload.comment}, HREF,
    )
    log_action(db, current_user.id, "reject" if rejected else "resolve", "force_majeure", declaration.id)
    db.commit()
    return _to_out(db, declaration)


def _deadline_out(db: Session, user: User, period: str) -> PeriodDeadlineOut:
    base, extension, effective = effective_ariza_deadline(db, user.id, period)
    start, end = recommendation_window(db, period)
    return PeriodDeadlineOut(
        period=period, ariza_deadline=base, extension_days=extension, effective_deadline=effective,
        recommendation_from=start, recommendation_until=end,
    )


@router.get("/deadlines/{period}", response_model=PeriodDeadlineOut)
def get_period_deadline(
    period: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PeriodDeadlineOut:
    return _deadline_out(db, current_user, period)


@router.put("/deadlines/{period}", response_model=PeriodDeadlineOut)
def set_period_deadline(
    period: str,
    payload: PeriodDeadlineIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*CONFIG_ROLES)),
) -> PeriodDeadlineOut:
    row = db.scalar(select(PeriodDeadline).where(PeriodDeadline.period == period))
    if row is None:
        row = PeriodDeadline(period=period, ariza_deadline=payload.ariza_deadline)
        db.add(row)
    else:
        row.ariza_deadline = payload.ariza_deadline
    row.recommendation_from = payload.recommendation_from
    row.recommendation_until = payload.recommendation_until
    log_action(db, current_user.id, "set_deadline", "period_deadline", None, details=payload.model_dump(mode="json"))
    db.commit()
    return _deadline_out(db, current_user, period)
