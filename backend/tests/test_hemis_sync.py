"""HEMIS'dan avtomatik yangilanish: lavozim -> toifa -> Nizom jadvali, fanlar ro'yxati."""

import pytest
from sqlalchemy import select

from app.core.periods import current_academic_year
from app.models.ariza import Ariza
from app.models.department import Department
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.kpi_template import KpiTemplate
from app.models.position import Position
from app.models.teaching_subject import TeachingSubject
from app.models.user import User, UserRole
from app.services import hemis_rest
from app.services.teacher import is_teaching_position, is_untitled_position
from tests.conftest import TEST_PASSWORD

API = "/api/v1"


def row(position, *, department="Pedagogika kafedrasi", form="Asosiy ish joyi", degree="Darajasiz", rank="Unvonsiz", **extra):
    return {
        "id": 501, "employee_id_number": 12345, "full_name": "YUSUPOV AZIZ", "image_full": "https://h/p.jpg", "active": True,
        "department": {"id": 5 if department.startswith("Pedagogika") else sum(map(ord, department)), "name": department, "structureType": {
            "code": "12", "name": "Kafedra" if "kafedra" in department else "Bo'lim"}},
        "staffPosition": {"code": "1", "name": position}, "employmentForm": {"code": "11", "name": form},
        "employmentStaff": {"code": "11", "name": "1.0 stavka"}, "academicDegree": {"code": "10", "name": degree},
        "academicRank": {"code": "10", "name": rank}, "employeeStatus": {"code": "11", "name": "Ishlamoqda"}, **extra,
    }


def lesson(name, sid, kind="Ma'ruza", group="P-21"):
    return {"subject": {"id": sid, "name": name, "code": f"F{sid}"}, "semester": {"code": "11", "name": "1-semestr"},
            "trainingType": {"code": "11", "name": kind}, "group": {"id": 1, "name": group}}


@pytest.fixture()
def hemis(monkeypatch):
    state = {"rows": [row("Assistent")], "lessons": [], "error": None}

    def fake(path, params, timeout):
        if state["error"]:
            raise hemis_rest.HemisRestError(state["error"])
        if not path.endswith("employee-list"):
            return state["lessons"]
        # Haqiqiy HEMIS kabi: o'qituvchi lavozimlari "teacher", qolganlari "employee" ro'yxatida
        teaching = params["type"] == "teacher"
        return [r for r in state["rows"] if is_teaching_position(r["staffPosition"]["name"]) == teaching]

    monkeypatch.setattr(hemis_rest, "_get_all", fake)
    return state


@pytest.fixture()
def teacher(db_session, seed_users):
    user = seed_users["employee"]
    user.hemis_employee_id_number = "12345"
    db_session.commit()
    return user


def template_track(db, user):
    return db.get(KpiTemplate, user.kpi_template_id).track if user.kpi_template_id else None


@pytest.mark.parametrize("title,untitled,teaching", [
    ("Assistent", True, True), ("Assistent o‘qituvchi", True, True), ("Stajyor-o'qituvchi", True, True), ("Стажёр-преподаватель", True, True),
    ("Stajer-o'qituvchi", True, True), ("STAJER-O‘QITUVCHI", True, True), ("Stajor o'qituvchi", True, True), ("Stajiyor-o'qituvchi", True, True),
    ("Стажер-преподаватель", True, True), ("Стажёр-ўқитувчи", True, True), ("Asistent", True, True), ("Assistant", True, True), ("Ассистент", True, True),
    ("Stajirovka bo'limi boshlig'i", False, False),
    ("Katta o'qituvchi", False, True), ("O‘qituvchi", False, True), ("Dotsent", False, True), ("Professor", False, True),
    ("Kafedra mudiri", False, True), ("Bosh hisobchi", False, False), ("Prorektor", False, False), (None, False, False),
])
def test_position_rules(title, untitled, teaching):
    assert is_untitled_position(title) is untitled and is_teaching_position(title) is teaching


def test_sync_fills_profile_assigns_untitled_table_and_subjects(db_session, teacher, hemis):
    hemis["lessons"] = [lesson("Pedagogika", 1), lesson("Pedagogika", 1, "Amaliy", "P-22"), lesson("Psixologiya", 2)]
    changes = hemis_rest.sync_user(db_session, teacher)
    db_session.commit()
    assert changes["full_name"] == ["Employee", "Yusupov Aziz"]
    assert teacher.kpi_track == "untitled" and template_track(db_session, teacher) == "untitled"
    department = db_session.get(Department, teacher.department_id)
    assert department.hemis_id == "5" and department.department_type.value == "kafedra"
    assert db_session.get(Position, teacher.position_id).title == "Assistent"
    subjects = {s.name: s for s in db_session.scalars(select(TeachingSubject)).all()}
    assert set(subjects) == {"Pedagogika", "Psixologiya"}
    assert subjects["Pedagogika"].lessons_count == 2 and subjects["Pedagogika"].groups == ["P-21", "P-22"]
    # Qayta sinxronlash takrorlamaydi, HEMIS'dan olib tashlangan fan bizda ham yo'qoladi
    hemis["lessons"] = hemis["lessons"][:1]
    assert hemis_rest.sync_user(db_session, teacher) == {}
    assert db_session.scalars(select(TeachingSubject.name)).all() == ["Pedagogika"]


