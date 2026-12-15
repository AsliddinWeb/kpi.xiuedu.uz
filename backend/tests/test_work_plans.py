"""Shaxsiy ish reja: 3076-son qoidalar (bo'limlar, vaqt me'yorlari, tasdiqlash) va Nizom 2.2-band (tahlil, hisobot)."""

from datetime import date

import pytest
from sqlalchemy import select

from app.models.ariza import Ariza, ArizaStatus
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.notification import Notification
from app.models.teaching_subject import TeachingSubject
from app.models.user import UserRole
from app.models.work_plan import WorkPlan
from app.core import periods
from app.nizom.definition import TABLES
from app.nizom.work_types import SECTIONS, WORK_TYPES
from app.services import hemis_rest
from tests.conftest import PERIOD

API = "/api/v1/work-plans"
TEACHER, HEAD, APPROVER = "employee@test.com", "manager@test.com", "prorektor@test.com"
OK = {"approve": True, "comment": "Kelishildi"}


def item(section="research", work_type="r13", **extra):
    return {"section": section, "work_type": work_type, "title": "OAK jurnalida maqola", "semester": 1, "quantity": 2, **extra}


@pytest.fixture()
def lessons(db_session, seed_employee_with_position):
    db_session.add_all([
        TeachingSubject(user_id=seed_employee_with_position.id, education_year=PERIOD, hemis_subject_id=str(n), name="Dasturlash",
                        semester=semester, training_types=[], groups=[], lessons_count=30)
        for n, semester in ((1, "3-semestr"), (2, "4-semestr"))
    ])
    db_session.commit()


@pytest.fixture()
def plan(as_user, staff, lessons):
    """To'rt majburiy bo'limi to'ldirilgan qoralama."""
    client = as_user(TEACHER)
    body = client.post(API, json={"period": PERIOD}).json()
    for payload in (
        item(kpi_key="publications.oak", planned_score=3), item("methodical", "m10", title="Sillabus", quantity=1),
        item("mentoring", "m39", title="Sport tadbiri", quantity=2, semester=0),
    ):
        response = client.post(f"{API}/{body['id']}/items", json=payload)
        assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture()
def year_end(monkeypatch):
    """Hisobot va 2-semestr xulosasi ochilgan payt."""
    from app.api.v1 import work_plans
    monkeypatch.setattr(work_plans, "plan_report_opens", lambda period: date(2000, 5, 1))
    monkeypatch.setattr(work_plans, "review_opens", lambda period, semester: date(2000, 1, 1))


def waiting_kinds(db_session, user):
    db_session.expire_all()
    return sorted(db_session.scalars(select(Notification.kind).where(Notification.user_id == user.id, Notification.needs_action.is_(True))))


def approve(as_user, plan_id):
    assert as_user(TEACHER).post(f"{API}/{plan_id}/submit", json={}).status_code == 200
    assert as_user(HEAD).post(f"{API}/{plan_id}/decide", json=OK).json()["status"] == "agreed"
    assert as_user(APPROVER).post(f"{API}/{plan_id}/decide", json=OK).json()["status"] == "approved"


def test_catalog_matches_both_nizom_tables():
    keys = {
        key for table in TABLES.values() for c in table.categories for i in c.indicators
        for key in ([s.key for s in i.sub_items] or [i.key])
    }
    assert {k for w in WORK_TYPES for k in w.kpi} <= keys
    assert len({w.key for w in WORK_TYPES}) == len(WORK_TYPES)
    # 1-ilova 17 turdagi, 2-ilova 41 turdagi ish
    assert {w.number for w in WORK_TYPES if w.section == "teaching"} == {str(n) for n in range(1, 18)}
    assert [int(w.number) for w in WORK_TYPES if w.section in ("methodical", "research", "mentoring")] == list(range(1, 42))


def test_new_plan_starts_with_hemis_lessons(plan):
    lessons = [i for i in plan["items"] if i["section"] == "teaching"]
    assert [(i["title"], i["semester"], i["hours"]) for i in lessons] == [("Dasturlash", 1, 60), ("Dasturlash", 2, 60)]
    assert [s["code"] for s in plan["sections"]] == list(SECTIONS)
    teaching = plan["sections"][0]
    assert teaching["hours"] == 120 and teaching["hours_by_semester"] == [0, 60, 60]
    assert plan["expected_score"] == 3 and plan["status"] == "draft" and plan["can_edit"]


