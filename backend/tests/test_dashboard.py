from tests.conftest import PERIOD, TEST_PASSWORD


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert resp.status_code == 200


def test_team_summary_requires_manager_or_above(client, seed_users):
    _login(client, "employee@test.com")
    resp = client.get("/api/v1/dashboard/team-summary")
    assert resp.status_code == 403


def test_team_summary_manager_sees_only_direct_reports(client, seed_users):
    _login(client, "manager@test.com")
    resp = client.get("/api/v1/dashboard/team-summary")
    assert resp.status_code == 200
    emails = {row["email"] for row in resp.json()}
    assert emails == {"employee@test.com"}


def test_team_summary_admin_sees_only_teachers(client, seed_employee_with_position):
    _login(client, "admin@test.com")
    resp = client.get("/api/v1/dashboard/team-summary")
    assert resp.status_code == 200
    emails = {row["email"] for row in resp.json()}
    assert emails == {"employee@test.com"}


def test_organization_summary_requires_admin(client, seed_users):
    _login(client, "manager@test.com")
    resp = client.get("/api/v1/dashboard/organization-summary")
    assert resp.status_code == 403


def test_organization_summary_counts(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    resp = client.get("/api/v1/dashboard/organization-summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_employees"] == len(seed_users)
    assert body["total_departments"] == 2
    assert body["results_computed"] == 0
    assert body["average_score"] is None


def test_department_comparison_requires_admin(client, seed_users, seed_departments):
    _login(client, "manager@test.com")
    resp = client.get("/api/v1/dashboard/department-comparison")
    assert resp.status_code == 403


def test_department_comparison_structure(client, seed_users, seed_departments, seed_employee_with_position):
    _login(client, "superadmin@test.com")
    resp = client.get("/api/v1/dashboard/department-comparison")
    assert resp.status_code == 200
    rows = {row["department_name"]: row for row in resp.json()}
    assert rows["IT"]["employee_count"] == 1
    assert rows["IT"]["average_score"] is None
    assert rows["Finance"]["employee_count"] == 0


def test_full_ariza_cycle_reflected_in_dashboards(
    client, seed_users, seed_departments, seed_kpi_template, seed_employee_with_position, give_score
):
    give_score(80)

    _login(client, "manager@test.com")
    team = client.get("/api/v1/dashboard/team-summary").json()
    employee_row = next(row for row in team if row["email"] == "employee@test.com")
    assert employee_row["latest_status"] == "computed"
    assert employee_row["latest_score"] == 80.0

    _login(client, "superadmin@test.com")
    org = client.get("/api/v1/dashboard/organization-summary").json()
    assert org["results_computed"] == 1
    assert org["average_score"] == 80.0

    departments = {row["department_name"]: row for row in client.get("/api/v1/dashboard/department-comparison").json()}
    assert departments["IT"]["average_score"] == 80.0


def test_leaderboard_ranks_by_total_score(
    client, seed_users, seed_departments, seed_kpi_template, seed_employee_with_position, give_score
):
    give_score(80)

    _login(client, "superadmin@test.com")
    resp = client.get(
        f"/api/v1/dashboard/leaderboard?kpi_template_id={seed_kpi_template['template'].id}&period={PERIOD}"
    )
    assert resp.status_code == 200
    rows = resp.json()
    assert rows[0]["user_id"] == seed_employee_with_position.id
    assert rows[0]["total_score"] == 80.0
    assert rows[0]["template_max_score"] == 110


def test_my_kpi_with_user_id_requires_oversight_or_manager(
    client, seed_users, seed_departments, seed_kpi_template, seed_employee_with_position, give_score
):
    give_score(30)
    target_id = seed_employee_with_position.id

    _login(client, "other@test.com")
    denied = client.get(f"/api/v1/dashboard/my-kpi?period={PERIOD}&user_id={target_id}")
    assert denied.status_code == 403

    _login(client, "superadmin@test.com")
    allowed_admin = client.get(f"/api/v1/dashboard/my-kpi?period={PERIOD}&user_id={target_id}")
    assert allowed_admin.status_code == 200
    assert allowed_admin.json()["total_score"] == 30

    _login(client, "manager@test.com")
    allowed_manager = client.get(f"/api/v1/dashboard/my-kpi?period={PERIOD}&user_id={target_id}")
    assert allowed_manager.status_code == 200


def test_organization_summary_period_filter(
    client, seed_users, seed_departments, seed_kpi_template, seed_employee_with_position, give_score
):
    give_score(30)

    _login(client, "superadmin@test.com")
    matching = client.get(f"/api/v1/dashboard/organization-summary?period={PERIOD}")
    assert matching.status_code == 200
    assert matching.json()["average_score"] == 30

    other_period = client.get("/api/v1/dashboard/organization-summary?period=2099-01")
    assert other_period.status_code == 200
    assert other_period.json()["average_score"] is None


def test_department_comparison_period_filter(
    client, seed_users, seed_departments, seed_kpi_template, seed_employee_with_position, give_score
):
    give_score(30)

    _login(client, "superadmin@test.com")
    resp = client.get(f"/api/v1/dashboard/department-comparison?period={PERIOD}")
    assert resp.status_code == 200
    it_row = next(r for r in resp.json() if r["department_id"] == seed_departments["it"].id)
    assert it_row["average_score"] == 30

    resp_other = client.get("/api/v1/dashboard/department-comparison?period=2099-01")
    it_row_other = next(r for r in resp_other.json() if r["department_id"] == seed_departments["it"].id)
    assert it_row_other["average_score"] is None


def test_team_summary_period_filter(
    client, seed_users, seed_departments, seed_kpi_template, seed_employee_with_position, give_score
):
    give_score(30)

    _login(client, "manager@test.com")
    resp = client.get(f"/api/v1/dashboard/team-summary?period={PERIOD}")
    assert resp.status_code == 200
    row = next(r for r in resp.json() if r["user_id"] == seed_employee_with_position.id)
    assert row["latest_score"] == 30

    resp_other = client.get("/api/v1/dashboard/team-summary?period=2099-01")
    row_other = next(r for r in resp_other.json() if r["user_id"] == seed_employee_with_position.id)
    assert row_other["latest_score"] is None
