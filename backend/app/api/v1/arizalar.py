from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import (
    MONITOR_ROLES,
    QUALITY_ROLE,
    can_manage_employee,
    get_current_user,
    require_role,
    review_categories,
)
from app.core.i18n import get_locale, t
from app.core.rate_limit import limiter, user_or_ip
from app.db.session import get_db
from app.models.ariza import Ariza, ArizaStatus
from app.models.ariza_file import ArizaFile
from app.models.category_responsible import CategoryResponsible
from app.models.department import Department
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.kpi_template import KpiTemplate
from app.models.user import User, UserRole
from app.nizom.definition import REVIEWABLE_CATEGORY_CODES
from app.schemas.ariza import ArizaDetailOut, ArizaPage, ReviewRequest, ScoreRequest
from app.services.arizalar import (
    OPEN_STATUSES, add_event, can_view, category_code_of, has_pending_act, own_href, pending_act_ariza_ids, review_href, score_href,
    serialize, serialize_detail,
)
from app.services.audit import log_action
from app.services.files import MAX_FILES, file_response, store_upload
from app.services.governance import effective_ariza_deadline
from app.services.notifications import notify, settle, user_ids_with_roles
from app.services.scoring import closed_ariza_ids, is_result_approved, load_tree, load_usages, recompute_kpi_result, user_share

router = APIRouter(prefix="/arizalar", tags=["arizalar"])

FILES_DIR = Path("/data/ariza-files")
MAX_AUTHORS = 50
APOSTROPHES = "'`ʻʼ‘’"


def _fail(code: int, key: str, request: Request) -> HTTPException:
    return HTTPException(status_code=code, detail=t(key, get_locale(request)))


def _locked(db: Session, ariza_id: int, request: Request) -> Ariza:
    """Arizani qatorni qulflab o'qiydi: ikki kishi bir vaqtda bitta arizaga amal bajara olmaydi."""
    ariza = db.scalar(select(Ariza).where(Ariza.id == ariza_id, Ariza.deleted_at.is_(None)).with_for_update())
    if ariza is None:
        raise _fail(404, "ariza_not_found", request)
    return ariza


def _ensure_changeable(db: Session, ariza: Ariza, request: Request) -> None:
    if has_pending_act(db, ariza.id):
        raise _fail(409, "ariza_has_pending_act", request)
    if is_result_approved(db, ariza.user_id, ariza.period):
        raise _fail(409, "result_already_approved", request)


def _ensure_can_submit(db: Session, user: User, period: str, request: Request) -> None:
    if user.is_restricted:
        raise _fail(403, "user_restricted", request)
    if is_result_approved(db, user.id, period):
        raise _fail(409, "result_already_approved", request)
    _, _, deadline = effective_ariza_deadline(db, user.id, period)
    if deadline is not None and date.today() > deadline:
        raise _fail(400, "ariza_deadline_passed", request)


def _clean_fields(
    request: Request, indicator: KpiIndicator, title: str, employee_comment: str, link_url: str | None,
    authors_count: int, co_authors: str | None,
) -> dict:
    title, employee_comment = title.strip(), employee_comment.strip()
    if not 3 <= len(title) <= 500:
        raise _fail(400, "ariza_title_required", request)
    if not 3 <= len(employee_comment) <= 4000:
        raise _fail(400, "comment_required", request)
    link_url = (link_url or "").strip() or None
    if link_url is not None:
        parts = urlsplit(link_url)
        if parts.scheme not in ("http", "https") or not parts.netloc or len(link_url) > 1000:
            raise _fail(400, "link_invalid", request)
    if not 1 <= authors_count <= MAX_AUTHORS or (authors_count > 1 and not indicator.split_by_authors):
        raise _fail(400, "authors_count_invalid", request)
    return {
        "title": title, "employee_comment": employee_comment, "link_url": link_url, "authors_count": authors_count,
        "co_authors": (co_authors or "").strip()[:2000] or None if authors_count > 1 else None,
    }


