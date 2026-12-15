from datetime import date, timedelta

from tests.conftest import PERIOD, TEST_PASSWORD


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert resp.status_code == 200


def test_create_correction_plan_requires_admin(client, seed_users):
    _login(client, "manager@test.com")
    resp = client.post(
        "/api/v1/correction-plans",
        json={"user_id": seed_users["employee"].id, "period": PERIOD, "stage": "warning", "reason": "Past natija"},
    )
    assert resp.status_code == 403


def test_correction_plan_ladder(client, seed_users):
    """Nizom 3.3: individual reja -> yuklama 25% ga -> 2 ogohlantirish -> bekor qilish, bosqich tashlab o'tilmaydi."""
    _login(client, "admin@test.com")
    uid = seed_users["employee"].id

    def start(stage):
        body = {"user_id": uid, "period": PERIOD, "stage": stage, "reason": "Past natija"}
        return client.post("/api/v1/correction-plans", json=body)

    def fail(plan):
        done = client.patch(
            f"/api/v1/correction-plans/{plan['id']}/resolve", json={"min_score_met": False, "comment": "Me'yor bajarilmadi"}
        )
        assert done.status_code == 200 and done.json()["status"] == "resolved"

    for skipped in ("load_reduction", "warning", "termination"):
        assert start(skipped).status_code == 400
    plan = start("individual_plan").json()
    assert plan["status"] == "active" and plan["target_months"] == 3 and plan["deadline_at"]
    assert start("load_reduction").status_code == 409  # faol reja tugamagan
    assert client.patch(f"/api/v1/correction-plans/{plan['id']}/resolve", json={"min_score_met": False}).status_code == 422
    fail(plan)
    reduced = start("load_reduction").json()
    assert reduced["load_reduction_percent"] == 25.0
    fail(reduced)
    fail(start("warning").json())
    assert start("termination").status_code == 400  # ikkinchi ogohlantirish kerak
    fail(start("warning").json())
    assert start("termination").status_code == 201


def test_manager_can_list_but_not_create_correction_plans(client, seed_users):
    _login(client, "manager@test.com")
    resp = client.get("/api/v1/correction-plans")
    assert resp.status_code == 200


def _force_majeure(**extra):
    return {
        "period": PERIOD, "category": "system_outage", "description": "HEMIS uch kun ishlamadi",
        "event_date": date.today().isoformat(), **extra,
    }


def test_declare_and_resolve_force_majeure(client, seed_users):
    _login(client, "employee@test.com")
    created = client.post("/api/v1/force-majeure", json=_force_majeure())
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "pending" and body["affected_user_id"] == seed_users["employee"].id and not body["late_notice"]
    document = client.post(
        f"/api/v1/force-majeure/{body['id']}/document", files={"file": ("qaror.pdf", b"%PDF-1.4", "application/pdf")}
    )
    assert document.json()["document_name"] == "qaror.pdf"
    assert client.patch(f"/api/v1/force-majeure/{body['id']}/acknowledge", json={"comment": "ok!"}).status_code == 403

    _login(client, "admin@test.com")
    client.put(f"/api/v1/force-majeure/deadlines/{PERIOD}", json={"ariza_deadline": "2027-06-01"})
    decision = {"extension_days": 5, "comment": "Asosli"}
    acknowledged = client.patch(f"/api/v1/force-majeure/{body['id']}/acknowledge", json=decision)
    assert acknowledged.status_code == 200 and acknowledged.json()["status"] == "acknowledged"
    resolved = client.patch(f"/api/v1/force-majeure/{body['id']}/resolve", json={"comment": "Tugadi"})
    assert resolved.status_code == 200 and resolved.json()["status"] == "resolved"

    _login(client, "employee@test.com")
    assert client.get(f"/api/v1/force-majeure/deadlines/{PERIOD}").json()["effective_deadline"] == "2027-06-06"


def test_force_majeure_notice_rules(client, seed_users):
    _login(client, "employee@test.com")
    late = client.post("/api/v1/force-majeure", json=_force_majeure(event_date=(date.today() - timedelta(days=30)).isoformat()))
    assert late.json()["late_notice"] is True
    long = client.post(
        "/api/v1/force-majeure", json=_force_majeure(expected_end_date=(date.today() + timedelta(days=200)).isoformat())
    )
    assert long.json()["is_long_term"] is True
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert client.post("/api/v1/force-majeure", json=_force_majeure(event_date=tomorrow)).status_code == 422
    other = _force_majeure(affected_user_id=seed_users["other_employee"].id)
    assert client.post("/api/v1/force-majeure", json=other).status_code == 403


