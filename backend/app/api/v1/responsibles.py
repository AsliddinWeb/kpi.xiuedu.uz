"""Yo'nalish mas'ullari: kim qaysi yo'nalish bo'yicha xulosa beradi."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import CONFIG_ROLES, MONITOR_ROLES, require_role
from app.core.i18n import get_locale, t
from app.db.session import get_db
from app.models.category_responsible import CategoryResponsible
from app.models.department import Department
from app.models.user import User
from app.nizom.definition import REVIEWABLE_CATEGORY_CODES
from app.schemas.ariza import ResponsibleOut, ResponsibleUpdate, ResponsibleUser
from app.services.arizalar import by_id
from app.services.audit import log_action
from app.services.duties import RESPONSIBLE_ROLES
from app.services.notifications import notify, settle

router = APIRouter(prefix="/responsibles", tags=["responsibles"])


def _all(db: Session) -> list[ResponsibleOut]:
    rows = db.scalars(select(CategoryResponsible).order_by(CategoryResponsible.id)).all()
    users = by_id(db, User, (r.user_id for r in rows))
    departments = by_id(db, Department, (u.department_id for u in users.values()))
    return [
        ResponsibleOut(category_code=code, users=[
            ResponsibleUser(
                id=u.id, full_name=u.full_name, email=u.email,
                department_name=departments[u.department_id].name if u.department_id in departments else None,
            ) for u in (users[r.user_id] for r in rows if r.category_code == code) if u.is_active
        ]) for code in REVIEWABLE_CATEGORY_CODES
    ]


@router.get("", response_model=list[ResponsibleOut])
def list_responsibles(db: Session = Depends(get_db), current_user: User = Depends(require_role(*MONITOR_ROLES))) -> list[ResponsibleOut]:
    return _all(db)


@router.put("/{category_code}", response_model=list[ResponsibleOut])
def set_responsibles(
    category_code: str,
    payload: ResponsibleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*CONFIG_ROLES)),
) -> list[ResponsibleOut]:
    locale = get_locale(request)
    if category_code not in REVIEWABLE_CATEGORY_CODES:
        raise HTTPException(status_code=404, detail=t("kpi_category_not_found", locale))
    wanted = set(payload.user_ids)
    users = by_id(db, User, wanted)
    if len(users) != len(wanted) or any(not u.is_active for u in users.values()):
        raise HTTPException(status_code=404, detail=t("user_not_found", locale))
    if any(u.role not in RESPONSIBLE_ROLES for u in users.values()):
        raise HTTPException(status_code=400, detail=t("responsible_role_conflict", locale))

    current = set(db.scalars(select(CategoryResponsible.user_id).where(CategoryResponsible.category_code == category_code)).all())
    db.execute(delete(CategoryResponsible).where(
        CategoryResponsible.category_code == category_code, CategoryResponsible.user_id.in_(current - wanted)
    ))
    db.add_all(CategoryResponsible(category_code=category_code, user_id=uid) for uid in wanted - current)
    notify(db, wanted - current, "responsible_assigned", {"category": category_code}, "/dashboard/review")
    for uid in wanted - current:
        settle(db, ["duty_needed"], f"/dashboard/employees/{uid}")
    log_action(
        db, current_user.id, "set_responsibles", "kpi_category", None,
        details={"category": category_code, "before": sorted(current), "after": sorted(wanted)},
    )
    db.commit()
    return _all(db)
