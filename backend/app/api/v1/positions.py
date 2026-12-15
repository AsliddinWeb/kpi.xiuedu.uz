from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import CONFIG_ROLES, MONITOR_ROLES, require_role
from app.core.i18n import get_locale, t
from app.db.session import get_db
from app.models.position import Position
from app.models.user import User
from app.schemas.organization import PositionNorm, PositionOut, PositionUpdate
from app.services.audit import log_action

router = APIRouter(prefix="/positions", tags=["positions"])


def _norms(db: Session) -> list[PositionNorm]:
    """Faqat KPI jadvali biriktirilgan o'qituvchilarning lavozimlari."""
    rows = db.execute(
        select(Position.title, func.max(Position.minimal_score), func.count(User.id))
        .join(User, User.position_id == Position.id)
        .where(User.kpi_template_id.is_not(None), User.is_active.is_(True)).group_by(Position.title).order_by(Position.title)
    ).all()
    return [PositionNorm(title=title, minimal_score=score, teacher_count=count) for title, score, count in rows]


@router.get("/norms", response_model=list[PositionNorm])
def list_norms(db: Session = Depends(get_db), current_user: User = Depends(require_role(*MONITOR_ROLES))) -> list[PositionNorm]:
    return _norms(db)


@router.put("/norms", response_model=list[PositionNorm])
def set_norm(
    payload: PositionNorm, db: Session = Depends(get_db), current_user: User = Depends(require_role(*CONFIG_ROLES))
) -> list[PositionNorm]:
    """Nizom 3.3-3.4: lavozim bo'yicha minimal ball. Barcha kafedralardagi shu lavozimga qo'llanadi."""
    db.execute(update(Position).where(Position.title == payload.title).values(minimal_score=payload.minimal_score))
    log_action(
        db, current_user.id, "set_norm", "position", None,
        details={"title": payload.title, "minimal_score": payload.minimal_score},
    )
    db.commit()
    return _norms(db)


@router.patch("/{position_id}", response_model=PositionOut)
def update_position(
    position_id: int,
    payload: PositionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> PositionOut:
    locale = get_locale(request)
    position = db.get(Position, position_id)
    if position is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("position_not_found", locale))

    if payload.title is not None:
        position.title = payload.title
    # Bo'sh yuborilgan qiymat - tozalash, umuman yuborilmagani - tegmaslik.
    if "bonus_fund" in payload.model_fields_set:
        position.bonus_fund = payload.bonus_fund
    if "minimal_score" in payload.model_fields_set:
        position.minimal_score = payload.minimal_score

    log_action(db, current_user.id, "update", "position", position.id)
    db.commit()
    db.refresh(position)
    return PositionOut.model_validate(position)


@router.delete("/{position_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_position(
    position_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> None:
    locale = get_locale(request)
    position = db.get(Position, position_id)
    if position is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("position_not_found", locale))

    has_users = db.scalar(select(User).where(User.position_id == position_id)) is not None
    if has_users:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("position_in_use", locale))

    log_action(db, current_user.id, "delete", "position", position.id)
    db.delete(position)
    db.commit()
