from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import MONITOR_ROLES, can_manage_employee, get_current_user, require_role
from app.core.i18n import get_locale, t
from app.core.periods import current_academic_year
from app.db.session import get_db
from app.models.ariza import Ariza, ArizaStatus
from app.models.category_responsible import CategoryResponsible
from app.models.correction_act import CorrectionAct, CorrectionActStatus
from app.models.correction_plan import CorrectionPlan, CorrectionPlanStatus
from app.models.department import Department
from app.models.force_majeure import ForceMajeureDeclaration, ForceMajeureStatus
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.models.position import Position
from app.models.user import User, UserRole
from app.nizom.definition import REVIEWABLE_CATEGORY_CODES
from app.schemas.dashboard import (
    DepartmentComparisonRow,
    LeaderboardRow,
    MyKpiOut,
    OrganizationSummary,
    OverviewOut,
    PipelineRow,
    TeamMemberSummary,
)
from app.services.my_kpi import build_my_kpi
from app.services.scoring import performance_group

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _latest_result_by_user(results: list[KpiResult]) -> dict[int, KpiResult]:
    latest: dict[int, KpiResult] = {}
    for result in results:
        current = latest.get(result.user_id)
        if current is None or result.period > current.period:
            latest[result.user_id] = result
    return latest


@router.get("/team-summary", response_model=list[TeamMemberSummary])
def team_summary(
    period: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("manager", *MONITOR_ROLES)),
) -> list[TeamMemberSummary]:
    if current_user.role == UserRole.manager:
        team = db.scalars(select(User).where(User.manager_id == current_user.id)).all()
    else:
        team = db.scalars(select(User).where(User.kpi_template_id.is_not(None), User.is_active.is_(True))).all()

    user_ids = [u.id for u in team]
    query = select(KpiResult).where(KpiResult.user_id.in_(user_ids)) if user_ids else None
    if query is not None and period:
        query = query.where(KpiResult.period == period)
    results = db.scalars(query).all() if query is not None else []
    latest_by_user = _latest_result_by_user(results)

    return [
        TeamMemberSummary(
            user_id=u.id,
            full_name=u.full_name,
            email=u.email,
            role=u.role.value,
            latest_period=latest_by_user[u.id].period if u.id in latest_by_user else None,
            latest_status=latest_by_user[u.id].status.value if u.id in latest_by_user else None,
            latest_score=latest_by_user[u.id].total_score if u.id in latest_by_user else None,
        )
        for u in team
    ]


