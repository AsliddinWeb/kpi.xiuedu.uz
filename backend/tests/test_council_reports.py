from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models.ariza import Ariza, ArizaStatus
from app.models.ariza_file import ArizaFile
from app.models.audit_log import AuditLog
from app.models.council_report import COMPLETED, CouncilReport
from app.models.department import Department, DepartmentType
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_result import KpiResult, KpiResultStatus
from app.services import council_report as service
from app.tasks import council_report as task
from tests.conftest import PERIOD, TEST_PASSWORD


def _login(client, email):
    assert client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD}).status_code == 200


@pytest.fixture()
def university(db_session, seed_users, seed_kpi_template):
    """Fakultet -> kafedra; ikki o'qituvchi: biri natijali va hujjatli, biri bo'sh."""
    faculty = Department(name="Pedagogika fakulteti", department_type=DepartmentType.faculty)
    db_session.add(faculty)
    db_session.flush()
    kafedra = Department(name="Umumiy pedagogika kafedrasi", department_type=DepartmentType.kafedra, parent_department_id=faculty.id)
    other = Department(name="Iqtisodiyot kafedrasi", department_type=DepartmentType.kafedra)
    db_session.add_all([kafedra, other])
    db_session.flush()

    template = seed_kpi_template["template"]
    teachers = [seed_users["employee"], seed_users["other_employee"]]
    for user, department in zip(teachers, (kafedra, other)):
        user.is_teacher = True
        user.kpi_track = "titled"
        user.kpi_template_id = template.id
        user.department_id = department.id

    science = db_session.scalar(select(KpiCategory).where(KpiCategory.kpi_template_id == template.id, KpiCategory.code == "science"))
    indicator = db_session.scalar(select(KpiIndicator).where(KpiIndicator.kpi_category_id == science.id))
    db_session.add(KpiResult(
        user_id=teachers[0].id, kpi_template_id=template.id, period=PERIOD, total_score=12.5,
        category_breakdown={str(science.id): 12.5}, status=KpiResultStatus.approved,
    ))
    for state in (ArizaStatus.scored, ArizaStatus.submitted):
        ariza = Ariza(user_id=teachers[0].id, kpi_indicator_id=indicator.id, period=PERIOD, status=state, title="Maqola")
        db_session.add(ariza)
        db_session.flush()
        db_session.add(ArizaFile(ariza_id=ariza.id, file_url="/x", original_filename="a.pdf"))
        db_session.add(ArizaFile(ariza_id=ariza.id, file_url="/y", original_filename="b.pdf"))
    db_session.commit()
    return {"faculty": faculty, "kafedra": kafedra, "other": other, "teachers": teachers}


def _filters(**extra):
    base = {"period": PERIOD, "track": "all", "approved_only": False, "date_from": None, "date_to": None, "top_n": 10,
            "employee_sort": "score", "sections": list(service.SECTION_LABELS)}
    return {**base, **extra}


def test_collect_groups_by_faculty_and_department(db_session, university):
    data = service.collect(db_session, _filters())
    assert data["total"]["count"] == 2
    assert data["total"]["docs"] == 2
    assert data["total"]["files"] == 4
    assert data["total"]["participation"] == 50.0
    assert data["total"]["categories"]["science"] == 6.25
    faculties = {row["name"]: row for row in data["faculties"]}
    assert faculties["Pedagogika fakulteti"]["avg"] == 12.5
    assert faculties[service.NO_FACULTY]["avg"] == 0
    assert data["departments"][0]["name"] == "Umumiy pedagogika kafedrasi"
    assert data["departments"][0]["rank"] == 1
    assert data["pipeline"]["science"]["scored"] == 1


