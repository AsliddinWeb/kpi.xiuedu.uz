"""Rol, yo'nalish mas'ulligi va kafedra jamoasi HEMIS lavozimidan o'zi aniqlanadi."""

import pytest
from sqlalchemy import select

from app.api.v1 import auth as auth_api
from app.core.security import verify_password
from app.models.audit_log import AuditLog
from app.models.category_responsible import CategoryResponsible
from app.models.notification import Notification
from app.models.user import AuthProvider, User, UserRole
from app.services import hemis_rest
from app.services.duties import role_from_jobs
from tests.conftest import TEST_PASSWORD
from tests.test_hemis_sync import hemis, row  # noqa: F401

API = "/api/v1"


@pytest.mark.parametrize("jobs,role", [
    ([("Rektor", "Rektorat")], "rector"),
    ([("Birinchi prorektor", "Rektorat")], "prorektor_birinchi"),
    ([("Yoshlar masalalari va ma'naviy-ma'rifiy ishlar bo'yicha birinchi prorektor", "Rektorat")], "prorektor_birinchi"),
    ([("O'quv ishlari bo'yicha prorektor", "Rektorat"), ("Professor", "Matematika kafedrasi")], "prorektor_oquv"),
    ([("Xalqaro hamkorlik, ilmiy ishlar va innovatsiyalar bo'yicha prorektor", "Rektorat")], "prorektor_xalqaro"),
    ([("Prorektor", "Rektorat")], "employee"),
    ([("Rektor", "Rektorat")], "rector"),
    ([("Universitet rektori", "Rektorat")], "rector"),
    ([("Ректор", "Ректорат")], "rector"),
    # "Direktor" so'zi "rektor" bilan tugaydi - bu rektor emas
    ([("Katta o'qituvchi", "Matematika kafedrasi"), ("Direktor", "Raqamli axborot texnologiyalari markazi")], "employee"),
    ([("Директор", "Центр цифровых технологий")], "employee"),
    ([("Rektor maslahatchisi", "Rektorat")], "employee"),
    ([("Rektor yordamchisi", "Rektorat")], "employee"),
    ([("Rektor maslahatchisi", "Rektorat")], "employee"),
    ([("Mutaxassis", "Ta'lim sifatini nazorat qilish bo'limi")], "quality_control"),
    ([("Kafedra mudiri", "Matematika kafedrasi")], "manager"),
    ([("Dekan", "Pedagogika fakulteti")], "manager"),
    ([("Dekan o'rinbosari", "Pedagogika fakulteti")], "employee"),
    ([("Bo'lim boshlig'i", "Ilmiy ishlar bo'limi")], "manager"),
    ([("Ombor mudiri", "Xo'jalik bo'limi")], "employee"),
    ([("Dotsent", "Xalqaro munosabatlar kafedrasi")], "employee"),
    ([("Bosh hisobchi", "Buxgalteriya")], "employee"),
])
def test_role_rules(jobs, role):
    assert role_from_jobs(jobs) == role


@pytest.fixture()
def login(client, db_session, monkeypatch, hemis):  # noqa: F811
    monkeypatch.setattr(auth_api, "exchange_code_for_token", lambda code: "token")
    monkeypatch.setattr(auth_api.settings, "frontend_base_url", "http://testserver")

    def run(rows, number="12345", lessons=()):
        monkeypatch.setattr(auth_api, "fetch_hemis_profile", lambda token: {
            "uuid": f"u-{number}", "employee_id_number": number, "type": "employee", "name": "X", "email": f"{number}@h.uz",
        })
        hemis["rows"] = [{**r, "employee_id_number": int(number), "id": int(number)} for r in rows]
        hemis["lessons"] = list(lessons)
        client.cookies.clear()
        client.cookies.set("hemis_oauth_state", "s")
        response = client.get(f"{API}/auth/hemis/callback?code=c&state=s", follow_redirects=False)
        db_session.expire_all()
        return response.headers["location"], db_session.scalar(select(User).where(User.hemis_employee_id_number == number))

    return run


def unit(name):
    return {"department": name}


def test_prorector_who_teaches_gets_both_duties(client, login):
    _, user = login([row("O'quv ishlari bo'yicha prorektor", **unit("Rektorat")), row("Professor", form="O'rindoshlik")])
    assert user.role == UserRole.prorektor_oquv and user.is_teacher and user.kpi_track == "titled"
    caps = client.get(f"{API}/auth/me").json()["capabilities"]
    assert caps["recommend_slot"] == "prorektor_oquv" and caps["can_teach"]


def test_role_is_taken_back_when_position_changes(db_session, login):
    _, user = login([row("Rektor", **unit("Rektorat"))])
    assert user.role == UserRole.rector
    _, user = login([row("Dotsent")])
    assert user.role == UserRole.employee


def test_inactive_position_gives_no_role(login):
    location, user = login([row("Rektor", **{**unit("Rektorat"), "active": False})])
    assert location.endswith("/dashboard") and user.role == UserRole.employee


