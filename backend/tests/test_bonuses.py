from app.models.correction_plan import CorrectionPlan, CorrectionPlanStage
from tests.conftest import PERIOD, TEST_PASSWORD, open_window


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert resp.status_code == 200


def _approved_kpi_result(client, give_score, db_session):
    open_window(db_session)
    give_score(80)
    _login(client, "superadmin@test.com")
    for result in client.get(f"/api/v1/kpi-results?period={PERIOD}").json():
        response = client.patch(f"/api/v1/kpi-results/{result['id']}/approve", json={"comment": "Kengash qarori"})
        assert response.status_code == 200


def test_list_bonuses_requires_admin(client, seed_users, seed_departments, give_score, db_session, seed_employee_with_position):
    _approved_kpi_result(client, give_score, db_session)
    _login(client, "manager@test.com")
    resp = client.get(f"/api/v1/bonuses?period={PERIOD}")
    assert resp.status_code == 403


def test_bonus_uses_position_fund(client, seed_users, seed_departments, give_score, db_session, seed_employee_with_position):
    seed_departments["dev_position"].bonus_fund = 1_000_000
    _approved_kpi_result(client, give_score, db_session)

    _login(client, "superadmin@test.com")
    resp = client.get(f"/api/v1/bonuses?period={PERIOD}")
    assert resp.status_code == 200
    row = resp.json()[0]
    assert row["bonus_fund"] == 1_000_000
    assert row["final_kpi_percent"] == 80.0
    assert row["bonus_amount"] == 800_000.0


def test_bonus_employee_override_wins_over_position(
    client, seed_users, seed_departments, give_score, db_session, seed_employee_with_position
):
    seed_departments["dev_position"].bonus_fund = 1_000_000
    seed_employee_with_position.bonus_fund_override = 500_000
    _approved_kpi_result(client, give_score, db_session)

    _login(client, "superadmin@test.com")
    resp = client.get(f"/api/v1/bonuses?period={PERIOD}")
    row = resp.json()[0]
    assert row["bonus_fund"] == 500_000
    assert row["bonus_amount"] == 400_000.0


def test_bonus_excludes_non_approved_kpi_results(
    client, seed_users, seed_departments, give_score, seed_employee_with_position
):
    give_score(80)

    _login(client, "superadmin@test.com")
    resp = client.get(f"/api/v1/bonuses?period={PERIOD}")
    assert resp.json() == []
    # Nol so'mlik ustama tasdiqlanmaydi: bu amal butun yilga bir marta qilinadi.
    assert client.post("/api/v1/bonuses/approve", json={"period": PERIOD}).status_code == 409


def test_bonus_status_and_approve_flow(client, seed_users, seed_departments, give_score, db_session, seed_employee_with_position):
    seed_departments["dev_position"].bonus_fund = 1_000_000
    _approved_kpi_result(client, give_score, db_session)

    _login(client, "superadmin@test.com")
    status_before = client.get(f"/api/v1/bonuses/status?period={PERIOD}").json()
    assert status_before["approved"] is False

    approve = client.post("/api/v1/bonuses/approve", json={"period": PERIOD})
    assert approve.status_code == 200
    assert approve.json()["approved"] is True

    status_after = client.get(f"/api/v1/bonuses/status?period={PERIOD}").json()
    assert status_after["approved"] is True

    # idempotent
    second_approve = client.post("/api/v1/bonuses/approve", json={"period": PERIOD})
    assert second_approve.status_code == 200


def test_export_blocked_until_bonus_approved(
    client, seed_users, seed_departments, give_score, db_session, seed_employee_with_position
):
    seed_departments["dev_position"].bonus_fund = 1_000_000
    _approved_kpi_result(client, give_score, db_session)

    _login(client, "superadmin@test.com")
    blocked = client.post("/api/v1/exports", json={"period": PERIOD})
    assert blocked.status_code == 400

    client.post("/api/v1/bonuses/approve", json={"period": PERIOD})

    allowed = client.post("/api/v1/exports", json={"period": PERIOD})
    assert allowed.status_code == 201


def test_load_reduction_correction_plan_cuts_bonus(
    client, db_session, seed_users, seed_departments, give_score, seed_employee_with_position
):
    seed_departments["dev_position"].bonus_fund = 1_000_000
    _approved_kpi_result(client, give_score, db_session)
    db_session.add(CorrectionPlan(
        user_id=seed_employee_with_position.id, period=PERIOD, stage=CorrectionPlanStage.load_reduction,
        reason="Past natijalar", load_reduction_percent=25, started_by_id=seed_users["admin"].id,
    ))
    db_session.commit()

    row = client.get(f"/api/v1/bonuses?period={PERIOD}").json()[0]
    assert row["bonus_amount"] == 600_000.0