async def _save_files(db: Session, ariza: Ariza, uploads: list[UploadFile], request: Request) -> None:
    for upload in uploads:
        stored = await store_upload(upload, FILES_DIR / str(ariza.id), request)
        db.add(ArizaFile(
            ariza_id=ariza.id, file_url=stored.path, original_filename=stored.original_filename,
            content_type=stored.content_type, size_bytes=stored.size_bytes, sha256=stored.sha256,
        ))


def _notify_responsibles(db: Session, ariza: Ariza, code: str, owner: User) -> None:
    ids = db.scalars(select(CategoryResponsible.user_id).where(CategoryResponsible.category_code == code)).all()
    notify(db, [i for i in ids if i != owner.id], "ariza_submitted", {"name": owner.full_name, "title": ariza.title}, review_href(ariza.id))


@router.post("", response_model=ArizaDetailOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("60/minute", key_func=user_or_ip)
async def submit_ariza(
    request: Request,
    indicator_id: int = Form(...),
    sub_item_id: int | None = Form(None),
    title: str = Form(...),
    employee_comment: str = Form(...),
    link_url: str | None = Form(None),
    authors_count: int = Form(1),
    co_authors: str | None = Form(None),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ArizaDetailOut:
    if not current_user.is_teacher or current_user.kpi_template_id is None:
        raise _fail(403, "no_kpi_template", request)
    template = db.get(KpiTemplate, current_user.kpi_template_id)
    indicator = db.get(KpiIndicator, indicator_id)
    category = db.get(KpiCategory, indicator.kpi_category_id) if indicator else None
    if category is None or category.kpi_template_id != template.id or category.code not in REVIEWABLE_CATEGORY_CODES:
        raise _fail(404, "indicator_not_found", request)
    sub_ids = set(db.scalars(select(KpiIndicatorSubItem.id).where(KpiIndicatorSubItem.kpi_indicator_id == indicator.id)).all())
    if (sub_ids and sub_item_id not in sub_ids) or (not sub_ids and sub_item_id is not None):
        raise _fail(400, "sub_item_required", request)
    _ensure_can_submit(db, current_user, template.academic_year, request)

    fields = _clean_fields(request, indicator, title, employee_comment, link_url, authors_count, co_authors)
    uploads = [f for f in files if f.filename]
    if indicator.requires_file and not uploads:
        raise _fail(400, "ariza_file_required", request)
    if len(uploads) > MAX_FILES:
        raise _fail(400, "too_many_files", request)

    ariza = Ariza(
        user_id=current_user.id, kpi_indicator_id=indicator.id, sub_item_id=sub_item_id,
        period=template.academic_year, status=ArizaStatus.submitted, **fields,
    )
    db.add(ariza)
    db.flush()
    await _save_files(db, ariza, uploads, request)
    add_event(db, ariza, current_user, "submitted", ariza.employee_comment)
    _notify_responsibles(db, ariza, category.code, current_user)
    log_action(db, current_user.id, "submit", "ariza", ariza.id)
    db.commit()
    return serialize_detail(db, ariza, current_user)


@router.post("/{ariza_id}/resubmit", response_model=ArizaDetailOut)
@limiter.limit("60/minute", key_func=user_or_ip)
async def resubmit_ariza(
    ariza_id: int,
    request: Request,
    title: str = Form(...),
    employee_comment: str = Form(...),
    link_url: str | None = Form(None),
    authors_count: int = Form(1),
    co_authors: str | None = Form(None),
    remove_file_ids: list[int] = Form(default=[]),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ArizaDetailOut:
    """Mas'ul qaytargan arizani tuzatib qayta topshirish."""
    ariza = _locked(db, ariza_id, request)
    if ariza.user_id != current_user.id:
        raise _fail(404, "ariza_not_found", request)
    if ariza.status != ArizaStatus.returned:
        raise _fail(409, "ariza_not_returned", request)
    _ensure_changeable(db, ariza, request)
    _ensure_can_submit(db, current_user, ariza.period, request)
    indicator = db.get(KpiIndicator, ariza.kpi_indicator_id)
    fields = _clean_fields(request, indicator, title, employee_comment, link_url, authors_count, co_authors)

    kept = []
    for f in db.scalars(select(ArizaFile).where(ArizaFile.ariza_id == ariza.id, ArizaFile.removed_at.is_(None))).all():
        if f.id in remove_file_ids:
            f.removed_at = datetime.now(timezone.utc)
        else:
            kept.append(f)
    uploads = [f for f in files if f.filename]
    if indicator.requires_file and not uploads and not kept:
        raise _fail(400, "ariza_file_required", request)
    if len(uploads) + len(kept) > MAX_FILES:
        raise _fail(400, "too_many_files", request)

    for name, value in fields.items():
        setattr(ariza, name, value)
    await _save_files(db, ariza, uploads, request)
    ariza.status = ArizaStatus.submitted
    ariza.submitted_at = datetime.now(timezone.utc)
    ariza.reviewer_id = ariza.reviewer_comment = ariza.reviewed_at = None
    add_event(db, ariza, current_user, "resubmitted", ariza.employee_comment)
    settle(db, ["ariza_returned"], own_href(ariza.id))
    _notify_responsibles(db, ariza, category_code_of(db, ariza), current_user)
    log_action(db, current_user.id, "resubmit", "ariza", ariza.id)
    db.commit()
    return serialize_detail(db, ariza, current_user)


@router.get("", response_model=ArizaPage)
def list_arizalar(
    request: Request,
    scope: Literal["mine", "review", "score", "user"] = "mine",
    user_id: int | None = None,
    status_filter: ArizaStatus | None = Query(None, alias="status"),
    category: str | None = None,
    period: str | None = None,
    closed: bool = False,
    q: str | None = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ArizaPage:
    """scope: mine - o'zimniki; review - mas'ul navbati; score - ball qo'yish navbati; user - bitta o'qituvchi."""
    query = (
        select(Ariza).join(KpiIndicator, KpiIndicator.id == Ariza.kpi_indicator_id)
        .join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .join(User, User.id == Ariza.user_id).where(Ariza.deleted_at.is_(None))
    )
    if scope == "mine":
        query = query.where(Ariza.user_id == current_user.id)
    elif scope == "review":
        codes = review_categories(db, current_user)
        if not codes:
            raise _fail(403, "not_enough_permissions", request)
        query = query.where(KpiCategory.code.in_(codes), Ariza.user_id != current_user.id)
    elif scope == "score":
        if current_user.role != UserRole.quality_control:
            raise _fail(403, "not_enough_permissions", request)
        query = query.where(
            Ariza.status.in_([ArizaStatus.verified, ArizaStatus.scored]), KpiCategory.code.is_not(None),
            Ariza.user_id != current_user.id,
        )
        # Maksimal ballga yetgan band hujjatlari navbatni to'ldirmaydi, alohida ro'yxatda turadi.
        full = closed_ariza_ids(db)
        query = query.where(Ariza.id.in_(full) if closed else Ariza.id.not_in(full))
    else:
        target = db.get(User, user_id) if user_id else None
        if target is None:
            raise _fail(404, "user_not_found", request)
        if not (target.id == current_user.id or current_user.role in MONITOR_ROLES or can_manage_employee(current_user, target)):
            raise _fail(403, "not_enough_permissions", request)
        query = query.where(Ariza.user_id == target.id)

    if status_filter:
        query = query.where(Ariza.status == status_filter)
        if (scope, status_filter) in (("review", ArizaStatus.submitted), ("score", ArizaStatus.verified)):
            query = query.where(Ariza.id.not_in(pending_act_ariza_ids()))
    if category:
        query = query.where(KpiCategory.code == category)
    if period:
        query = query.where(Ariza.period == period)
    if q and q.strip():
        # Har bir so'z alohida qidiriladi: "Zilola Ergasheva", "ergasheva ielts", "№64", kafedra nomi.
        def plain(column):
            return func.translate(func.coalesce(column, ""), APOSTROPHES, "")

        text = func.concat_ws(
            " ", plain(User.full_name), plain(Ariza.title), plain(Ariza.co_authors), plain(Department.name),
            func.concat("№", Ariza.id),
        )
        query = query.outerjoin(Department, Department.id == User.department_id)
        for word in q.translate(str.maketrans("#", "№", APOSTROPHES)).split():
            query = query.where(text.icontains(word, autoescape=True))

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    # Navbatda birinchi kelgan birinchi ko'riladi; bajarilganlari esa eng yangisi tepada.
    pending = {"review": ArizaStatus.submitted, "score": ArizaStatus.verified}.get(scope)
    oldest_first = pending is not None and status_filter == pending
    order = (Ariza.submitted_at.asc(), Ariza.id.asc()) if oldest_first else (Ariza.submitted_at.desc(), Ariza.id.desc())
    rows = db.scalars(query.order_by(*order).limit(limit).offset(offset)).all()
    return ArizaPage(total=total, items=serialize(db, list(rows)))


@router.get("/{ariza_id}", response_model=ArizaDetailOut)
def get_ariza(
    ariza_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> ArizaDetailOut:
    ariza = db.get(Ariza, ariza_id)
    if ariza is None or ariza.deleted_at is not None or not can_view(db, current_user, ariza):
        raise _fail(404, "ariza_not_found", request)
    return serialize_detail(db, ariza, current_user)


@router.post("/{ariza_id}/review", response_model=ArizaDetailOut)
def review_ariza(
    ariza_id: int,
    payload: ReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ArizaDetailOut:
    """Yo'nalish mas'ulining xulosasi: ball qo'yishga o'tkazadi yoki qaytaradi. Ball qo'ymaydi."""
    ariza = _locked(db, ariza_id, request)
    if category_code_of(db, ariza) not in review_categories(db, current_user):
        raise _fail(403, "not_enough_permissions", request)
    if ariza.user_id == current_user.id:
        raise _fail(403, "own_ariza_forbidden", request)
    if ariza.status != ArizaStatus.submitted:
        raise _fail(409, "ariza_not_submitted", request)
    _ensure_changeable(db, ariza, request)

    passed = payload.decision == "pass"
    ariza.status = ArizaStatus.verified if passed else ArizaStatus.returned
    ariza.reviewer_id = current_user.id
    ariza.reviewer_comment = payload.comment
    ariza.reviewed_at = datetime.now(timezone.utc)
    add_event(db, ariza, current_user, "verified" if passed else "returned", payload.comment)
    settle(db, ["ariza_submitted", "ariza_rereview"], review_href(ariza.id))
    db.flush()
    full = passed and ariza.id in closed_ariza_ids(db)
    notify(
        db, [ariza.user_id], "ariza_returned" if not passed else "ariza_verified_closed" if full else "ariza_verified",
        {"title": ariza.title, "comment": payload.comment}, own_href(ariza.id),
    )
    if passed and not full:  # band to'lgan bo'lsa baholanmaydi, sifat bo'limini bezovta qilmaymiz
        owner = db.get(User, ariza.user_id)
        ids = user_ids_with_roles(db, UserRole.quality_control)
        notify(db, ids, "ariza_ready_to_score", {"name": owner.full_name, "title": ariza.title}, score_href(ariza.id))
    log_action(db, current_user.id, "verify" if passed else "return", "ariza", ariza.id)
    db.commit()
    return serialize_detail(db, ariza, current_user)


@router.post("/{ariza_id}/score", response_model=ArizaDetailOut)
def score_ariza(
    ariza_id: int,
    payload: ScoreRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(QUALITY_ROLE)),
) -> ArizaDetailOut:
    """Ta'lim sifatini nazorat qilish bo'limi bahosi. Faqat xulosa berilgan arizaga, Nizom chegaralarida."""
    ariza = _locked(db, ariza_id, request)
    if ariza.user_id == current_user.id:
        raise _fail(403, "own_ariza_forbidden", request)
    if ariza.status != ArizaStatus.verified:
        raise _fail(409, "ariza_not_verified", request)
    _ensure_changeable(db, ariza, request)
    # O'qituvchi qatorini qulflash: parallel baholash umumiy chegaradan oshirib yubormasligi uchun.
    db.scalar(select(User.id).where(User.id == ariza.user_id).with_for_update())

    indicator = db.get(KpiIndicator, ariza.kpi_indicator_id)
    sub = db.get(KpiIndicatorSubItem, ariza.sub_item_id) if ariza.sub_item_id else None
    if payload.raw_score > (sub.max_score if sub else indicator.max_score):
        raise _fail(400, "score_exceeds_max", request)
    template_id = db.scalar(select(KpiCategory.kpi_template_id).where(KpiCategory.id == indicator.kpi_category_id))
    tree = load_tree(db, template_id)
    room = load_usages(db, tree, [ariza.user_id], ariza.period)[ariza.user_id].room(tree, indicator.id, ariza.sub_item_id)
    if room <= 0:
        raise _fail(409, "scoring_closed", request)

    ariza.raw_score = payload.raw_score
    ariza.awarded_score = round(min(user_share(payload.raw_score, ariza.authors_count, indicator, sub), room), 2)
    ariza.scored_by_id = current_user.id
    ariza.scorer_comment = payload.comment
    ariza.scored_at = datetime.now(timezone.utc)
    ariza.status = ArizaStatus.scored
    add_event(db, ariza, current_user, "scored", payload.comment, ariza.awarded_score)
    recompute_kpi_result(db, ariza.user_id, ariza.period)
    notify(
        db, [ariza.user_id], "ariza_scored", {"title": ariza.title, "score": ariza.awarded_score},
        own_href(ariza.id),
    )
    waiting = db.scalars(select(Ariza.id).where(Ariza.user_id == ariza.user_id, Ariza.id.in_(closed_ariza_ids(db)))).all()
    for done_id in (ariza.id, *waiting):  # shu ball bilan bandi to'lgan qolgan hujjatlar ham endi ball kutmaydi
        settle(db, ["ariza_ready_to_score", "ariza_rescore"], score_href(done_id))
    log_action(
        db, current_user.id, "score", "ariza", ariza.id,
        details={"raw": ariza.raw_score, "awarded": ariza.awarded_score, "room": room},
    )
    db.commit()
    return serialize_detail(db, ariza, current_user)


@router.delete("/{ariza_id}", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_ariza(
    ariza_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> None:
    """O'qituvchi o'z arizasini xulosa berilgunga qadar qaytarib oladi. Keyin - faqat akt orqali."""
    ariza = _locked(db, ariza_id, request)
    if ariza.user_id != current_user.id:
        raise _fail(404, "ariza_not_found", request)
    if ariza.status not in OPEN_STATUSES:
        raise _fail(409, "ariza_already_reviewed", request)
    _ensure_changeable(db, ariza, request)
    ariza.deleted_at = datetime.now(timezone.utc)
    add_event(db, ariza, current_user, "withdrawn")
    settle(db, ["ariza_submitted", "ariza_rereview"], review_href(ariza.id))
    settle(db, ["ariza_returned"], own_href(ariza.id))
    log_action(db, current_user.id, "withdraw", "ariza", ariza.id)
    db.commit()


@router.get("/{ariza_id}/files/{file_id}")
def download_ariza_file(
    ariza_id: int,
    file_id: int,
    request: Request,
    inline: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    ariza = db.get(Ariza, ariza_id)
    if ariza is None or ariza.deleted_at is not None or not can_view(db, current_user, ariza):
        raise _fail(404, "ariza_not_found", request)
    stored = db.get(ArizaFile, file_id)
    if stored is None or stored.ariza_id != ariza_id or stored.removed_at is not None:
        raise _fail(404, "file_not_found", request)
    if current_user.id != ariza.user_id:
        log_action(db, current_user.id, "view_file", "ariza", ariza.id, details={"file_id": stored.id})
        db.commit()
    return file_response(stored.file_url, stored.original_filename, request, inline=inline)
