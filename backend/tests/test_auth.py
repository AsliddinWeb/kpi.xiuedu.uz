import time
from datetime import datetime, timedelta, timezone

import pytest

from app.core import security
from app.core.config import Settings, settings
from app.models.audit_log import AuditLog
from app.models.user_session import UserSession
from tests.conftest import TEST_PASSWORD

API = "/api/v1"
CREDENTIALS = {"email": "admin@test.com", "password": TEST_PASSWORD}


def test_login_success_sets_cookies(client, seed_users):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "employee@test.com", "password": TEST_PASSWORD},
    )
    assert resp.status_code == 200
    assert resp.json()["user"]["email"] == "employee@test.com"
    assert "access_token" in resp.cookies
    assert "session_refresh" in resp.cookies


def test_login_wrong_password(client, seed_users):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "employee@test.com", "password": "wrong-password"},
    )
    assert resp.status_code == 401


def test_login_unknown_email(client, seed_users):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@test.com", "password": TEST_PASSWORD},
    )
    assert resp.status_code == 401


def test_login_inactive_user_rejected(client, seed_users):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@test.com", "password": TEST_PASSWORD},
    )
    assert resp.status_code == 401


def test_me_requires_auth(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_me_returns_current_user(client, seed_users):
    client.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": TEST_PASSWORD})
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 200
    assert resp.json()["role"] == "admin"


def test_logout_clears_access(client, seed_users):
    client.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": TEST_PASSWORD})
    client.post("/api/v1/auth/logout")
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_refresh_issues_new_access_token(client, seed_users):
    client.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": TEST_PASSWORD})
    resp = client.post("/api/v1/auth/refresh")
    assert resp.status_code == 200
    assert "access_token" in resp.cookies



def test_logout_kills_the_session_on_server(client, seed_users):
    """Chiqishdan keyin o'g'irlangan access token ham, refresh token ham ishlamaydi."""
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    stolen = {c.name: c.value for c in client.cookies.jar}
    client.post(f"{API}/auth/logout")
    client.cookies.clear()
    client.cookies.set("access_token", stolen["access_token"])
    assert client.get(f"{API}/auth/me").status_code == 401
    client.cookies.clear()
    client.cookies.set("session_refresh", stolen["session_refresh"])
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_refresh_token_reuse_revokes_session(client, seed_users, db_session):
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    old = client.cookies.get("session_refresh")
    assert client.post(f"{API}/auth/refresh").status_code == 200
    assert client.cookies.get("session_refresh") != old
    session = db_session.query(UserSession).one()
    session.rotated_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()
    client.cookies.clear()
    client.cookies.set("session_refresh", old)
    assert client.post(f"{API}/auth/refresh").status_code == 401
    db_session.refresh(session)
    assert session.revoked_at is not None
    assert db_session.query(AuditLog).filter_by(action="session_token_reuse").count() == 1


def test_idle_session_expires(client, seed_users, db_session):
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    session = db_session.query(UserSession).one()
    session.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=settings.session_idle_minutes + 1)
    db_session.commit()
    assert client.get(f"{API}/auth/me").status_code == 401
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_lockout_after_repeated_failures(client, seed_users, db_session):
    wrong = {**CREDENTIALS, "password": "notog'ri"}
    for _ in range(settings.login_max_attempts):
        assert client.post(f"{API}/auth/login", json=wrong).status_code == 401
    assert client.post(f"{API}/auth/login", json=CREDENTIALS).status_code == 429
    user = seed_users["admin"]
    db_session.refresh(user)
    user.locked_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.commit()
    assert client.post(f"{API}/auth/login", json=CREDENTIALS).status_code == 200
    actions = [a.action for a in db_session.query(AuditLog).all()]
    assert actions.count("login_failed") == settings.login_max_attempts and "account_locked" in actions


def test_login_does_not_reveal_whether_account_exists(client, seed_users):
    unknown = client.post(f"{API}/auth/login", json={"email": "nobody@test.com", "password": "x"})
    known = client.post(f"{API}/auth/login", json={**CREDENTIALS, "password": "x"})
    inactive = client.post(f"{API}/auth/login", json={"email": "inactive@test.com", "password": TEST_PASSWORD})
    assert unknown.json() == known.json() == inactive.json()


def _enable_totp(client):
    secret = client.post(f"{API}/auth/totp/setup").json()["secret"]
    step = int(time.time()) // 30
    assert client.post(f"{API}/auth/totp/enable", json={"code": "000000"}).status_code in (400, 204)
    assert client.post(f"{API}/auth/totp/enable", json={"code": security.totp_code(secret, step - 1)}).status_code == 204
    return secret