def test_only_teachers_and_one_plan_per_year(as_user, plan):
    assert as_user(TEACHER).post(API, json={"period": PERIOD}).status_code == 409
    assert as_user("admin@test.com").post(API, json={"period": PERIOD}).status_code == 403


def test_item_rules(as_user, plan):
    client, url = as_user(TEACHER), f"{API}/{plan['id']}/items"
    assert client.post(url, json=item(section="methodical")).status_code == 422  # tur boshqa bo'limniki
    assert client.post(url, json=item("teaching", "custom")).status_code == 422  # yuklama faqat me'yor bo'yicha
    assert client.post(url, json=item("teaching", "9a", quantity=8)).status_code == 422  # ko'pi bilan 7 bitiruvchi
    assert client.post(url, json=item(kpi_key="publications.oak", planned_score=4)).status_code == 422  # max 3
    assert client.post(url, json=item(kpi_key="leadership.rector", planned_score=1)).status_code == 422
    body = client.post(url, json=item("teaching", "9a", quantity=4)).json()
    assert next(i for i in body["items"] if i["work_type"] == "9a")["hours"] == 100


def test_expected_score_respects_nizom_limits(as_user, plan):
    """Ikki qator bitta bandchaga 3+3 ball rejalashtirsa ham jadval 3 balldan ortig'ini hisoblamaydi."""
    body = as_user(TEACHER).post(f"{API}/{plan['id']}/items", json=item(kpi_key="publications.oak", planned_score=3)).json()
    assert body["expected_score"] == 3


def test_submit_needs_every_required_section(as_user, plan):
    client = as_user(TEACHER)
    research = next(i for i in plan["items"] if i["section"] == "research")
    client.delete(f"{API}/items/{research['id']}")
    assert client.post(f"{API}/{plan['id']}/submit", json={}).status_code == 409


def test_approval_chain(as_user, db_session, plan, staff):
    url = f"{API}/{plan['id']}"
    assert as_user(HEAD).post(f"{url}/decide", json=OK).status_code == 409  # hali topshirilmagan
    assert as_user(TEACHER).post(f"{url}/submit", json={"comment": "Ko'rib chiqing"}).json()["status"] == "submitted"
    assert as_user(TEACHER).post(f"{url}/items", json=item()).status_code == 409
    assert as_user(TEACHER).post(f"{url}/decide", json=OK).status_code == 409  # o'zinikini tasdiqlay olmaydi
    assert as_user(APPROVER).post(f"{url}/decide", json=OK).status_code == 409  # avval mudir
    assert as_user(HEAD).get("/api/v1/notifications/badges").json()["plans"] == 1
    assert as_user(HEAD).post(f"{url}/decide", json={"approve": False, "comment": ""}).status_code == 422
    assert as_user(HEAD).post(f"{url}/decide", json={"approve": False, "comment": "Maqola kam"}).json()["status"] == "returned"

    approve(as_user, plan["id"])
    body = as_user(TEACHER).get(f"{API}/mine").json()
    assert [e["action"] for e in body["events"]] == ["created", "submitted", "returned", "submitted", "agreed", "approved"]
    assert not body["can_edit"] and as_user(HEAD).get("/api/v1/notifications/badges").json()["plans"] == 0
    kinds = set(db_session.scalars(select(Notification.kind).where(Notification.user_id == staff["employee"].id)).all())
    assert {"plan_returned", "plan_agreed", "plan_approved"} <= kinds
    assert as_user(HEAD).post(f"{url}/reopen", json={"comment": "Tuzatilsin"}).status_code == 403
    assert as_user(APPROVER).post(f"{url}/reopen", json={"comment": "Tuzatilsin"}).json()["status"] == "returned"


def test_plan_of_head_goes_straight_to_prorektor_and_prorektors_to_rector(as_user, db_session, plan, staff):
    staff["employee"].manager_id = None
    db_session.commit()
    assert as_user(TEACHER).post(f"{API}/{plan['id']}/submit", json={}).json()["status"] == "agreed"
    staff["employee"].role = UserRole.prorektor_oquv
    db_session.commit()
    assert as_user(APPROVER).post(f"{API}/{plan['id']}/decide", json=OK).status_code == 409
    assert as_user("rector@test.com").post(f"{API}/{plan['id']}/decide", json=OK).json()["status"] == "approved"


