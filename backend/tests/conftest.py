from datetime import date

import bcrypt
import pytest
from celery.app.task import Task
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.periods import current_academic_year
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.ariza import Ariza, ArizaStatus
from app.models.category_responsible import CategoryResponsible
from app.models.department import Department
from app.models.period_deadline import PeriodDeadline
from app.models.position import Position
from app.models.user import User, UserRole
from app.services import photos
from app.services.nizom_templates import ensure_templates
from app.services.scoring import load_tree, recompute_kpi_result

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

TEST_PASSWORD = "pass1234"
PERIOD = current_academic_year()
STRONG_PASSWORD = "Yulduz#Tog'-84-Daryo"

_real_gensalt = bcrypt.gensalt


@pytest.fixture(autouse=True)
def no_photo_downloads(monkeypatch):
    """Testlar internetga chiqmasin: rasm kerak bo'lgan test `_download`ni o'zi almashtiradi."""
    def offline(url, timeout):
        raise photos.PhotoError("testda tarmoq yo'q")

    monkeypatch.setattr(photos, "_download", offline)


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    """Testlar ishchi bazaga ham, /data ga ham tegmaydi; bcrypt esa eng kam aylanishda ishlaydi."""
    monkeypatch.setattr(bcrypt, "gensalt", lambda rounds=4: _real_gensalt(4))
    monkeypatch.setattr("app.main.bootstrap_super_admin", lambda: None)
    monkeypatch.setattr("app.main.bootstrap_nizom_templates", lambda: None)
    monkeypatch.setattr(Task, "apply_async", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.api.v1.arizalar.FILES_DIR", tmp_path / "arizalar")
    monkeypatch.setattr("app.api.v1.force_majeure.DOCUMENTS_DIR", tmp_path / "fm")
    monkeypatch.setattr("app.api.v1.setup.LOGO_DIR", tmp_path / "logo")
    monkeypatch.setattr("app.api.v1.setup.COVER_DIR", tmp_path / "logo" / "cover")


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def seed_users(db_session):
    super_admin = User(
        email="superadmin@test.com",
        password_hash=hash_password(TEST_PASSWORD),
        full_name="Super Admin",
        role=UserRole.super_admin,
    )
    db_session.add(super_admin)

    manager = User(
        email="manager@test.com",
        password_hash=hash_password(TEST_PASSWORD),
        full_name="Manager",
        role=UserRole.manager,
    )
    db_session.add(manager)
    db_session.flush()

    employee = User(
        email="employee@test.com",
        password_hash=hash_password(TEST_PASSWORD),
        full_name="Employee",
        role=UserRole.employee,
        manager_id=manager.id,
    )
    other_employee = User(
        email="other@test.com",
        password_hash=hash_password(TEST_PASSWORD),
        full_name="Other Employee",
        role=UserRole.employee,
    )
    admin = User(
        email="admin@test.com",
        password_hash=hash_password(TEST_PASSWORD),
        full_name="Admin",
        role=UserRole.admin,
    )
    inactive = User(
        email="inactive@test.com",
        password_hash=hash_password(TEST_PASSWORD),
        full_name="Inactive User",
        role=UserRole.employee,
        is_active=False,
    )

    db_session.add_all([employee, other_employee, admin, inactive])
    db_session.commit()

    return {
        "super_admin": super_admin,
        "manager": manager,
        "employee": employee,
        "other_employee": other_employee,
        "admin": admin,
        "inactive": inactive,
    }


@pytest.fixture()
def seed_departments(db_session):
    it_department = Department(name="IT")
    db_session.add(it_department)
    db_session.flush()

    dev_position = Position(department_id=it_department.id, title="Developer")
    db_session.add(dev_position)

    finance_department = Department(name="Finance")
    db_session.add(finance_department)
    db_session.commit()

    db_session.refresh(it_department)
    db_session.refresh(dev_position)
    db_session.refresh(finance_department)

    return {
        "it": it_department,
        "dev_position": dev_position,
        "finance": finance_department,
    }


@pytest.fixture()
def seed_kpi_template(db_session, seed_departments):
    """Nizomning haqiqiy ikki jadvali (darajali = "template")."""
    templates = ensure_templates(db_session)
    db_session.commit()
    return {"template": templates["titled"], "untitled": templates["untitled"]}


@pytest.fixture()
def seed_employee_with_position(db_session, seed_users, seed_departments, seed_kpi_template):
    employee = seed_users["employee"]
    employee.department_id = seed_departments["it"].id
    employee.position_id = seed_departments["dev_position"].id
    employee.is_teacher = True
    employee.kpi_track = "titled"
    employee.kpi_template_id = seed_kpi_template["template"].id
    db_session.commit()
    db_session.refresh(employee)
    return employee


@pytest.fixture()
def staff(db_session, seed_users, seed_employee_with_position):
    """Baholash jarayonining barcha ishtirokchilari."""
    people = {}
    for key, role in (
        ("science", UserRole.manager), ("methodical", UserRole.manager), ("quality", UserRole.quality_control),
        ("rector", UserRole.rector), ("prorektor", UserRole.prorektor_oquv),
    ):
        people[key] = User(
            email=f"{key}@test.com", password_hash=hash_password(TEST_PASSWORD), full_name=key.title(), role=role
        )
    db_session.add_all(people.values())
    db_session.flush()
    for code in ("science", "methodical"):
        db_session.add(CategoryResponsible(category_code=code, user_id=people[code].id))
    db_session.commit()
    return {**seed_users, **people}


@pytest.fixture()
def as_user(client):
    """as_user("employee@test.com") - shu foydalanuvchi sifatida kirgan mijoz."""
    def login(email: str):
        client.cookies.clear()
        response = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
        assert response.status_code == 200, response.text
        return client

    return login


def open_window(db, period=None):
    period = period or current_academic_year()
    db.add(PeriodDeadline(
        period=period, ariza_deadline=date(2099, 1, 1), recommendation_from=date(2000, 1, 1), recommendation_until=date(2099, 1, 1),
    ))
    db.commit()


@pytest.fixture()
def give_score(db_session, seed_employee_with_position):
    """give_score(80) - bandlarni ketma-ket to'ldirib, jami shuncha baholangan ariza yaratadi. Arizalarni qaytaradi."""
    def give(points: float, user: User = seed_employee_with_position) -> list[Ariza]:
        tree = load_tree(db_session, user.kpi_template_id)
        rows = []
        for indicator in tree.indicators.values():
            if points <= 0 or tree.category_of(indicator.id).is_bonus_category:
                continue
            subs = [s for s in tree.sub_items.values() if s.kpi_indicator_id == indicator.id]
            room = indicator.max_score
            for sub in subs or [None]:
                part = min(points, room, sub.max_score if sub else room)
                if part <= 0:
                    continue
                points, room = points - part, room - part
                rows.append(Ariza(
                    user_id=user.id, kpi_indicator_id=indicator.id, sub_item_id=sub.id if sub else None, period=PERIOD,
                    title="Ish", status=ArizaStatus.scored, raw_score=part, awarded_score=part,
                ))
        db_session.add_all(rows)
        recompute_kpi_result(db_session, user.id, PERIOD)
        db_session.commit()
        return rows

    return give