def test_role_set_by_admin_is_kept(db_session, client, seed_users, login):
    _, user = login([row("Dotsent")])
    user_id = user.id
    client.cookies.clear()
    client.post(f"{API}/auth/login", json={"email": seed_users["super_admin"].email, "password": TEST_PASSWORD})
    assert client.patch(f"{API}/users/{user_id}", json={"role": "quality_control"}).json()["role_locked"] is True
    _, user = login([row("Dotsent")])
    assert user.role == UserRole.quality_control
    client.cookies.clear()
    client.post(f"{API}/auth/login", json={"email": seed_users["super_admin"].email, "password": TEST_PASSWORD})
    body = client.patch(f"{API}/users/{user_id}", json={"role": "auto"}).json()
    assert body["role"] == "employee" and body["role_locked"] is False


def test_staff_without_duty_enters_and_admins_are_told_once(db_session, client, seed_users, login):
    """Baholashga jalb qilingan, lekin HEMIS lavozimidan vazifasi chiqmaydigan xodim ham kiradi."""
    location, user = login([row("Uslubchi", **unit("Marketing bo'limi"))])
    assert location == "http://testserver/dashboard" and user.role == UserRole.employee and not user.is_teacher
    caps = client.get(f"{API}/auth/me").json()["capabilities"]
    assert caps["has_duty"] is False and not caps["can_teach"] and not caps["can_monitor"]
    href = f"/dashboard/employees/{user.id}"
    told = db_session.scalars(select(Notification).where(Notification.kind == "duty_needed", Notification.href == href)).all()
    assert {n.user_id for n in told} == {seed_users["super_admin"].id, seed_users["admin"].id} and all(n.needs_action for n in told)

    login([row("Uslubchi", **unit("Marketing bo'limi"))])  # ikkinchi kirishda takror xabar yo'q
    assert len(db_session.scalars(select(Notification).where(Notification.kind == "duty_needed")).all()) == len(told)

    # Administrator rol berdi: xabar yopiladi, xodimning vazifasi paydo bo'ladi
    user_id = user.id
    client.cookies.clear()
    client.post(f"{API}/auth/login", json={"email": seed_users["super_admin"].email, "password": TEST_PASSWORD})
    assert client.patch(f"{API}/users/{user_id}", json={"role": "quality_control"}).status_code == 200
    db_session.expire_all()
    assert not any(n.needs_action for n in db_session.scalars(select(Notification).where(Notification.kind == "duty_needed")))
    _, user = login([row("Uslubchi", **unit("Marketing bo'limi"))])
    assert client.get(f"{API}/auth/me").json()["capabilities"]["has_duty"] is True


def test_unit_head_becomes_direction_responsible_until_leaving(db_session, login):
    codes = lambda uid: set(db_session.scalars(select(CategoryResponsible.category_code).where(CategoryResponsible.user_id == uid)))  # noqa: E731
    _, user = login([row("Bo'lim boshlig'i", **unit("Ilmiy ishlar bo'limi"))])
    assert codes(user.id) == {"science"}
    # Yo'nalishda mas'ul bor: ikkinchi odam o'zi qo'shilib qolmaydi.
    _, second = login([row("Bo'lim boshlig'i", **unit("Ilmiy-innovatsion bo'limi"))], number="22222")
    assert codes(second.id) == set()
    _, user = login([row("Dotsent")])
    assert codes(user.id) == set()


def test_department_head_gets_own_teachers(db_session, login):
    _, teacher = login([row("Dotsent")])
    assert teacher.manager_id is None
    _, head = login([row("Kafedra mudiri")], number="22222")
    db_session.refresh(teacher)
    assert head.role == UserRole.manager and teacher.manager_id == head.id and head.manager_id is None
    _, newcomer = login([row("Assistent")], number="33333")
    assert newcomer.manager_id == head.id
    login([row("Dotsent")], number="22222")
    db_session.refresh(teacher)
    assert teacher.manager_id is None


def test_admin_cannot_borrow_rector_role_through_hemis_number(db_session, seed_users, hemis):  # noqa: F811
    user = seed_users["employee"]
    user.hemis_employee_id_number = "12345"
    hemis["rows"] = [row("Rektor", **unit("Rektorat"))]
    hemis_rest.sync_user(db_session, user)
    assert user.auth_provider == AuthProvider.local and user.role == UserRole.employee


def test_known_password_stops_working_after_hemis_link(db_session, seed_users, login):
    user = seed_users["employee"]
    user.hemis_employee_id_number = "12345"
    db_session.commit()
    _, user = login([row("Rektor", **unit("Rektorat"))])
    assert user.role == UserRole.rector and not verify_password(TEST_PASSWORD, user.password_hash)


def test_director_wrongly_made_rector_is_corrected(login, db_session):
    """Avvalgi xato: "Direktor" so'zidagi "rektor" rektor rolini bergan. Keyingi yangilash uni tuzatadi."""
    jobs = [row("Katta o'qituvchi", form="O'rindoshlik"), row("Direktor", **unit("Raqamli axborot texnologiyalari markazi"))]
    _, user = login(jobs)
    assert user.role == UserRole.employee and user.is_teacher
    user.role = UserRole.rector  # eski versiya bergan rol, administrator qulflamagan
    db_session.commit()
    _, user = login(jobs)
    assert user.role == UserRole.employee
    entry = db_session.scalars(select(AuditLog).where(AuditLog.action == "auto_role", AuditLog.entity_id == user.id)).all()[-1]
    assert entry.details["before"] == "rector" and entry.details["after"] == "employee"
