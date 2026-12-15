from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.periods import current_academic_year
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.ariza import Ariza, ArizaStatus
from app.models.department import Department
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_result import KpiResult
from app.models.kpi_template import KpiTemplate
from app.models.user import User
from app.schemas.public import PublicLeaderboardRow, PublicStats

router = APIRouter(prefix="/public", tags=["public"])

TOP_N = 10


def _active_templates(db: Session) -> list[KpiTemplate]:
    """Joriy o'quv yilining ikkala jadvali (darajali va darajasiz)."""
    return list(db.scalars(
        select(KpiTemplate).where(
            KpiTemplate.is_active.is_(True), KpiTemplate.track.is_not(None), KpiTemplate.academic_year == current_academic_year()
        )
    ).all())


@router.get("/leaderboard", response_model=list[PublicLeaderboardRow])
@limiter.limit("120/minute")
def public_leaderboard(request: Request, db: Session = Depends(get_db)) -> list[PublicLeaderboardRow]:
    """Nizom 1.2: natijalar ochiq e'lon qilinadi. Har bir toifa ichida alohida TOP-10."""
    rows: list[PublicLeaderboardRow] = []
    departments = {d.id: d.name for d in db.scalars(select(Department)).all()}
    for template in _active_templates(db):
        max_score = db.scalar(select(func.sum(KpiCategory.max_score)).where(KpiCategory.kpi_template_id == template.id)) or 0
        for user, score in db.execute(
            select(User, KpiResult.total_score).join(KpiResult, KpiResult.user_id == User.id)
            .where(
                User.kpi_template_id == template.id, User.is_active.is_(True), KpiResult.period == template.academic_year,
                KpiResult.total_score > 0,
            ).order_by(KpiResult.total_score.desc(), User.full_name).limit(TOP_N)
        ).all():
            rows.append(PublicLeaderboardRow(
                full_name=user.full_name, department_name=departments.get(user.department_id), total_score=score,
                template_max_score=max_score, track=template.track,
            ))
    return rows


def _ariza_status_counts(db: Session, template_ids: list[int]) -> dict[str, int]:
    rows = db.execute(
        select(Ariza.status, func.count(Ariza.id))
        .join(KpiIndicator, KpiIndicator.id == Ariza.kpi_indicator_id)
        .join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .where(
            KpiCategory.kpi_template_id.in_(template_ids), Ariza.deleted_at.is_(None), Ariza.period == current_academic_year()
        ).group_by(Ariza.status)
    ).all()
    counts = {status: 0 for status in ArizaStatus}
    for status, count in rows:
        counts[status] = count
    return {
        "new": counts[ArizaStatus.submitted],
        "in_review": counts[ArizaStatus.verified],
        "approved": counts[ArizaStatus.scored],
        "rejected": counts[ArizaStatus.returned],
    }


@router.get("/stats", response_model=PublicStats)
@limiter.limit("120/minute")
def public_stats(request: Request, db: Session = Depends(get_db)) -> PublicStats:
    template_ids = [template.id for template in _active_templates(db)]
    counts = _ariza_status_counts(db, template_ids)
    period = current_academic_year()
    teachers = select(User.id).where(User.kpi_template_id.in_(template_ids), User.is_active.is_(True))
    scores = db.scalars(
        select(KpiResult.total_score).where(KpiResult.user_id.in_(teachers), KpiResult.period == period)
    ).all()
    return PublicStats(
        total_employees=db.scalar(select(func.count()).select_from(teachers.subquery())) or 0,
        total_departments=db.scalar(select(func.count(Department.id))) or 0,
        average_score=round(sum(scores) / len(scores), 1) if scores else None,
        top_score=max(scores, default=None), academic_year=period,
        arizalar_new=counts["new"], arizalar_in_review=counts["in_review"],
        arizalar_approved=counts["approved"], arizalar_rejected=counts["rejected"],
    )