def test_promotion_switches_table_and_moves_arizalar(db_session, teacher, hemis):
    hemis_rest.sync_user(db_session, teacher)
    old = db_session.scalar(
        select(KpiIndicator).join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .where(KpiCategory.kpi_template_id == teacher.kpi_template_id, KpiCategory.code == "science")
    )
    sub = db_session.scalar(select(KpiIndicatorSubItem).where(KpiIndicatorSubItem.kpi_indicator_id == old.id))
    ariza = Ariza(user_id=teacher.id, kpi_indicator_id=old.id, sub_item_id=sub.id if sub else None, period=current_academic_year(), title="Ish")
    db_session.add(ariza)
    db_session.commit()
    hemis["rows"] = [row("Dotsent", degree="Falsafa doktori (PhD)", rank="Dotsent")]
    hemis_rest.sync_user(db_session, teacher)
    assert template_track(db_session, teacher) == "titled"
    new = db_session.get(KpiIndicator, ariza.kpi_indicator_id)
    assert new.key == old.key and db_session.get(KpiCategory, new.kpi_category_id).kpi_template_id == teacher.kpi_template_id
    assert teacher.academic_degree.value == "dotsent"


def test_prorektor_who_teaches_gets_a_table(db_session, teacher, hemis):
    teacher.role = UserRole.prorektor_oquv
    hemis["rows"] = [row("Prorektor", department="Rektorat"), row("Professor", form="Ichki o'rindoshlik")]
    hemis_rest.sync_user(db_session, teacher)
    assert teacher.is_teacher and template_track(db_session, teacher) == "titled" and teacher.role == UserRole.prorektor_oquv
    # Profil o'qituvchilik qatoridan (asosiy ish joyi prorektorlik bo'lsa ham), rol esa ikkala lavozimdan
    assert teacher.hemis_staff_position_name == "Professor" and teacher.hemis_department_name == "Pedagogika kafedrasi"
    assert [p["kind"] for p in teacher.hemis_positions] == ["teacher", "employee"]


def test_office_worker_gets_no_table_unless_teaching_subjects(db_session, teacher, hemis):
    hemis["rows"] = [row("Bosh hisobchi", department="Buxgalteriya")]
    hemis_rest.sync_user(db_session, teacher)
    assert not teacher.is_teacher and teacher.kpi_template_id is None
    hemis["lessons"] = [lesson("Moliya", 3)]
    hemis_rest.sync_user(db_session, teacher)
    assert teacher.is_teacher and template_track(db_session, teacher) == "titled"


def test_admin_lock_survives_sync(client, db_session, teacher, hemis, seed_users):
    hemis_rest.sync_user(db_session, teacher)
    db_session.commit()
    client.post(f"{API}/auth/login", json={"email": "admin@test.com", "password": TEST_PASSWORD})
    body = client.patch(f"{API}/users/{teacher.id}", json={"kpi_track": "titled"}).json()
    assert body["kpi_track"] == "titled" and body["track_locked"]
    hemis_rest.sync_user(db_session, teacher)
    assert teacher.kpi_track == "titled"
    body = client.patch(f"{API}/users/{teacher.id}", json={"kpi_track": "auto"}).json()
    assert body["kpi_track"] == "untitled" and not body["track_locked"]


def test_minimal_score_is_inherited_by_same_position_title(db_session, teacher, hemis):
    other = Department(name="Boshqa kafedra")
    db_session.add(other)
    db_session.flush()
    db_session.add(Position(department_id=other.id, title="Assistent", minimal_score=55))
    db_session.commit()
    hemis_rest.sync_user(db_session, teacher)
    assert db_session.get(Position, teacher.position_id).minimal_score == 55


def test_hemis_failure_does_not_break_login_data(db_session, teacher, hemis):
    hemis_rest.sync_user(db_session, teacher)
    db_session.commit()
    hemis["error"] = "HEMIS bilan aloqa yo'q"
    assert hemis_rest.try_sync_user(db_session, teacher) is False
    db_session.commit()
    assert teacher.hemis_sync_error and teacher.kpi_track == "untitled" and teacher.full_name == "Yusupov Aziz"


def test_sync_endpoints(client, db_session, teacher, hemis, seed_users):
    client.post(f"{API}/auth/login", json={"email": "employee@test.com", "password": TEST_PASSWORD})
    assert client.post(f"{API}/users/{teacher.id}/hemis-sync").status_code == 403
    assert client.post(f"{API}/users/me/hemis-sync").json()["kpi_track"] == "untitled"
    sheet = client.get(f"{API}/dashboard/my-kpi").json()
    assert sheet["profile"]["track"] == "untitled" and sheet["total_max"] == 110 and len(sheet["categories"]) == 5
    hemis["error"] = "HEMIS javobi: HTTP 500"
    assert client.post(f"{API}/users/me/hemis-sync").status_code == 503
    client.cookies.clear()
    client.post(f"{API}/auth/login", json={"email": "admin@test.com", "password": TEST_PASSWORD})
    assert client.post(f"{API}/users/{seed_users['manager'].id}/hemis-sync").status_code == 400


def test_login_sets_last_login_at(client, seed_users):
    resp = client.post(f"{API}/auth/login", json={"email": "employee@test.com", "password": TEST_PASSWORD})
    assert resp.json()["user"]["last_login_at"] is not None


def test_uppercase_names_are_written_properly():
    from app.services.teacher import person_name

    assert person_name("KARIMOVA O‘G‘ILOY ALI QIZI") == "Karimova O'g'iloy Ali qizi"
    assert person_name("TOSHMATOV VALI SOLI O‘G‘LI") == "Toshmatov Vali Soli o'g'li"
    assert person_name("Al-Xorazmiy Muso") == "Al-Xorazmiy Muso"