def test_totp_login(client, seed_users, db_session):
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    secret = _enable_totp(client)
    db_session.refresh(seed_users["admin"])
    assert secret not in seed_users["admin"].totp_secret_enc
    client.cookies.clear()
    response = client.post(f"{API}/auth/login", json=CREDENTIALS)
    assert response.json() == {"status": "totp_required", "user": None} and "access_token" not in client.cookies
    assert client.get(f"{API}/auth/me").status_code == 401
    code = security.totp_code(secret, int(time.time()) // 30)
    assert client.post(f"{API}/auth/login/totp", json={"code": code}).json()["status"] == "ok"
    assert client.get(f"{API}/auth/me").json()["totp_enabled"] is True
    # Ishlatilgan kod ikkinchi marta o'tmaydi
    client.cookies.clear()
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    assert client.post(f"{API}/auth/login/totp", json={"code": code}).status_code == 401


def test_challenge_token_is_not_an_access_token(client, seed_users):
    client.cookies.set("access_token", security.create_challenge_token(seed_users["admin"].id))
    assert client.get(f"{API}/auth/me").status_code == 401


def test_admin_must_enable_2fa_when_required(client, seed_users, monkeypatch):
    monkeypatch.setattr(settings, "require_admin_2fa", True)
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    assert client.get(f"{API}/users").status_code == 403
    assert client.get(f"{API}/auth/me").json()["capabilities"]["must_setup_totp"] is True
    _enable_totp(client)
    assert client.get(f"{API}/users").status_code == 200


def test_password_policy_and_other_sessions_closed(client, seed_users, db_session):
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    other = client.cookies.get("access_token")
    client.cookies.clear()
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    change = lambda new: client.patch(f"{API}/users/me/password", json={"current_password": TEST_PASSWORD, "new_password": new})
    for weak in ("Qisqa1!", "aaaaaaaaaaaaaaa", "admin-Parol-2026!", "hammasikichikharf"):
        assert change(weak).status_code == 400, weak
    assert change("Yulduz#Tog'-84-Daryo").status_code == 204
    assert client.get(f"{API}/auth/me").status_code == 200
    client.cookies.clear()
    client.cookies.set("access_token", other)
    assert client.get(f"{API}/auth/me").status_code == 401


def test_temporary_password_must_be_changed(client, seed_users):
    client.post(f"{API}/auth/login", json={"email": "superadmin@test.com", "password": TEST_PASSWORD})
    temporary = client.post(f"{API}/users/{seed_users['manager'].id}/reset-password").json()["temporary_password"]
    client.cookies.clear()
    client.post(f"{API}/auth/login", json={"email": "manager@test.com", "password": temporary})
    assert client.get(f"{API}/users").status_code == 403
    body = {"current_password": temporary, "new_password": "Yulduz#Tog'-84-Daryo"}
    assert client.patch(f"{API}/users/me/password", json=body).status_code == 204
    assert client.get(f"{API}/users").status_code == 200


def test_admin_cannot_reset_privileged_password(client, seed_users):
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    assert client.post(f"{API}/users/{seed_users['super_admin'].id}/reset-password").status_code == 403


@pytest.mark.parametrize("headers,code", [
    ({"origin": "https://yomon.example"}, 403), ({"sec-fetch-site": "cross-site"}, 403), ({}, 200),
])
def test_cross_site_writes_are_refused(client, seed_users, headers, code):
    assert client.post(f"{API}/auth/login", json=CREDENTIALS, headers=headers).status_code == code


def test_security_headers_and_session_list(client, seed_users):
    response = client.post(f"{API}/auth/login", json=CREDENTIALS, headers={"x-real-ip": "203.0.113.9", "user-agent": "Test/1"})
    assert response.headers["x-content-type-options"] == "nosniff" and response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"
    cookies = response.headers.get_list("set-cookie")
    assert all("HttpOnly" in c and "SameSite=lax" in c for c in cookies)
    (session,) = client.get(f"{API}/auth/sessions").json()
    assert session["ip_address"] == "203.0.113.9" and session["is_current"]


def test_role_change_signs_the_user_out(client, seed_users):
    client.post(f"{API}/auth/login", json={"email": "employee@test.com", "password": TEST_PASSWORD})
    employee_token = client.cookies.get("access_token")
    client.cookies.clear()
    client.post(f"{API}/auth/login", json=CREDENTIALS)
    assert client.patch(f"{API}/users/{seed_users['employee'].id}", json={"role": "manager"}).status_code == 200
    client.cookies.clear()
    client.cookies.set("access_token", employee_token)
    assert client.get(f"{API}/auth/me").status_code == 401


def test_production_refuses_weak_secrets():
    weak = Settings(
        database_url="x", redis_url="x", jwt_secret="changeme-in-production", super_admin_email="a@b.uz",
        super_admin_password="changeme-in-production", env="production", frontend_base_url="http://x",
    )
    with pytest.raises(RuntimeError):
        weak.assert_production_ready()
    weak.env = "development"
    weak.assert_production_ready()


def test_cookie_left_by_previous_version_does_not_break_refresh(client, seed_users):
    client.cookies.set("refresh_token", "eski-versiya-tokeni")
    login = client.post(f"{API}/auth/login", json={"email": "employee@test.com", "password": TEST_PASSWORD})
    assert any(h.startswith('refresh_token=""') for h in login.headers.get_list("set-cookie"))
    assert client.post(f"{API}/auth/refresh").status_code == 200
