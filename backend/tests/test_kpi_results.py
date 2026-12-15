from tests.conftest import PERIOD, TEST_PASSWORD, open_window


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert resp.status_code == 200


def test_employee_can_list_own_kpi_results(
    client, seed_users, seed_departments, seed_employee_with_position, give_score
):
    give_score(30)

    _login(client, "employee@test.com")
    resp = client.get(f"/api/v1/kpi-results?user_id={seed_employee_with_position.id}")
    assert resp.status_code == 200
    assert resp.json()[0]["total_score"] == 30


def test_employee_cannot_list_others_kpi_results(
    client, seed_users, seed_departments, seed_employee_with_position, give_score
):
    give_score(30)

    _login(client, "other@test.com")
    resp = client.get(f"/api/v1/kpi-results?user_id={seed_employee_with_position.id}")
    assert resp.status_code == 403


def test_employee_cannot_list_all_kpi_results(client, seed_users):
    _login(client, "employee@test.com")
    resp = client.get("/api/v1/kpi-results")
    assert resp.status_code == 403


def test_admin_can_approve_kpi_result(
    client, seed_users, seed_departments, seed_employee_with_position, give_score, db_session
):
    open_window(db_session)
    give_score(30)

    _login(client, "superadmin@test.com")
    results = client.get(f"/api/v1/kpi-results?period={PERIOD}").json()
    resp = client.patch(f"/api/v1/kpi-results/{results[0]['id']}/approve", json={"comment": "Kengash qarori"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"
