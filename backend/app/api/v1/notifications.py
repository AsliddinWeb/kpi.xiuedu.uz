from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import CONFIG_ROLES, capabilities_of, get_current_user
from app.core.periods import current_academic_year
from app.db.session import get_db
from app.models.ariza import Ariza, ArizaStatus
from app.models.correction_act import CorrectionAct, CorrectionActStatus
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.models.kpi_template import KpiTemplate
from app.models.leader_recommendation import LeaderRecommendation
from app.models.notification import Notification
from app.models.user import User
from app.schemas.ariza import BadgesOut, MarkReadRequest, NotificationOut, NotificationPage
from app.services.arizalar import pending_act_ariza_ids
from app.services.governance import recommendation_window
from app.services.notifications import GROUP_OF, GROUPS
from app.services.scoring import closed_ariza_ids
from app.services.work_plan import waiting_count

router = APIRouter(prefix="/notifications", tags=["notifications"])


GroupName = Literal["documents", "scores", "plans", "acts", "system"]


@router.get("", response_model=NotificationPage)
def list_notifications(
    group: GroupName | None = None,
    unread: bool = False,
    before: int | None = Query(None, description="Shu raqamdan eskilari (sahifalash)"),
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NotificationPage:
    mine = select(Notification).where(Notification.user_id == current_user.id)
    query = mine
    if group:
        query = query.where(Notification.kind.in_(GROUPS[group]))
    if unread:
        query = query.where(Notification.read_at.is_(None))
    if before:
        query = query.where(Notification.id < before)
    rows = db.scalars(query.order_by(Notification.id.desc()).limit(limit + 1)).all()

    counts = dict.fromkeys(GROUPS, 0)
    for kind, n in db.execute(
        select(Notification.kind, func.count()).where(Notification.user_id == current_user.id, Notification.read_at.is_(None))
        .group_by(Notification.kind)
    ).all():
        counts[GROUP_OF.get(kind, "system")] += n
    return NotificationPage(
        items=[
            NotificationOut(
                id=n.id, kind=n.kind, group=GROUP_OF.get(n.kind, "system"), params=n.params, href=n.href,
                created_at=n.created_at, is_read=n.read_at is not None, needs_action=n.needs_action,
            ) for n in rows[:limit]
        ],
        has_more=len(rows) > limit, unread=counts,
    )


@router.post("/read", status_code=204)
def mark_read(
    payload: MarkReadRequest | None = None, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> None:
    """Bitta xabar, bitta bo'lim yoki hammasi. Faqat o'z xabarlariga ta'sir qiladi."""
    payload = payload or MarkReadRequest()
    query = update(Notification).where(Notification.user_id == current_user.id)
    if payload.ids is not None:
        query = query.where(Notification.id.in_(payload.ids))
    if payload.group:
        query = query.where(Notification.kind.in_(GROUPS[payload.group]))
    query = query.where(Notification.read_at.is_(None) if payload.read else Notification.read_at.is_not(None))
    db.execute(query.values(read_at=datetime.now(timezone.utc) if payload.read else None))
    db.commit()


@router.get("/badges", response_model=BadgesOut)
def badges(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> BadgesOut:
    """Menyudagi jonli sonlar: har bir bo'limda meni kutayotgan ishlar."""
    caps = capabilities_of(db, current_user)

    def count(query) -> int:
        return db.scalar(select(func.count()).select_from(query.subquery())) or 0

    def arizalar(status: ArizaStatus, *conditions):
        return (
            select(Ariza.id).join(KpiIndicator, KpiIndicator.id == Ariza.kpi_indicator_id)
            .join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
            .where(Ariza.status == status, Ariza.deleted_at.is_(None), Ariza.user_id != current_user.id,
                   Ariza.id.not_in(pending_act_ariza_ids()), *conditions)
        )

    recommend = 0
    if caps["recommend_slot"]:
        period = current_academic_year()
        start, end = recommendation_window(db, period)
        if start <= date.today() <= end:
            done = select(LeaderRecommendation.user_id).where(
                LeaderRecommendation.period == period, LeaderRecommendation.slot == caps["recommend_slot"]
            )
            recommend = count(
                select(User.id).join(KpiTemplate, KpiTemplate.id == User.kpi_template_id).where(
                    User.is_active.is_(True), User.id != current_user.id, KpiTemplate.academic_year == period, User.id.not_in(done),
                    User.id.not_in(select(KpiResult.user_id).where(
                        KpiResult.period == period, KpiResult.status == KpiResultStatus.approved
                    )),
                )
            )
    return BadgesOut(
        unread=count(select(Notification.id).where(Notification.user_id == current_user.id, Notification.read_at.is_(None))),
        review=count(arizalar(ArizaStatus.submitted, KpiCategory.code.in_(caps["review_categories"]))) if caps["review_categories"] else 0,
        score=count(arizalar(ArizaStatus.verified, KpiCategory.code.is_not(None), Ariza.id.not_in(closed_ariza_ids(db)))) if caps["can_score"] else 0,
        acts=count(select(CorrectionAct.id).where(CorrectionAct.status == CorrectionActStatus.pending)) if current_user.role in CONFIG_ROLES else 0,
        returned=count(select(Ariza.id).where(
            Ariza.user_id == current_user.id, Ariza.status == ArizaStatus.returned, Ariza.deleted_at.is_(None)
        )),
        recommend=recommend, plans=waiting_count(db, current_user),
    )