def test_employee_only_sees_own_or_org_wide_force_majeure(client, seed_users):
    _login(client, "admin@test.com")
    for description, uid in (("boshqasi uchun xabar", seed_users["other_employee"].id), ("butun tashkilot uchun", None)):
        body = _force_majeure(description=description, affected_user_id=uid)
        assert client.post("/api/v1/force-majeure", json=body).status_code == 201

    _login(client, "employee@test.com")
    descriptions = {row["description"] for row in client.get("/api/v1/force-majeure").json()}
    assert descriptions == {"butun tashkilot uchun"}


def test_incentive_create_and_revoke(client, seed_users):
    _login(client, "admin@test.com")
    created = client.post(
        "/api/v1/incentives",
        json={
            "user_id": seed_users["employee"].id,
            "period": PERIOD,
            "type": "certificate",
            "title": "Eng faol o'qituvchi",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "active"

    revoked = client.patch(f"/api/v1/incentives/{body['id']}/revoke", json={"revoked_reason": "Xato ma'lumot"})
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"

    second_revoke = client.patch(f"/api/v1/incentives/{body['id']}/revoke", json={"revoked_reason": "Yana"})
    assert second_revoke.status_code == 400


def test_employee_sees_only_own_incentives(client, seed_users):
    _login(client, "admin@test.com")
    client.post(
        "/api/v1/incentives",
        json={"user_id": seed_users["employee"].id, "period": PERIOD, "type": "title", "title": "A"},
    )
    client.post(
        "/api/v1/incentives",
        json={"user_id": seed_users["other_employee"].id, "period": PERIOD, "type": "title", "title": "B"},
    )

    _login(client, "employee@test.com")
    resp = client.get("/api/v1/incentives")
    assert resp.status_code == 200
    titles = {row["title"] for row in resp.json()}
    assert titles == {"A"}


def test_restrict_and_restore_user(client, seed_users):
    _login(client, "admin@test.com")
    employee_id = seed_users["employee"].id

    restricted = client.patch(f"/api/v1/users/{employee_id}/restrict", json={"is_restricted": True})
    assert restricted.status_code == 200
    assert restricted.json()["is_restricted"] is True

    deactivated = client.patch(f"/api/v1/users/{employee_id}", json={"is_active": False})
    assert deactivated.status_code == 200

    removed = client.get("/api/v1/users/removed")
    assert removed.status_code == 200
    assert any(u["id"] == employee_id for u in removed.json())

    restored = client.patch(f"/api/v1/users/{employee_id}/restore")
    assert restored.status_code == 200
    assert restored.json()["is_active"] is True


def test_teacher_sees_only_own_and_team_correction_plans(client, as_user, staff):
    as_user("admin@test.com")
    for key in ("employee", "other_employee"):
        assert client.post("/api/v1/correction-plans", json={
            "user_id": staff[key].id, "period": PERIOD, "stage": "individual_plan", "reason": "Minimal ball bajarilmadi", "target_months": 3,
        }).status_code == 201

    def visible(email):
        as_user(email)
        return {p["user_id"] for p in client.get("/api/v1/correction-plans").json()}

    both = {staff["employee"].id, staff["other_employee"].id}
    assert visible("employee@test.com") == {staff["employee"].id}
    assert visible("manager@test.com") == {staff["employee"].id}
    assert visible("rector@test.com") == both
    other = client.get(f"/api/v1/correction-plans?user_id={staff['other_employee'].id}")
    assert other.status_code == 200
    as_user("employee@test.com")
    assert client.get(f"/api/v1/correction-plans?user_id={staff['other_employee'].id}").json() == []


def test_rejected_force_majeure_tells_the_person(client, seed_users, db_session):
    _login(client, "employee@test.com")
    case = client.post("/api/v1/force-majeure", json=_force_majeure()).json()
    _login(client, "admin@test.com")
    feed = client.get("/api/v1/notifications").json()["items"]
    assert feed[0]["kind"] == "force_majeure_declared" and feed[0]["needs_action"]
    done = client.patch(f"/api/v1/force-majeure/{case['id']}/resolve", json={"comment": "Asos yetarli emas"})
    assert done.json()["status"] == "rejected"
    assert not client.get("/api/v1/notifications").json()["items"][0]["needs_action"]
    _login(client, "employee@test.com")
    assert client.get("/api/v1/notifications").json()["items"][0]["kind"] == "force_majeure_rejected"


def test_incentive_suggestions_default_to_current_year(client, seed_users):
    _login(client, "admin@test.com")
    assert client.get("/api/v1/incentives/recommendations").status_code == 200
