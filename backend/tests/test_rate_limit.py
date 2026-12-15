import pytest

from app.core.rate_limit import limiter
from tests.conftest import TEST_PASSWORD


@pytest.fixture()
def rate_limiting_enabled():
    previous = limiter.enabled
    limiter.enabled = True
    limiter._storage.reset()
    yield
    limiter.enabled = previous
    limiter._storage.reset()


def test_refresh_is_rate_limited(client, rate_limiting_enabled):
    codes = [client.post("/api/v1/auth/refresh").status_code for _ in range(601)]
    assert codes[0] == 401 and codes[-1] == 429


def test_login_succeeds_within_limit(client, seed_users, rate_limiting_enabled):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "employee@test.com", "password": TEST_PASSWORD},
    )
    assert resp.status_code == 200
