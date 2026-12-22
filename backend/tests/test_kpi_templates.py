"""Nizom jadvallari: avtomatik yaratiladi, administrator faqat ichidagi bandlarni tahrirlaydi."""

import copy

import pytest
from sqlalchemy import select

from app.models.kpi_template import KpiTemplate
from app.services.nizom_templates import ensure_templates
from tests.conftest import PERIOD, TEST_PASSWORD

API = "/api/v1/kpi-templates"


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert resp.status_code == 200


@pytest.fixture()
def titled(client, seed_users, seed_kpi_template):
    _login(client, "admin@test.com")
    return client.get(f"{API}/{seed_kpi_template['template'].id}").json()


def _patch(client, template, categories):
    return client.patch(f"{API}/{template['id']}", json={"categories": categories})


def test_two_tables_per_year_and_idempotent(client, db_session, seed_users, seed_kpi_template):
    ensure_templates(db_session)
    _login(client, "employee@test.com")
    rows = client.get(API).json()
    assert {(r["track"], r["academic_year"], r["total_max_score"]) for r in rows} == {
        ("titled", PERIOD, 110), ("untitled", PERIOD, 110),
    }
    assert len(db_session.scalars(select(KpiTemplate)).all()) == 2


def test_tree_is_nested_like_the_document(titled):
    assert [(c["code"], c["max_score"]) for c in titled["categories"]] == [
        ("methodical", 36), ("international", 10), ("science", 34), ("social", 20), ("leadership", 10),
    ]
    with_subs = [i for c in titled["categories"] for i in c["indicators"] if i["sub_items"]]
    assert with_subs and all(s["letter"] for i in with_subs for s in i["sub_items"])


def test_only_admin_edits(client, seed_users, titled):
    _login(client, "manager@test.com")
    assert client.patch(f"{API}/{titled['id']}", json={"name": "X"}).status_code == 403


def test_edit_text_and_scores(client, titled):
    categories = copy.deepcopy(titled["categories"])
    first = categories[0]["indicators"]
    first[0]["name"] = "Yangilangan matn"
    plain = next(i for i in first if not i["sub_items"] and i["max_score"] > 1)
    plain["max_score"] -= 1
    first.append({"name": "Yangi band", "max_score": 1})
    body = _patch(client, titled, categories)
    assert body.status_code == 200, body.text
    result = body.json()["categories"][0]["indicators"]
    assert result[0]["name"] == "Yangilangan matn" and result[-1]["name"] == "Yangi band" and result[0]["id"] == first[0]["id"]


def test_totals_are_enforced(client, titled):
    categories = copy.deepcopy(titled["categories"])
    categories[0]["indicators"][0]["max_score"] += 1
    assert _patch(client, titled, categories).status_code == 400
    categories = copy.deepcopy(titled["categories"])
    categories[0]["max_score"] += 1
    assert _patch(client, titled, categories).status_code == 400
    assert _patch(client, titled, titled["categories"][1:]).status_code == 400


def test_used_indicator_cannot_be_removed(client, titled, give_score):
    give_score(1)
    _login(client, "admin@test.com")
    categories = copy.deepcopy(titled["categories"])
    removed = categories[0]["indicators"].pop(0)
    categories[0]["indicators"].append({"name": "O'rniga", "max_score": removed["max_score"]})
    assert _patch(client, titled, categories).status_code == 409


def test_previous_year_table_is_read_only(client, db_session, titled):
    template = db_session.get(KpiTemplate, titled["id"])
    template.is_active = False
    db_session.commit()
    assert client.patch(f"{API}/{titled['id']}", json={"name": "X"}).status_code == 409
    _login(client, "employee@test.com")
    assert client.get(f"{API}/{titled['id']}").status_code == 404


def test_sub_items_only_in_leadership_and_hints_are_saved(client, titled):
    categories = copy.deepcopy(titled["categories"])
    target = next(i for i in categories[0]["indicators"] if i["max_score"] > 1)
    target["sub_items"] = [{"letter": "a", "label": "Alohida bandcha", "max_score": target["max_score"]}]
    assert _patch(client, titled, categories).status_code == 400

    categories = copy.deepcopy(titled["categories"])
    categories[0]["indicators"][1]["hints"] = ["a) Birinchi tavsiya", "  ", "b) Ikkinchi"]
    body = _patch(client, titled, categories)
    assert body.status_code == 200, body.text
    assert body.json()["categories"][0]["indicators"][1]["hints"] == ["a) Birinchi tavsiya", "b) Ikkinchi"]
    leadership = body.json()["categories"][-1]["indicators"][0]
    assert len(leadership["sub_items"]) == 4