def test_collect_filters(db_session, university):
    by_faculty = service.collect(db_session, _filters(faculty_id=university["faculty"].id))
    assert [p.name for p in by_faculty["people"]] == [university["teachers"][0].full_name]
    by_department = service.collect(db_session, _filters(department_id=university["other"].id))
    assert [p.name for p in by_department["people"]] == [university["teachers"][1].full_name]
    assert service.collect(db_session, _filters(approved_only=True))["total"]["count"] == 1
    assert service.collect(db_session, _filters(track="untitled"))["total"]["count"] == 0
    future = (date.today() + timedelta(days=400)).isoformat()
    later = service.collect(db_session, _filters(date_from=future))
    assert later["total"]["count"] == 2 and later["total"]["docs"] == 0


def test_create_list_and_verify(client, university, monkeypatch):
    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/reports/council", json={"period": PERIOD, "title": "  ", "faculty_id": university["faculty"].id})
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "pending"
    assert body["title"] == "KPI natijalari bo'yicha hisobot"
    assert body["number"].startswith("KPI-")
    token = body["verify_url"].rsplit("/", 1)[1]
    assert len(token) >= 30

    assert client.get(f"/api/v1/reports/council/{body['id']}/download").status_code == 400
    assert len(client.get("/api/v1/reports/council").json()) == 1

    public = client.get(f"/api/v1/public/reports/{token}")
    assert public.status_code == 200
    assert public.json()["number"] == body["number"]
    assert "Fakultet: Pedagogika fakulteti" in public.json()["scope"]
    assert "people" not in public.json()
    assert client.get("/api/v1/public/reports/" + "x" * 32).status_code == 404


def test_employee_cannot_create(client, university):
    _login(client, "employee@test.com")
    assert client.post("/api/v1/reports/council", json={"period": PERIOD}).status_code == 403
    assert client.get("/api/v1/reports/council").status_code == 403


def test_faculty_filter_must_be_a_faculty(client, university):
    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/reports/council", json={"period": PERIOD, "faculty_id": university["kafedra"].id})
    assert resp.status_code == 400
    resp = client.post("/api/v1/reports/council", json={"period": PERIOD, "date_from": "2027-02-01", "date_to": "2027-01-01"})
    assert resp.status_code == 422


def test_real_pdf_render_and_download(client, db_session, university, tmp_path, monkeypatch):
    monkeypatch.setattr(task, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr("app.api.v1.council_reports.REPORTS_DIR", tmp_path)
    monkeypatch.setattr(service, "LOGO_DIR", tmp_path / "nologo")
    _login(client, "admin@test.com")
    created = client.post("/api/v1/reports/council", json={"period": PERIOD, "note": "Kengash majlisi uchun"}).json()

    report = db_session.get(CouncilReport, created["id"])
    task.build(db_session, report)
    db_session.commit()
    assert report.status == COMPLETED
    assert report.pages >= 5
    assert report.summary == {"teachers": 2, "average_score": 6.25, "documents": 2, "faculties": 2, "departments": 2}

    resp = client.get(f"/api/v1/reports/council/{report.id}/download")
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF")
    assert resp.headers["content-type"] == "application/pdf"
    actions = set(db_session.scalars(select(AuditLog.action)).all())
    assert {"create_council_report", "download_council_report"} <= actions


def test_pdf_never_fetches_remote_resources():
    assert service._fetcher_allowed("data:image/png;base64,AAAA")
    assert service._fetcher_allowed((service.REPORTS_DIR / "fonts" / "OFL.txt").as_uri())
    assert not service._fetcher_allowed("https://example.com/x.png")
    assert not service._fetcher_allowed("file:///etc/passwd")
    assert not service._fetcher_allowed((service.REPORTS_DIR / ".." / ".." / "core" / "config.py").as_uri())


def test_delete_only_by_author_or_admin(client, db_session, university, staff):
    _login(client, "quality@test.com")
    created = client.post("/api/v1/reports/council", json={"period": PERIOD}).json()
    _login(client, "rector@test.com")
    assert client.delete(f"/api/v1/reports/council/{created['id']}").status_code == 403
    _login(client, "quality@test.com")
    assert client.delete(f"/api/v1/reports/council/{created['id']}").status_code == 204
    assert db_session.get(CouncilReport, created["id"]) is None