def test_visibility(as_user, plan):
    url = f"{API}/{plan['id']}"
    assert as_user("other@test.com").get(url).status_code == 404
    assert as_user("other@test.com").get(API).json() == []
    for email in (HEAD, APPROVER, "admin@test.com", "quality@test.com"):
        assert as_user(email).get(url).status_code == 200
    row = as_user(HEAD).get(API).json()[0]
    assert row["plan_id"] == plan["id"] and row["teaching_hours"] == 120 and not row["waiting"]


def test_progress_comes_from_hemis_and_accepted_documents(as_user, db_session, plan, staff, monkeypatch):
    approve(as_user, plan["id"])
    staff["employee"].hemis_id = "501"
    sub = db_session.scalar(
        select(KpiIndicatorSubItem).join(KpiIndicator).where(KpiIndicatorSubItem.key == "publications.oak").order_by(KpiIndicator.id)
    )
    for status, score in ((ArizaStatus.scored, 3), (ArizaStatus.submitted, None)):
        db_session.add(Ariza(
            user_id=staff["employee"].id, kpi_indicator_id=sub.kpi_indicator_id, sub_item_id=sub.id, period=PERIOD,
            title="Maqola", status=status, awarded_score=score,
        ))
    db_session.commit()
    monkeypatch.setattr(hemis_rest, "_get_all", lambda path, params, timeout: [
        {"subject": {"name": "DASTURLASH"}, "total_hours": 50}, {"subject": {"name": "Dasturlash"}, "total_hours": 25},
    ])
    body = as_user(TEACHER).post(f"{API}/{plan['id']}/hemis").json()
    assert [(i["done"], i["percent"]) for i in body["items"] if i["work_type"] == "1"] == [(60, 100), (15, 25)]
    article = next(i for i in body["items"] if i["section"] == "research")
    assert article["done"] == 1 and article["percent"] == 50 and article["done_auto"]
    assert body["earned_score"] == 3

    sport = next(i for i in body["items"] if i["section"] == "mentoring")
    body = as_user(TEACHER).patch(f"{API}/items/{sport['id']}/done", json={"done_quantity": 2, "done_note": "12-dekabr"}).json()
    assert next(i for i in body["items"] if i["id"] == sport["id"])["percent"] == 100


def test_addition_during_the_year_needs_head(as_user, plan):
    approve(as_user, plan["id"])
    body = as_user(TEACHER).post(f"{API}/{plan['id']}/items", json=item(title="Qo'shimcha maqola")).json()
    added = next(i for i in body["items"] if i["title"] == "Qo'shimcha maqola")
    assert added["state"] == "proposed" and added["added_later"]
    assert as_user(TEACHER).post(f"{API}/items/{added['id']}/decide", json=OK).status_code == 403
    assert as_user(HEAD).get("/api/v1/notifications/badges").json()["plans"] == 1
    body = as_user(HEAD).post(f"{API}/items/{added['id']}/decide", json=OK).json()
    assert next(i for i in body["items"] if i["id"] == added["id"])["state"] == "active"
    # Tasdiqlangan qatorlarni o'qituvchi o'zgartira ham, o'chira ham olmaydi.
    assert as_user(TEACHER).put(f"{API}/items/{added['id']}", json=item()).status_code == 409
    assert as_user(TEACHER).delete(f"{API}/items/{added['id']}").status_code == 409


def test_semester_review_and_year_report(as_user, db_session, plan, staff, year_end):
    approve(as_user, plan["id"])
    url = f"{API}/{plan['id']}"
    review = {"semester": 1, "verdict": "partial", "comment": "Maqola topshirilmagan"}
    assert as_user(TEACHER).post(f"{url}/review", json=review).status_code == 403
    assert as_user(HEAD).post(f"{url}/review", json=review).json()["events"][-1]["verdict"] == "partial"
    assert as_user(HEAD).get(API).json()[0]["reviewed_semesters"] == [1]

    assert as_user(TEACHER).post(f"{url}/report", json={"comment": "Reja to'liq bajarildi"}).json()["status"] == "reported"
    returned = {"approve": False, "comment": "Dalil yetarli emas"}
    assert as_user(HEAD).post(f"{url}/decide", json=returned).json()["status"] == "approved"
    # Qaytarilgan hisobot egasining menyusida kutayotgan ish bo'lib turadi
    assert as_user(TEACHER).get("/api/v1/notifications/badges").json()["plans"] == 1
    assert waiting_kinds(db_session, staff["employee"]) == ["plan_report_returned"]
    as_user(TEACHER).post(f"{url}/report", json={"comment": "Dalillar qo'shildi"})
    assert waiting_kinds(db_session, staff["employee"]) == []
    assert as_user(HEAD).post(f"{url}/decide", json=OK).status_code == 409  # 2-semestr xulosasi yo'q
    assert as_user(HEAD).post(f"{url}/review", json={**review, "semester": 2}).status_code == 200
    assert as_user(HEAD).post(f"{url}/decide", json=OK).json()["status"] == "closed"
    assert as_user(TEACHER).post(f"{url}/hemis").status_code == 409


