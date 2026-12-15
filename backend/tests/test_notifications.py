"""Bildirishnomalar: bo'limlar, sahifalash, bittalab va bo'limi bilan o'qilgan qilish."""

import re
from pathlib import Path

from app.services.notifications import GROUP_OF, notify
from tests.conftest import TEST_PASSWORD

API = "/api/v1/notifications"


def _login(client, user):
    client.cookies.clear()
    client.post("/api/v1/auth/login", json={"email": user.email, "password": TEST_PASSWORD})


def test_groups_pages_and_reading(client, db_session, seed_users):
    me, other = seed_users["employee"], seed_users["manager"]
    for i in range(5):
        notify(db_session, [me.id], "ariza_returned", {"title": str(i)})
    notify(db_session, [me.id], "ariza_scored", {"title": "x", "score": 2})
    notify(db_session, [other.id], "ariza_scored", {"title": "y", "score": 1})
    db_session.commit()
    _login(client, me)

    body = client.get(f"{API}?group=documents&limit=3").json()
    assert len(body["items"]) == 3 and body["has_more"] and body["unread"]["documents"] == 5 and body["unread"]["scores"] == 1
    rest = client.get(f"{API}?group=documents&limit=3&before={body['items'][-1]['id']}").json()
    assert len(rest["items"]) == 2 and not rest["has_more"]

    first = body["items"][0]["id"]
    assert client.post(f"{API}/read", json={"ids": [first]}).status_code == 204
    assert client.get(f"{API}?unread=true").json()["unread"]["documents"] == 4
    client.post(f"{API}/read", json={"ids": [first], "read": False})
    assert client.get(f"{API}/badges").json()["unread"] == 6
    client.post(f"{API}/read", json={"group": "documents"})
    assert client.get(f"{API}/badges").json()["unread"] == 1
    client.post(f"{API}/read")
    assert client.get(f"{API}/badges").json()["unread"] == 0

    _login(client, other)  # birovning xabariga tegib bo'lmaydi
    theirs = client.get(API).json()["items"][0]
    assert not theirs["is_read"]
    _login(client, me)
    client.post(f"{API}/read", json={"ids": [theirs["id"]]})
    _login(client, other)
    assert not client.get(API).json()["items"][0]["is_read"]


def test_every_kind_has_a_group():
    used = set()
    for path in Path("app").rglob("*.py"):
        used |= set(re.findall(r'"((?:ariza|act|plan|role|force_majeure|correction_plan|responsible|recommendation|template|result)_[a-z_]+)"', path.read_text()))
    sent = {k for k in used if re.search(rf'notify\([^)]*"{k}"', "".join(p.read_text() for p in Path("app").rglob("*.py")), re.S)}
    assert sent <= set(GROUP_OF), sent - set(GROUP_OF)
