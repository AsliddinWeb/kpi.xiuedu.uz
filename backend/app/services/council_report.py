"""Universitet kengashi uchun hisobot: ma'lumot yig'ish (kafedra, fakultet, xodim kesimida) va PDF yasash.

Raqamlar "Yakuniy natijalar" sahifasi bilan bir xil manbadan: o'qituvchining davr natijasi (`KpiResult`)
va yuklagan hujjatlari (`Ariza`). HTML shablon `app/reports/templates`, PDF - WeasyPrint.
"""

from __future__ import annotations

import base64
import mimetypes
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.periods import academic_year_start, current_academic_year
from app.models.ariza import Ariza, ArizaStatus
from app.models.ariza_file import ArizaFile
from app.models.company_settings import CompanySettings
from app.models.department import Department, DepartmentType
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.models.kpi_template import KpiTemplate
from app.models.position import Position
from app.models.user import User
from app.nizom.definition import CATEGORY_CODES, TABLES
from app.services.scoring import performance_group

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
LOGO_DIR = Path("/data/company-logo")
TZ = ZoneInfo("Asia/Tashkent")

CATEGORY_LABELS = {c.code: c.name for c in TABLES["titled"].categories}
CATEGORY_SHORT = {
    "methodical": "O'quv-uslubiy", "international": "Xalqaro", "science": "Ilmiy",
    "social": "Ma'naviy-ma'rifiy", "leadership": "Rahbariyat bahosi",
}
CATEGORY_ABBR = {"methodical": "O'q.-usl.", "international": "Xalq.", "science": "Ilmiy", "social": "Ma'n.", "leadership": "Rahb."}
CATEGORY_COLORS = {
    "methodical": "#5b6cf0", "international": "#1aa3a3", "science": "#8d6fe0", "social": "#dc3f8d", "leadership": "#f0a830",
}
TRACK_LABELS = {"titled": "Ilmiy darajali va unvonli", "untitled": "Darajasiz (assistent, stajyor)"}
GROUP_LABELS = {"high": "Yuqori samaradorlik", "medium": "O'rtacha samaradorlik", "low": "Past samaradorlik", "none": "Me'yor belgilanmagan"}
GROUP_COLORS = {"high": "#1f9d6b", "medium": "#f0a830", "low": "#d63b34", "none": "#a3a0b8"}
STATUS_LABELS = {"submitted": "Ko'rib chiqilmoqda", "verified": "Xulosa berilgan", "returned": "Qaytarilgan", "scored": "Baholangan"}
SECTION_LABELS = {
    "summary": "Umumiy ko'rsatkichlar", "faculties": "Fakultetlar kesimida", "departments": "Kafedralar kesimida",
    "categories": "Yo'nalishlar bo'yicha", "documents": "Hujjatlar faolligi", "top": "Eng yuqori va eng past natijalar",
    "employees": "Xodimlar kesimida",
}
MONTHS = ["Sen", "Okt", "Noy", "Dek", "Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg"]
NO_FACULTY = "Fakultetga biriktirilmagan"
NO_DEPARTMENT = "Bo'limi ko'rsatilmagan"


@dataclass
class Person:
    id: int
    name: str
    position: str
    department: str
    faculty: str
    track: str | None
    score: float
    max_score: float
    approved: bool
    has_result: bool
    group: str
    categories: dict[str, float]
    docs: Counter = field(default_factory=Counter)
    files: int = 0

    @property
    def pct(self) -> float:
        return round(self.score / self.max_score * 100, 1) if self.max_score else 0.0

    @property
    def docs_total(self) -> int:
        return sum(self.docs.values())


