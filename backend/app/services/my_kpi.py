from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ariza import Ariza
from app.models.department import Department
from app.models.kpi_template import KpiTemplate
from app.models.leader_recommendation import LeaderRecommendation
from app.models.position import Position
from app.models.teaching_subject import TeachingSubject
from app.models.user import User
from app.nizom.definition import LEADER_SLOTS, LEADERSHIP
from app.schemas.dashboard import MyKpiCategory, MyKpiIndicator, MyKpiOut, MyKpiSubItem, SubjectOut, TeacherProfileOut
from app.services.arizalar import serialize
from app.services.governance import effective_ariza_deadline
from app.services.scoring import is_result_approved, load_tree, load_usages, performance_group, template_id_for
from app.services.teacher import has_degree_conflict


def _profile(db: Session, user: User, position: Position | None, period: str) -> TeacherProfileOut:
    department = db.get(Department, user.department_id) if user.department_id else None
    subjects = db.scalars(
        select(TeachingSubject).where(TeachingSubject.user_id == user.id, TeachingSubject.education_year == period)
        .order_by(TeachingSubject.semester, TeachingSubject.name)
    ).all()
    return TeacherProfileOut(
        user_id=user.id, full_name=user.full_name, image_url=user.hemis_image_url or user.hemis_picture_url,
        department_name=department.name if department else user.hemis_department_name,
        position_title=user.hemis_staff_position_name or (position.title if position else None),
        academic_degree_name=user.hemis_academic_degree_name, academic_rank_name=user.hemis_academic_rank_name,
        employee_number=user.hemis_employee_id_number, track=user.kpi_track, track_locked=user.track_locked,
        degree_conflict=has_degree_conflict(user), positions=user.hemis_positions or [],
        subjects=[SubjectOut.model_validate(s) for s in subjects], hemis_linked=bool(user.hemis_employee_id_number),
        synced_at=user.hemis_rest_synced_at, sync_error=user.hemis_sync_error,
    )


def build_my_kpi(db: Session, user: User, period: str) -> MyKpiOut:
    position = db.get(Position, user.position_id) if user.position_id else None
    minimal = position.minimal_score if position else None
    approved = is_result_approved(db, user.id, period)
    _, _, deadline = effective_ariza_deadline(db, user.id, period)
    arizalar = serialize(db, list(db.scalars(
        select(Ariza).where(Ariza.user_id == user.id, Ariza.period == period, Ariza.deleted_at.is_(None))
        .order_by(Ariza.submitted_at.desc(), Ariza.id.desc())
    ).all()))

    template_id = template_id_for(db, user, period)
    template = db.get(KpiTemplate, template_id) if template_id else None
    categories: list[MyKpiCategory] = []
    if template is not None:
        tree = load_tree(db, template.id)
        usage = load_usages(db, tree, [user.id], period)[user.id]
        given = {
            LEADER_SLOTS[r.slot]: r for r in db.scalars(
                select(LeaderRecommendation).where(LeaderRecommendation.user_id == user.id, LeaderRecommendation.period == period)
            ).all() if r.slot in LEADER_SLOTS
        }
        slot_by_key = {key: slot for slot, key in LEADER_SLOTS.items()}
        for category in tree.categories:
            indicators = []
            for indicator in (i for i in tree.indicators.values() if i.kpi_category_id == category.id):
                subs = [s for s in tree.sub_items.values() if s.kpi_indicator_id == indicator.id]
                recs = {s.id: given[s.key] for s in subs if s.key in given}
                leader_score = sum(r.score for r in recs.values())
                indicators.append(MyKpiIndicator(
                    id=indicator.id, number=indicator.number, name=indicator.name, max_score=indicator.max_score,
                    awarded=round(min(leader_score, indicator.max_score) if recs else usage.by_indicator[indicator.id], 2),
                    room=usage.room(tree, indicator.id, None), split_by_authors=indicator.split_by_authors,
                    requires_file=indicator.requires_file,
                    sub_items=[
                        MyKpiSubItem(
                            id=s.id, letter=s.letter, label=s.label, max_score=s.max_score, per_author_cap=s.per_author_cap,
                            awarded=recs[s.id].score if s.id in recs else round(usage.by_sub[s.id], 2),
                            room=usage.room(tree, indicator.id, s.id), leader_slot=slot_by_key.get(s.key),
                            leader_comment=recs[s.id].comment if s.id in recs else None,
                        ) for s in subs
                    ],
                    arizalar=[a for a in arizalar if a.indicator_id == indicator.id],
                ))
            awarded = (
                min(sum(i.awarded for i in indicators), category.max_score) if category.code == LEADERSHIP
                else usage.by_category[category.id]
            )
            categories.append(MyKpiCategory(
                id=category.id, code=category.code, name=category.name, max_score=category.max_score,
                awarded=round(awarded, 2), is_bonus=category.is_bonus_category, indicators=indicators,
            ))
        shown = set(tree.indicators)
    else:
        shown = set()

    total = round(sum(c.awarded for c in categories), 2)
    return MyKpiOut(
        period=period, profile=_profile(db, user, position, period), template_name=template.name if template else None,
        total_score=total, total_max=sum(c.max_score for c in categories), minimal_score=minimal,
        performance_group=performance_group(total, minimal) if template else None, result_approved=approved, deadline=deadline,
        is_restricted=user.is_restricted,
        can_submit=bool(
            template and template.id == user.kpi_template_id and user.is_teacher and not user.is_restricted and not approved
            and (deadline is None or date.today() <= deadline)
        ),
        categories=categories, other_arizalar=[a for a in arizalar if a.indicator_id not in shown],
    )