def test_report_and_second_review_wait_for_year_end(as_user, plan, monkeypatch):
    from app.api.v1 import work_plans
    approve(as_user, plan["id"])
    monkeypatch.setattr(work_plans, "plan_report_opens", lambda period: date(2099, 5, 1))
    monkeypatch.setattr(work_plans, "review_opens", lambda period, semester: date(2099, 5, 1))
    review = {"semester": 2, "verdict": "done", "comment": "Hammasi bajarildi"}
    assert as_user(HEAD).post(f"{API}/{plan['id']}/review", json=review).status_code == 409
    response = as_user(TEACHER).post(f"{API}/{plan['id']}/report", json={"comment": "Hisobot"})
    assert response.status_code == 409 and "01.05.2099" in response.json()["detail"]


def test_plan_hours_failure_does_not_block_plan(as_user, db_session, plan, staff, monkeypatch):
    staff["employee"].hemis_id = "501"
    db_session.commit()

    def broken(path, params, timeout):
        raise hemis_rest.HemisRestError("yo'q")

    monkeypatch.setattr(hemis_rest, "_get_all", broken)
    assert as_user(TEACHER).post(f"{API}/{plan['id']}/hemis").status_code == 502
    assert db_session.get(WorkPlan, plan["id"]).hemis_hours is None


def test_year_calendar():
    assert periods.plan_report_opens("2026-2027") == date(2027, 5, 1)
    assert periods.review_opens("2026-2027", 1) == date(2026, 12, 1)


def test_rejected_proposal_is_fixed_and_sent_again(as_user, db_session, plan, staff, year_end):
    approve(as_user, plan["id"])
    url = f"{API}/{plan['id']}"
    added = as_user(TEACHER).post(f"{url}/items", json=item(title="Yangi maqola")).json()["items"]
    row = next(i for i in added if i["state"] == "proposed")
    assert waiting_kinds(db_session, staff["manager"]) == ["plan_item_proposed"]
    assert as_user(TEACHER).post(f"{url}/report", json={"comment": "Hisobot"}).status_code == 409  # taklif ochiq

    no = {"approve": False, "comment": "Jurnal nomini yozing"}
    body = as_user(HEAD).post(f"{API}/items/{row['id']}/decide", json=no).json()
    assert next(i for i in body["items"] if i["id"] == row["id"])["decision_note"] == "Jurnal nomini yozing"
    assert waiting_kinds(db_session, staff["manager"]) == []

    body = as_user(TEACHER).put(f"{API}/items/{row['id']}", json=item(title="OAK jurnalida yangi maqola")).json()
    again = next(i for i in body["items"] if i["id"] == row["id"])
    assert (again["state"], again["decision_note"]) == ("proposed", None)
    assert waiting_kinds(db_session, staff["manager"]) == ["plan_item_proposed"]


def test_due_date_stays_inside_the_year(as_user, plan):
    for due in ("2020-01-01", "2099-01-01"):
        assert as_user(TEACHER).post(f"{API}/{plan['id']}/items", json=item(due_date=due)).status_code == 422


def test_proposed_items_do_not_fill_a_required_section(as_user, db_session, plan):
    from app.models.work_plan_item import ItemState, WorkPlanItem
    row = db_session.scalar(select(WorkPlanItem).where(WorkPlanItem.work_plan_id == plan["id"], WorkPlanItem.section == "mentoring"))
    row.state = ItemState.rejected
    db_session.commit()
    assert as_user(TEACHER).post(f"{API}/{plan['id']}/submit", json={}).status_code == 409
