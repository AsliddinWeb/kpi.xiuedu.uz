from tests.conftest import STRONG_PASSWORD, TEST_PASSWORD


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert resp.status_code == 200


def test_departments_hidden_from_employees_and_funds_from_managers(client, db_session, seed_users, seed_departments):
    seed_departments["dev_position"].bonus_fund = 5_000_000
    db_session.commit()

    def funds(email):
        _login(client, email)
        resp = client.get("/api/v1/departments")
        assert resp.status_code == 200
        return [p["bonus_fund"] for d in resp.json() for p in d["positions"]]

    assert funds("admin@test.com") == [5_000_000]
    assert funds("manager@test.com") == [None]
    _login(client, "employee@test.com")
    assert client.get("/api/v1/departments").status_code == 403


def test_list_departments_includes_nested_positions(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    resp = client.get("/api/v1/departments")
    assert resp.status_code == 200
    by_name = {d["name"]: d for d in resp.json()}
    assert [p["title"] for p in by_name["IT"]["positions"]] == ["Developer"]
    assert by_name["Finance"]["positions"] == []


def test_kafedra_inherits_parent_faculty_positions(client, seed_users):
    _login(client, "superadmin@test.com")
    faculty = client.post(
        "/api/v1/departments", json={"name": "Pedagogika fakulteti", "department_type": "faculty"}
    ).json()
    kafedra = client.post(
        "/api/v1/departments",
        json={"name": "Umumiy pedagogika kafedrasi", "department_type": "kafedra", "parent_department_id": faculty["id"]},
    ).json()

    client.post(f"/api/v1/departments/{faculty['id']}/positions", json={"title": "Dekan"})
    kafedra_position = client.post(f"/api/v1/departments/{kafedra['id']}/positions", json={"title": "Kafedra mudiri"}).json()

    detail = client.get(f"/api/v1/departments/{kafedra['id']}").json()
    positions = {p["title"]: p for p in detail["positions"]}
    assert set(positions.keys()) == {"Dekan", "Kafedra mudiri"}
    assert positions["Dekan"]["inherited_from_department_id"] == faculty["id"]
    assert positions["Kafedra mudiri"]["inherited_from_department_id"] is None
    assert positions["Kafedra mudiri"]["id"] == kafedra_position["id"]

    listing = {d["name"]: d for d in client.get("/api/v1/departments").json()}
    listed_positions = {p["title"] for p in listing["Umumiy pedagogika kafedrasi"]["positions"]}
    assert listed_positions == {"Dekan", "Kafedra mudiri"}
    # the faculty's own listing must NOT also show the kafedra's position
    assert {p["title"] for p in listing["Pedagogika fakulteti"]["positions"]} == {"Dekan"}


def test_create_department(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/departments", json={"name": "Marketing"})
    assert resp.status_code == 201
    assert resp.json()["name"] == "Marketing"


def test_create_department_with_type(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/departments", json={"name": "Filologiya fakulteti", "department_type": "faculty"})
    assert resp.status_code == 201
    assert resp.json()["department_type"] == "faculty"


def test_create_department_defaults_to_administrative_type(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/departments", json={"name": "Marketing 2"})
    assert resp.status_code == 201
    assert resp.json()["department_type"] == "administrative"


def test_get_department_by_id(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    it_id = seed_departments["it"].id
    resp = client.get(f"/api/v1/departments/{it_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == it_id


def test_get_department_not_found(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    resp = client.get("/api/v1/departments/9999")
    assert resp.status_code == 404


def test_create_department_with_unknown_parent(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    resp = client.post("/api/v1/departments", json={"name": "Sub", "parent_department_id": 9999})
    assert resp.status_code == 404


def test_delete_department_blocked_when_has_positions(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    it_id = seed_departments["it"].id
    resp = client.delete(f"/api/v1/departments/{it_id}")
    assert resp.status_code == 400


def test_delete_empty_department_succeeds(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    finance_id = seed_departments["finance"].id
    resp = client.delete(f"/api/v1/departments/{finance_id}")
    assert resp.status_code == 204


def test_create_position(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    it_id = seed_departments["it"].id
    resp = client.post(f"/api/v1/departments/{it_id}/positions", json={"title": "QA Engineer"})
    assert resp.status_code == 201
    assert resp.json()["title"] == "QA Engineer"


def test_delete_position_blocked_when_assigned(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    position_id = seed_departments["dev_position"].id

    it_id = seed_departments["it"].id
    client.post(
        "/api/v1/users",
        json={
            "email": "assigned@test.com",
            "password": STRONG_PASSWORD,
            "full_name": "Assigned",
            "role": "employee",
            "department_id": it_id,
            "position_id": position_id,
        },
    )

    resp = client.delete(f"/api/v1/positions/{position_id}")
    assert resp.status_code == 400


def test_update_position_title(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    position_id = seed_departments["dev_position"].id
    resp = client.patch(f"/api/v1/positions/{position_id}", json={"title": "Senior Developer"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "Senior Developer"


def test_create_position_with_minimal_score(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    it_id = seed_departments["it"].id
    resp = client.post(
        f"/api/v1/departments/{it_id}/positions", json={"title": "Katta o'qituvchi", "minimal_score": 60}
    )
    assert resp.status_code == 201
    assert resp.json()["minimal_score"] == 60


def test_update_position_minimal_score(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    position_id = seed_departments["dev_position"].id
    resp = client.patch(f"/api/v1/positions/{position_id}", json={"minimal_score": 70})
    assert resp.status_code == 200
    assert resp.json()["minimal_score"] == 70


def test_department_parent_can_be_cleared_but_not_looped(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    top = client.post("/api/v1/departments", json={"name": "Fakultet", "department_type": "faculty"}).json()["id"]
    low = client.post("/api/v1/departments", json={"name": "Kafedra", "parent_department_id": top}).json()["id"]
    assert client.patch(f"/api/v1/departments/{top}", json={"parent_department_id": low}).status_code == 400
    assert client.patch(f"/api/v1/departments/{low}", json={"name": "Yangi nom"}).json()["parent_department_id"] == top
    assert client.patch(f"/api/v1/departments/{low}", json={"parent_department_id": None}).json()["parent_department_id"] is None
    assert client.patch(f"/api/v1/departments/{low}", json={"name": "   "}).status_code == 422
    assert client.patch(f"/api/v1/departments/{low}", json={"name": "x" * 300}).status_code == 422


def test_position_amounts_can_be_cleared(client, seed_users, seed_departments):
    _login(client, "superadmin@test.com")
    url = f"/api/v1/positions/{seed_departments['dev_position'].id}"
    assert client.patch(url, json={"bonus_fund": 500, "minimal_score": 40}).json()["minimal_score"] == 40
    kept = client.patch(url, json={"title": "Dotsent"}).json()
    assert kept["bonus_fund"] == 500 and kept["minimal_score"] == 40
    cleared = client.patch(url, json={"bonus_fund": None, "minimal_score": None}).json()
    assert cleared["bonus_fund"] is None and cleared["minimal_score"] is None