@router.get("/organization-summary", response_model=OrganizationSummary)
def organization_summary(
    period: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> OrganizationSummary:
    total_employees = db.scalar(select(func.count()).select_from(User)) or 0
    total_departments = db.scalar(select(func.count()).select_from(Department)) or 0
    total_positions = db.scalar(select(func.count()).select_from(Position)) or 0

    results_query = select(KpiResult)
    if period:
        results_query = results_query.where(KpiResult.period == period)
    results = db.scalars(results_query).all()
    computed = sum(1 for r in results if r.status == KpiResultStatus.computed)
    approved = sum(1 for r in results if r.status == KpiResultStatus.approved)

    scored = [r.total_score for r in results]
    average_score = round(sum(scored) / len(scored), 2) if scored else None

    return OrganizationSummary(
        total_employees=total_employees,
        total_departments=total_departments,
        total_positions=total_positions,
        results_computed=computed,
        results_approved=approved,
        average_score=average_score,
    )


@router.get("/department-comparison", response_model=list[DepartmentComparisonRow])
def department_comparison(
    period: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> list[DepartmentComparisonRow]:
    departments = db.scalars(select(Department)).all()
    users = db.scalars(select(User)).all()
    results_query = select(KpiResult)
    if period:
        results_query = results_query.where(KpiResult.period == period)
    results = db.scalars(results_query).all()
    latest_by_user = _latest_result_by_user(results)

    rows = []
    for dept in departments:
        dept_users = [u for u in users if u.department_id == dept.id]
        scores = [
            latest_by_user[u.id].total_score
            for u in dept_users
            if u.id in latest_by_user
        ]
        rows.append(
            DepartmentComparisonRow(
                department_id=dept.id,
                department_name=dept.name,
                employee_count=len(dept_users),
                average_score=round(sum(scores) / len(scores), 2) if scores else None,
            )
        )
    return rows


@router.get("/overview", response_model=OverviewOut)
def overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(*MONITOR_ROLES)),
) -> OverviewOut:
    """Rahbariyat, sifat bo'limi va administrator bosh sahifasi: jarayon qayerda turibdi."""
    period = current_academic_year()
    tracks = dict(db.execute(
        select(User.kpi_track, func.count()).where(User.is_active.is_(True), User.kpi_template_id.is_not(None)).group_by(User.kpi_track)
    ).all())
    pipeline: dict[str, dict[str, int]] = {code: {s.value: 0 for s in ArizaStatus} for code in REVIEWABLE_CATEGORY_CODES}
    for code, ariza_status, count in db.execute(
        select(KpiCategory.code, Ariza.status, func.count())
        .join(KpiIndicator, KpiIndicator.kpi_category_id == KpiCategory.id).join(Ariza, Ariza.kpi_indicator_id == KpiIndicator.id)
        .where(Ariza.period == period, Ariza.deleted_at.is_(None), KpiCategory.code.is_not(None))
        .group_by(KpiCategory.code, Ariza.status)
    ).all():
        if code in pipeline:
            pipeline[code][ariza_status.value] = count

    groups = {"high": 0, "medium": 0, "low": 0}
    scores = []
    for score, minimal in db.execute(
        select(KpiResult.total_score, Position.minimal_score).join(User, User.id == KpiResult.user_id)
        .join(Position, Position.id == User.position_id, isouter=True)
        .where(KpiResult.period == period, User.is_active.is_(True), User.kpi_template_id.is_not(None))
    ).all():
        scores.append(score)
        group = performance_group(score, minimal)
        if group:
            groups[group] += 1

    def count_of(model, *conditions) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0

    return OverviewOut(
        period=period, teachers_titled=tracks.get("titled", 0), teachers_untitled=tracks.get("untitled", 0),
        average_score=round(sum(scores) / len(scores), 2) if scores else None,
        pipeline=[PipelineRow(category_code=code, **counts) for code, counts in pipeline.items()],
        groups=groups,
        pending_acts=count_of(CorrectionAct, CorrectionAct.status == CorrectionActStatus.pending),
        active_correction_plans=count_of(CorrectionPlan, CorrectionPlan.status == CorrectionPlanStatus.active),
        active_force_majeure=count_of(ForceMajeureDeclaration, ForceMajeureDeclaration.status != ForceMajeureStatus.resolved),
        sync_errors=count_of(User, User.is_active.is_(True), User.hemis_sync_error.is_not(None)),
        unassigned_categories=[
            code for code in REVIEWABLE_CATEGORY_CODES
            if count_of(CategoryResponsible, CategoryResponsible.category_code == code) == 0
        ],
    )


@router.get("/leaderboard", response_model=list[LeaderboardRow])
def leaderboard(
    kpi_template_id: int,
    period: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LeaderboardRow]:
    template_users = db.scalars(
        select(User).where(User.kpi_template_id == kpi_template_id, User.is_active.is_(True))
    ).all()
    user_ids = [u.id for u in template_users]
    results = (
        db.scalars(
            select(KpiResult).where(
                KpiResult.kpi_template_id == kpi_template_id,
                KpiResult.period == period,
                KpiResult.user_id.in_(user_ids),
            )
        ).all()
        if user_ids
        else []
    )
    result_by_user = {r.user_id: r for r in results}

    categories = db.scalars(select(KpiCategory).where(KpiCategory.kpi_template_id == kpi_template_id)).all()
    template_max_score = sum(c.max_score for c in categories)

    departments = {d.id: d for d in db.scalars(select(Department)).all()}
    positions = {p.id: p for p in db.scalars(select(Position)).all()}

    rows = [
        LeaderboardRow(
            user_id=u.id,
            full_name=u.full_name,
            department_name=departments[u.department_id].name if u.department_id in departments else None,
            position_title=positions[u.position_id].title if u.position_id in positions else None,
            total_score=result_by_user[u.id].total_score if u.id in result_by_user else 0.0,
            template_max_score=template_max_score,
        )
        for u in template_users
    ]
    rows.sort(key=lambda r: r.total_score, reverse=True)
    return rows


@router.get("/my-kpi", response_model=MyKpiOut)
def my_kpi(
    request: Request,
    user_id: int | None = None,
    period: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MyKpiOut:
    """O'qituvchining to'liq KPI varag'i: HEMIS ma'lumotlari, fanlari va Nizom jadvali bo'yicha ballari."""
    locale = get_locale(request)
    target = current_user if user_id in (None, current_user.id) else db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("user_not_found", locale))
    if target.id != current_user.id and current_user.role not in MONITOR_ROLES and not can_manage_employee(current_user, target):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=t("not_enough_permissions", locale))
    return build_my_kpi(db, target, period or current_academic_year())