def _fmt(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    text = f"{value:,.{digits}f}".replace(",", " ")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _descendants(departments: dict[int, Department], root: int) -> set[int]:
    ids = {root}
    grew = True
    while grew:
        grew = False
        for d in departments.values():
            if d.parent_department_id in ids and d.id not in ids:
                ids.add(d.id)
                grew = True
    return ids


def _faculty_of(departments: dict[int, Department], department_id: int | None) -> Department | None:
    seen = set()
    current = departments.get(department_id) if department_id else None
    while current is not None and current.id not in seen:
        if current.department_type == DepartmentType.faculty:
            return current
        seen.add(current.id)
        current = departments.get(current.parent_department_id) if current.parent_department_id else None
    return None


def aggregate(people: list[Person]) -> dict:
    scores = [p.score for p in people]
    with_docs = [p for p in people if p.docs_total]
    docs = Counter()
    for p in people:
        docs.update(p.docs)
    groups = Counter(p.group for p in people)
    categories = {}
    for code in CATEGORY_CODES:
        values = [p.categories.get(code, 0.0) for p in people]
        categories[code] = round(sum(values) / len(values), 2) if values else 0.0
    return {
        "count": len(people),
        "with_results": sum(1 for p in people if p.has_result),
        "approved": sum(1 for p in people if p.approved),
        "avg": round(sum(scores) / len(scores), 2) if scores else 0.0,
        "avg_pct": round(sum(p.pct for p in people) / len(people), 1) if people else 0.0,
        "median": round(statistics.median(scores), 2) if scores else 0.0,
        "max": round(max(scores), 2) if scores else 0.0,
        "min": round(min(scores), 2) if scores else 0.0,
        "docs": sum(docs.values()),
        "docs_by_status": {s.value: docs.get(s.value, 0) for s in ArizaStatus},
        "files": sum(p.files for p in people),
        "participation": round(len(with_docs) / len(people) * 100, 1) if people else 0.0,
        "active_people": len(with_docs),
        "groups": {key: groups.get(key, 0) for key in GROUP_LABELS},
        "categories": categories,
    }


def _scope_lines(db: Session, filters: dict) -> list[str]:
    lines = [f"O'quv yili: {filters['period']}"]
    for key, label in (("faculty_id", "Fakultet"), ("department_id", "Kafedra / bo'lim")):
        if filters.get(key):
            department = db.get(Department, filters[key])
            lines.append(f"{label}: {department.name if department else '#' + str(filters[key])}")
    if filters.get("track", "all") != "all":
        lines.append(f"Toifa: {TRACK_LABELS[filters['track']]}")
    if filters.get("approved_only"):
        lines.append("Faqat natijasi tasdiqlanganlar")
    if filters.get("date_from") or filters.get("date_to"):
        start, end = filters.get("date_from") or "…", filters.get("date_to") or "…"
        lines.append(f"Hujjatlar sanasi: {start} — {end}")
    return lines


def collect(db: Session, filters: dict) -> dict:
    """Hisobot uchun barcha raqamlar. `filters` - CouncilReportCreate.model_dump(mode="json")."""
    period = filters["period"]
    departments = {d.id: d for d in db.scalars(select(Department)).all()}
    positions = {p.id: p for p in db.scalars(select(Position)).all()}
    templates = {t.id: t for t in db.scalars(select(KpiTemplate)).all()}
    categories = db.scalars(select(KpiCategory)).all()
    category_code = {c.id: c.code for c in categories}
    template_max = defaultdict(float)
    for c in categories:
        if not c.is_bonus_category:
            template_max[c.kpi_template_id] += c.max_score

    results = {r.user_id: r for r in db.scalars(select(KpiResult).where(KpiResult.period == period)).all()}
    candidates: dict[int, User] = {}
    if period == current_academic_year():
        for u in db.scalars(select(User).where(User.is_active.is_(True), User.is_teacher.is_(True), User.kpi_template_id.is_not(None))):
            candidates[u.id] = u
    if results:
        for u in db.scalars(select(User).where(User.id.in_(results))):
            r = results[u.id]
            # Ishdan ketgan xodim faqat natijasi tasdiqlangan bo'lsa qoladi ("Yakuniy natijalar" bilan bir xil).
            if (u.is_active or r.status == KpiResultStatus.approved) and (u.is_teacher or r.total_score > 0):
                candidates[u.id] = u

    scope = None
    if filters.get("faculty_id"):
        scope = _descendants(departments, filters["faculty_id"])
    if filters.get("department_id"):
        inner = _descendants(departments, filters["department_id"])
        scope = inner if scope is None else scope & inner

    people: list[Person] = []
    for u in candidates.values():
        if scope is not None and u.department_id not in scope:
            continue
        r = results.get(u.id)
        template = templates.get(r.kpi_template_id if r else u.kpi_template_id)
        track = (template.track if template else None) or u.kpi_track
        if filters.get("track", "all") != "all" and track != filters["track"]:
            continue
        approved = bool(r and r.status == KpiResultStatus.approved)
        if filters.get("approved_only") and not approved:
            continue
        score = round(r.total_score, 2) if r else 0.0
        position = positions.get(u.position_id)
        department = departments.get(u.department_id) if u.department_id else None
        faculty = _faculty_of(departments, u.department_id)
        breakdown = defaultdict(float)
        for key, value in ((r.category_breakdown or {}) if r else {}).items():
            code = category_code.get(int(key))
            if code:
                breakdown[code] += value or 0.0
        people.append(Person(
            id=u.id, name=u.full_name, position=u.hemis_staff_position_name or (position.title if position else ""),
            department=department.name if department else (u.hemis_department_name or NO_DEPARTMENT),
            faculty=faculty.name if faculty else NO_FACULTY, track=track, score=score,
            max_score=template_max.get(template.id, 0.0) if template else 0.0, approved=approved, has_result=r is not None,
            group=performance_group(score, position.minimal_score if position else None) or "none",
            categories=dict(breakdown),
        ))

    by_id = {p.id: p for p in people}
    months = [0] * 12
    pipeline = {code: Counter() for code in CATEGORY_CODES}
    if by_id:
        query = (
            select(Ariza.id, Ariza.user_id, Ariza.status, Ariza.submitted_at, KpiCategory.code)
            .join(KpiIndicator, KpiIndicator.id == Ariza.kpi_indicator_id)
            .join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
            .where(Ariza.period == period, Ariza.deleted_at.is_(None), Ariza.user_id.in_(by_id))
        )
        if filters.get("date_from"):
            query = query.where(Ariza.submitted_at >= datetime.combine(date.fromisoformat(filters["date_from"]), time.min, TZ))
        if filters.get("date_to"):
            end = date.fromisoformat(filters["date_to"]) + timedelta(days=1)
            query = query.where(Ariza.submitted_at < datetime.combine(end, time.min, TZ))
        rows = db.execute(query).all()
        files = dict(db.execute(
            select(ArizaFile.ariza_id, func.count()).where(ArizaFile.ariza_id.in_([r.id for r in rows]), ArizaFile.removed_at.is_(None))
            .group_by(ArizaFile.ariza_id)
        ).all()) if rows else {}
        start_year = academic_year_start(period)
        for row in rows:
            person = by_id[row.user_id]
            person.docs[row.status.value] += 1
            person.files += files.get(row.id, 0)
            if row.code in pipeline:
                pipeline[row.code][row.status.value] += 1
            if row.submitted_at:
                local = row.submitted_at.astimezone(TZ) if row.submitted_at.tzinfo else row.submitted_at
                index = (local.year - start_year) * 12 + local.month - 9
                if 0 <= index < 12:
                    months[index] += 1

    def grouped(key) -> list[dict]:
        buckets: dict[str, list[Person]] = defaultdict(list)
        for p in people:
            buckets[key(p)].append(p)
        rows = [{"name": name, "faculty": members[0].faculty, **aggregate(members)} for name, members in buckets.items()]
        rows.sort(key=lambda r: (-r["avg"], r["name"]))
        for index, row in enumerate(rows, 1):
            row["rank"] = index
        return rows

    order = {
        "score": lambda p: (-p.score, p.name),
        "name": lambda p: p.name,
        "department": lambda p: (p.faculty, p.department, -p.score, p.name),
    }[filters.get("employee_sort", "score")]
    ranked = sorted(people, key=lambda p: (-p.score, p.name))
    top_n = filters.get("top_n", 10)
    max_month = max(months) or 1
    return {
        "people": sorted(people, key=order),
        "ranked": ranked,
        "top": ranked[:top_n],
        "bottom": list(reversed(ranked[-top_n:])) if len(ranked) > top_n else [],
        "total": aggregate(people),
        "faculties": grouped(lambda p: p.faculty),
        "departments": grouped(lambda p: p.department),
        "tracks": {track: aggregate([p for p in people if p.track == track]) for track in TRACK_LABELS},
        "months": [{"label": MONTHS[i], "count": months[i], "pct": round(months[i] / max_month * 100, 1)} for i in range(12)],
        "pipeline": {code: {s.value: pipeline[code].get(s.value, 0) for s in ArizaStatus} for code in CATEGORY_CODES},
        "category_max": {
            code: max((c.max_score for c in categories if c.code == code and templates.get(c.kpi_template_id)
                       and templates[c.kpi_template_id].academic_year == period), default=0.0)
            for code in CATEGORY_CODES
        },
    }


def public_summary(data: dict) -> dict:
    """Tekshirish sahifasidagi raqamlar: hujjat qog'ozdagisi bilan solishtirish uchun."""
    total = data["total"]
    return {
        "teachers": total["count"], "average_score": total["avg"], "documents": total["docs"],
        "faculties": len(data["faculties"]), "departments": len(data["departments"]),
    }


def _data_uri(path: Path) -> str | None:
    if not path.is_file():
        return None
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def _logo() -> str | None:
    for path in sorted(LOGO_DIR.glob("logo.*")):
        uri = _data_uri(path)
        if uri:
            return uri
    return None


def qr_data_uri(url: str) -> str:
    import segno

    return segno.make(url, error="m").svg_data_uri(scale=6, border=0, dark="#1a1338")


def render_html(db: Session, report, data: dict, verify_url: str) -> str:
    from jinja2 import Environment, FileSystemLoader, select_autoescape

    env = Environment(loader=FileSystemLoader(REPORTS_DIR / "templates"), autoescape=select_autoescape(["html"]))
    env.filters["n"] = _fmt
    company = db.scalar(select(CompanySettings))
    author = db.get(User, report.created_by_id)
    created = (report.created_at or datetime.now(timezone.utc)).astimezone(TZ)
    filters = report.filters
    return env.get_template("council.html").render(
        report=report, filters=filters, data=data, sections=filters.get("sections") or [],
        note=filters.get("note"), organization=company.name if company else "Universitet",
        logo=_logo(), emblem=_data_uri(REPORTS_DIR / "emblem.svg"), qr=qr_data_uri(verify_url), verify_url=verify_url,
        author=author.full_name if author else "", created=created.strftime("%d.%m.%Y %H:%M"),
        scope=_scope_lines(db, filters), labels={
            "category": CATEGORY_LABELS, "category_short": CATEGORY_SHORT, "category_abbr": CATEGORY_ABBR, "category_color": CATEGORY_COLORS,
            "track": TRACK_LABELS, "group": GROUP_LABELS, "group_color": GROUP_COLORS, "status": STATUS_LABELS,
            "section": SECTION_LABELS,
        },
        category_codes=CATEGORY_CODES,
    )


def _fetcher_allowed(url: str) -> bool:
    if url.startswith("data:"):
        return True
    if url.startswith("file://"):
        path = Path(url[len("file://"):]).resolve()
        return path.is_relative_to(REPORTS_DIR)
    return False


def render_pdf(html: str) -> tuple[bytes, int]:
    """HTML -> PDF. Tashqi manzillarga so'rov yuborilmaydi: faqat data: va hisobot papkasidagi fayllar."""
    from weasyprint import HTML
    from weasyprint.urls import URLFetcher

    class LocalOnly(URLFetcher):
        def fetch(self, url, headers=None):  # noqa: D401
            if not _fetcher_allowed(url):
                raise ValueError("tashqi manba taqiqlangan")
            return super().fetch(url, headers)

    document = HTML(string=html, base_url=REPORTS_DIR.as_uri() + "/", url_fetcher=LocalOnly(allowed_protocols=["data", "file"])).render()
    return document.write_pdf(), len(document.pages)
