from app.models.work_plan import WorkPlan, WorkPlanStatus
from app.models.work_plan_item import WorkPlanItem
from tests.conftest import PERIOD, TEST_PASSWORD


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert resp.status_code == 200


def test_semester_review_requires_oversight(client, seed_users):
    _login(client, "manager@test.com")
    resp = client.post("/api/v1/summaries/semester-review", json={"period": PERIOD, "half": 1})
    assert resp.status_code == 403


def test_semester_review_generates_and_persists(
    client, seed_users, seed_departments, seed_employee_with_position, give_score
):
    give_score(30)

    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/summaries/semester-review", json={"period": PERIOD, "half": 1})
    assert resp.status_code == 201
    body = resp.json()
    assert body["type"] == "semester_review"
    assert body["period"] == PERIOD
    assert body["half"] == 1
    assert body["payload"]["organization_average_score"] == 30

    listed = client.get("/api/v1/summaries?type=semester_review").json()
    assert len(listed) == 1

    detail = client.get(f"/api/v1/summaries/{body['id']}").json()
    assert detail["id"] == body["id"]


def test_semester_review_invalid_half_rejected(client, seed_users):
    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/summaries/semester-review", json={"period": PERIOD, "half": 3})
    assert resp.status_code == 400


def test_year_end_includes_work_plan_fulfillment(client, db_session, seed_employee_with_position, give_score):
    give_score(30)
    plan = WorkPlan(user_id=seed_employee_with_position.id, period=PERIOD, status=WorkPlanStatus.approved)
    db_session.add(plan)
    db_session.flush()
    for quantity, done in ((2, 2), (2, 1), (1, 3)):
        db_session.add(WorkPlanItem(
            work_plan_id=plan.id, section="research", work_type="r18", title="Taqriz", quantity=quantity, done_quantity=done,
        ))
    db_session.commit()

    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/summaries/year-end", json={"academic_year": PERIOD})
    assert resp.status_code == 201
    body = resp.json()
    assert body["type"] == "year_end"
    assert body["payload"]["work_plan_fulfillment"] == {"under": 1, "met": 1, "exceeded": 1}
    assert len(body["payload"]["ranking"]) >= 1


def test_early_warning_flags_below_minimal_score(
    client, db_session, seed_users, seed_departments, seed_employee_with_position, give_score
):
    seed_departments["dev_position"].minimal_score = 50
    db_session.commit()

    give_score(30)

    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/summaries/early-warning", json={"period": PERIOD})
    assert resp.status_code == 201
    body = resp.json()
    assert body["type"] == "early_warning"
    flagged_ids = [f["user_id"] for f in body["payload"]["flagged"]]
    assert seed_employee_with_position.id in flagged_ids


def test_early_warning_does_not_flag_above_minimal_score(
    client, db_session, seed_users, seed_departments, seed_employee_with_position, give_score
):
    seed_departments["dev_position"].minimal_score = 10
    db_session.commit()

    give_score(30)

    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/summaries/early-warning", json={"period": PERIOD})
    assert resp.status_code == 201
    flagged_ids = [f["user_id"] for f in resp.json()["payload"]["flagged"]]
    assert seed_employee_with_position.id not in flagged_ids


def test_early_warning_does_not_create_correction_plan(
    client, db_session, seed_users, seed_departments, seed_employee_with_position, give_score
):
    seed_departments["dev_position"].minimal_score = 50
    db_session.commit()
    give_score(30)

    _login(client, "superadmin@test.com")
    client.post("/api/v1/summaries/early-warning", json={"period": PERIOD})

    plans = client.get("/api/v1/correction-plans").json()
    assert plans == []
