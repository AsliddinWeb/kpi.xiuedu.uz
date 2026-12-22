"""Baholash jarayoni: yuklash -> mas'ul xulosasi -> sifat bo'limi bali -> rahbar tavsiyasi -> akt."""

from datetime import date

import pytest
from sqlalchemy import select

from app.core.periods import current_academic_year
from app.models.ariza import Ariza
from app.models.kpi_category import KpiCategory
from app.models.kpi_indicator import KpiIndicator
from app.models.kpi_indicator_sub_item import KpiIndicatorSubItem
from app.models.notification import Notification
from app.models.period_deadline import PeriodDeadline
from app.models.user import User
from app.services.scoring import user_share
from tests.conftest import open_window

API = "/api/v1"
PDF = b"%PDF-1.4 test"
EMPLOYEE, SCIENCE, METHODICAL, QUALITY, ADMIN, SUPER = (
    f"{n}@test.com" for n in ("employee", "science", "methodical", "quality", "admin", "superadmin")
)


@pytest.fixture()
def bands(db_session, staff, seed_kpi_template):
    """Darajali jadvalning ilmiy bandlari: [(band, bandchalar)]."""
    template_id = seed_kpi_template["template"].id
    rows = db_session.scalars(
        select(KpiIndicator).join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .where(KpiCategory.kpi_template_id == template_id, KpiCategory.code == "science").order_by(KpiIndicator.order_index)
    ).all()
    return [
        (i, db_session.scalars(select(KpiIndicatorSubItem).where(KpiIndicatorSubItem.kpi_indicator_id == i.id)).all())
        for i in rows
    ]


def submit(client, indicator, sub=None, *, title="Maqola", authors=1, content=PDF, name="dalil.pdf", **extra):
    data = {"indicator_id": indicator.id, "title": title, "employee_comment": "Izoh matni", "authors_count": authors, **extra}
    if sub is not None:
        data["sub_item_id"] = sub.id
    return client.post(f"{API}/arizalar", data=data, files=[("files", (name, content, "application/pdf"))])


def review(client, ariza_id, decision="pass", comment="Hujjat to'liq"):
    return client.post(f"{API}/arizalar/{ariza_id}/review", json={"decision": decision, "comment": comment})


def score(client, ariza_id, value, comment="Nizom bo'yicha"):
    return client.post(f"{API}/arizalar/{ariza_id}/score", json={"raw_score": value, "comment": comment})


def with_hints(bands):
    return next(i for i, _ in bands if i.hints)


def without_subs(bands):
    return next(i for i, subs in bands if not subs)


def test_full_path_with_history(as_user, bands, staff, db_session):
    indicator = with_hints(bands)
    response = submit(as_user(EMPLOYEE), indicator)
    assert response.status_code == 201, response.text
    ariza = response.json()
    assert ariza["status"] == "submitted" and ariza["period"] == current_academic_year()

    # Xulosasiz ball qo'yib bo'lmaydi
    assert score(as_user(QUALITY), ariza["id"], 1).status_code == 409
    assert as_user(SCIENCE).get(f"{API}/notifications/badges").json()["review"] == 1
    assert review(as_user(SCIENCE), ariza["id"]).json()["status"] == "verified"
    quality = as_user(QUALITY)
    assert quality.get(f"{API}/notifications/badges").json()["score"] == 1
    scored = score(quality, ariza["id"], 0.5).json()
    assert scored["status"] == "scored" and scored["awarded_score"] == 0.5

    client = as_user(EMPLOYEE)
    detail = client.get(f"{API}/arizalar/{ariza['id']}").json()
    assert [e["action"] for e in detail["events"]] == ["submitted", "verified", "scored"]
    assert all(e["comment"] for e in detail["events"])
    sheet = client.get(f"{API}/dashboard/my-kpi").json()
    assert sheet["total_score"] == 0.5
    kinds = db_session.scalars(select(Notification.kind).where(Notification.user_id == staff["employee"].id)).all()
    assert {"ariza_verified", "ariza_scored"} <= set(kinds)


def test_every_step_needs_a_comment(as_user, bands):
    indicator = without_subs(bands)
    client = as_user(EMPLOYEE)
    assert submit(client, indicator, employee_comment="  ").status_code == 400
    ariza_id = submit(client, indicator).json()["id"]
    client = as_user(SCIENCE)
    assert review(client, ariza_id, comment="   ").status_code == 422
    assert review(client, ariza_id).status_code == 200
    assert score(as_user(QUALITY), ariza_id, 1, comment="").status_code == 422


def test_responsible_only_own_direction_and_never_scores(as_user, bands, staff):
    ariza_id = submit(as_user(EMPLOYEE), without_subs(bands)).json()["id"]
    assert review(as_user(METHODICAL), ariza_id).status_code == 403
    assert review(as_user(QUALITY), ariza_id).status_code == 403
    assert review(as_user(ADMIN), ariza_id).status_code == 403
    client = as_user(SCIENCE)
    assert review(client, ariza_id).status_code == 200
    assert score(client, ariza_id, 1).status_code == 403
    assert score(as_user(ADMIN), ariza_id, 1).status_code == 403


def test_return_fix_and_resubmit(as_user, bands):
    ariza = submit(as_user(EMPLOYEE), without_subs(bands)).json()
    returned = review(as_user(SCIENCE), ariza["id"], "return", "DOI ko'rsatilmagan").json()
    assert returned["status"] == "returned"
    client = as_user(EMPLOYEE)
    form = {"title": "Tuzatilgan maqola", "employee_comment": "DOI qo'shildi", "remove_file_ids": [ariza["files"][0]["id"]]}
    assert client.post(f"{API}/arizalar/{ariza['id']}/resubmit", data=form).status_code == 400  # faylsiz
    fixed = client.post(
        f"{API}/arizalar/{ariza['id']}/resubmit", data=form, files=[("files", ("yangi.pdf", PDF + b"2", "application/pdf"))]
    )
    assert fixed.status_code == 200, fixed.text
    assert fixed.json()["status"] == "submitted" and [f["original_filename"] for f in fixed.json()["files"]] == ["yangi.pdf"]


def test_unlimited_uploads_but_scoring_closes_at_max(as_user, bands, staff):
    indicator = without_subs(bands)
    client = as_user(EMPLOYEE)
    ids = [submit(client, indicator, title=f"Ish {n}", content=PDF + str(n).encode()).json()["id"] for n in range(4)]
    client = as_user(SCIENCE)
    for ariza_id in ids:
        assert review(client, ariza_id).status_code == 200
    client = as_user(QUALITY)
    part = round(indicator.max_score * 0.6, 2)
    assert score(client, ids[0], indicator.max_score + 0.5).status_code == 400
    assert score(client, ids[0], part).json()["awarded_score"] == part
    # Ikkinchisi qolgan sig'imgacha qisqaradi
    second = score(client, ids[1], part).json()
    assert second["awarded_score"] == round(indicator.max_score - part, 2) and second["room"] == 0
    closed = score(client, ids[2], part)
    assert closed.status_code == 409
    # Yopilgan band hujjatlari navbatda va menyudagi sonda ko'rinmaydi, lekin alohida ro'yxatda turadi
    queue = f"{API}/arizalar?scope=score&status=verified"
    assert client.get(queue).json()["total"] == 0 and client.get(f"{API}/notifications/badges").json()["score"] == 0
    assert {a["id"] for a in client.get(f"{queue}&closed=true").json()["items"]} == set(ids[2:])
    # Akt bilan ball bekor bo'lsa, band ochiladi va hammasi navbatga qaytadi
    act = client.post(f"{API}/acts", json={"ariza_id": ids[0], "reason": "Ball xato qo'yilgan ekan"}).json()
    assert as_user(ADMIN).post(f"{API}/acts/{act['id']}/decide", json={"approve": True, "comment": "Asosli"}).status_code == 200
    assert {a["id"] for a in as_user(QUALITY).get(queue).json()["items"]} == {ids[0], *ids[2:]}
    # Baholash yopilgan bo'lsa ham yuklash cheklanmaydi
    assert submit(as_user(EMPLOYEE), indicator, title="Yana bittasi", content=PDF + b"x").status_code == 201


def test_hints_share_one_upload_and_indicator_cap(as_user, bands, db_session, staff):
    """a/b/c/d - faqat tavsiya: hujjat bandning o'ziga yuklanadi, jami ball band chegarasidan oshmaydi."""
    indicator = next(i for i, _ in bands if i.key == "publications")
    assert indicator.hints and not dict(bands)[indicator]
    client = as_user(EMPLOYEE)
    ids = [submit(client, indicator, title=f"Maqola {n}", content=PDF + bytes([n])).json()["id"] for n in range(5)]
    client = as_user(SCIENCE)
    for ariza_id in ids:
        review(client, ariza_id)
    client = as_user(QUALITY)
    total = 0.0
    for ariza_id in ids:
        response = score(client, ariza_id, 4)
        if response.status_code == 200:
            total += response.json()["awarded_score"]
    assert round(total, 2) == indicator.max_score


def test_points_split_between_authors(as_user, bands):
    indicator = next(i for i, subs in bands if i.split_by_authors)
    subs = next(s for i, s in bands if i is indicator)
    sub = subs[0] if subs else None
    ariza_id = submit(as_user(EMPLOYEE), indicator, sub, authors=2, co_authors="A. Aliyev").json()["id"]
    review(as_user(SCIENCE), ariza_id)
    full = sub.max_score if sub else indicator.max_score
    result = score(as_user(QUALITY), ariza_id, full).json()
    assert result["raw_score"] == full and result["awarded_score"] == user_share(full, 2, indicator, sub) <= full / 2
    single = next((i, s) for i, s in bands if not i.split_by_authors)
    assert submit(as_user(EMPLOYEE), single[0], single[1][0] if single[1] else None, authors=3).status_code == 400


def test_per_author_cap():
    indicator = KpiIndicator(split_by_authors=True, max_score=20)
    sub = KpiIndicatorSubItem(max_score=10, per_author_cap=3)
    assert user_share(10, 2, indicator, sub) == 3
    assert user_share(10, 5, indicator, sub) == 2
    assert user_share(10, 1, indicator, sub) == 10


def test_reviewer_cannot_check_own_work(as_user, bands, staff, seed_kpi_template, db_session):
    """Mas'ulning o'zi ham dars beradi: o'z arizasini boshqa mas'ul ko'radi."""
    reviewer = db_session.get(User, staff["science"].id)
    reviewer.is_teacher, reviewer.kpi_track, reviewer.kpi_template_id = True, "titled", seed_kpi_template["template"].id
    db_session.commit()
    client = as_user(SCIENCE)
    ariza_id = submit(client, without_subs(bands)).json()["id"]
    assert review(client, ariza_id).status_code == 403
    assert client.get(f"{API}/arizalar?scope=review").json()["total"] == 0


def test_withdraw_only_before_review(as_user, bands):
    client = as_user(EMPLOYEE)
    first, second = (submit(client, without_subs(bands), content=PDF + n).json()["id"] for n in (b"1", b"2"))
    assert client.delete(f"{API}/arizalar/{first}").status_code == 204
    review(as_user(SCIENCE), second)
    assert as_user(EMPLOYEE).delete(f"{API}/arizalar/{second}").status_code == 409


def test_act_undoes_score_only_with_admin_approval(as_user, bands, staff):
    ariza_id = submit(as_user(EMPLOYEE), without_subs(bands)).json()["id"]
    review(as_user(SCIENCE), ariza_id)
    client = as_user(QUALITY)
    score(client, ariza_id, 1)
    assert score(client, ariza_id, 2).status_code == 409  # to'g'ridan-to'g'ri qayta baholab bo'lmaydi
    assert client.post(f"{API}/acts", json={"ariza_id": ariza_id, "reason": "qisqa"}).status_code == 422
    act = client.post(f"{API}/acts", json={"ariza_id": ariza_id, "reason": "Ball adashib kiritilgan edi"})
    assert act.status_code == 201, act.text
    act = act.json()
    assert act["number"].startswith("AKT-") and act["snapshot"]["awarded_score"] == 1
    assert client.get(f"{API}/acts/{act['id']}").json()["number"] == act["number"]
    assert as_user("other@test.com").get(f"{API}/acts/{act['id']}").status_code == 404
    client = as_user(QUALITY)
    assert client.post(f"{API}/acts", json={"ariza_id": ariza_id, "reason": "Yana bitta akt tuzish"}).status_code == 409
    decision = {"approve": True, "comment": "Asosli"}
    assert client.post(f"{API}/acts/{act['id']}/decide", json=decision).status_code == 403

    client = as_user(ADMIN)
    assert client.get(f"{API}/notifications/badges").json()["acts"] == 1
    assert client.post(f"{API}/acts/{act['id']}/decide", json=decision).json()["status"] == "approved"
    assert client.post(f"{API}/acts/{act['id']}/decide", json=decision).status_code == 409
    client = as_user(QUALITY)
    reopened = client.get(f"{API}/arizalar/{ariza_id}").json()
    assert reopened["status"] == "verified" and reopened["awarded_score"] is None
    assert score(client, ariza_id, 2).json()["awarded_score"] == 2
    assert [e["action"] for e in client.get(f"{API}/arizalar/{ariza_id}").json()["events"]][-4:] == [
        "scored", "act_requested", "act_approved", "scored",
    ]


def test_act_on_review_and_rejected_act(as_user, bands, staff):
    ariza_id = submit(as_user(EMPLOYEE), without_subs(bands)).json()["id"]
    client = as_user(SCIENCE)
    review(client, ariza_id)
    act = client.post(f"{API}/acts", json={"ariza_id": ariza_id, "reason": "Xato o'tkazib yuborildi"}).json()
    assert score(as_user(QUALITY), ariza_id, 1).status_code == 409  # akt kutilayotganda baholanmaydi
    client = as_user(ADMIN)
    assert client.post(f"{API}/acts/{act['id']}/decide", json={"approve": False, "comment": "Asossiz"}).json()["status"] == "rejected"
    assert score(as_user(QUALITY), ariza_id, 1).status_code == 200


def test_teacher_may_appeal_but_stranger_may_not(as_user, bands, staff):
    ariza_id = submit(as_user(EMPLOYEE), without_subs(bands)).json()["id"]
    review(as_user(SCIENCE), ariza_id)
    score(as_user(QUALITY), ariza_id, 1)
    body = {"ariza_id": ariza_id, "reason": "Ball Nizomdagidan kam qo'yilgan"}
    assert as_user("other@test.com").post(f"{API}/acts", json=body).status_code == 403
    assert as_user(EMPLOYEE).post(f"{API}/acts", json=body).status_code == 201


def test_recommendation_window_and_limits(as_user, staff, db_session):
    uid = staff["employee"].id
    body = {"user_ids": [uid], "score": 2, "comment": "Yaxshi ishladi"}
    if not as_user("rector@test.com").get(f"{API}/recommendations").json()["is_open"]:
        assert as_user("rector@test.com").post(f"{API}/recommendations", json=body).status_code == 409
    open_window(db_session)
    client = as_user("rector@test.com")
    assert client.post(f"{API}/recommendations", json={**body, "score": 2.6}).status_code == 422
    assert client.post(f"{API}/recommendations", json=body).status_code == 200
    assert client.post(f"{API}/recommendations", json=body).status_code == 409  # o'zgartirish faqat akt bilan
    second = as_user("prorektor@test.com").post(f"{API}/recommendations", json={**body, "score": 2.5})
    assert second.status_code == 200
    assert as_user(QUALITY).post(f"{API}/recommendations", json=body).status_code == 403
    sheet = as_user(EMPLOYEE).get(f"{API}/dashboard/my-kpi").json()
    assert sheet["total_score"] == 4.5

    client = as_user("rector@test.com")
    rec_id = next(r for r in client.get(f"{API}/recommendations").json()["rows"] if r["user_id"] == uid)["recommendation_id"]
    act = client.post(f"{API}/acts", json={"recommendation_id": rec_id, "reason": "Boshqa o'qituvchi bilan adashtirdim"}).json()
    as_user(ADMIN).post(f"{API}/acts/{act['id']}/decide", json={"approve": True, "comment": "Ruxsat"})
    assert as_user(EMPLOYEE).get(f"{API}/dashboard/my-kpi").json()["total_score"] == 2.5


def test_approval_waits_for_year_end_and_open_documents(as_user, bands, staff, db_session):
    """Nizom 1.5: natija yil yakunida va hamma hujjat ko'rib bo'lingach tasdiqlanadi."""
    indicator = without_subs(bands)
    first = submit(as_user(EMPLOYEE), indicator, content=PDF + b"1").json()["id"]
    review(as_user(SCIENCE), first)
    score(as_user(QUALITY), first, 1)
    second = submit(as_user(EMPLOYEE), indicator, content=PDF + b"2").json()["id"]
    client = as_user(ADMIN)
    listing = f"{API}/kpi-results?user_id={staff['employee'].id}"
    result = client.get(listing).json()[0]
    assert result["unfinished"] == 1

    def approve():
        return as_user(ADMIN).patch(f"{API}/kpi-results/{result['id']}/approve", json={"comment": "Kengash qarori"})

    db_session.add(PeriodDeadline(period=current_academic_year(), ariza_deadline=date(2099, 1, 1), recommendation_from=date(2098, 1, 1)))
    db_session.commit()
    assert approve().status_code == 409
    db_session.scalar(select(PeriodDeadline)).recommendation_from = date(2000, 1, 1)
    db_session.commit()
    assert approve().status_code == 409
    review(as_user(SCIENCE), second, decision="return", comment="Dalil yetarli emas")
    assert as_user(ADMIN).get(listing).json()[0]["unfinished"] == 0
    # Rektor va prorektor hali tavsiya bali qo'ymagan: natija ularsiz tasdiqlanmaydi.
    assert as_user(ADMIN).get(listing).json()[0]["missing_leaders"] == ["rector", "prorektor_oquv"]
    assert approve().status_code == 409
    give = {"user_ids": [staff["employee"].id], "score": 1, "comment": "Faol ishlagan"}
    db_session.scalar(select(PeriodDeadline)).recommendation_until = date(2099, 1, 1)
    db_session.commit()
    assert as_user("rector@test.com").get(f"{API}/notifications/badges").json()["recommend"] > 0
    for leader in ("rector@test.com", "prorektor@test.com"):
        assert as_user(leader).post(f"{API}/recommendations", json=give).status_code == 200
    assert approve().status_code == 200


def test_approved_result_is_frozen(as_user, bands, staff, db_session):
    open_window(db_session)
    indicator = without_subs(bands)
    ids = [submit(as_user(EMPLOYEE), indicator, content=PDF + n).json()["id"] for n in (b"1", b"2")]
    review(as_user(SCIENCE), ids[0])
    score(as_user(QUALITY), ids[0], 1)
    client = as_user(ADMIN)
    result = client.get(f"{API}/kpi-results?user_id={staff['employee'].id}").json()[0]
    assert client.patch(f"{API}/kpi-results/{result['id']}/approve", json={}).status_code == 422
    review(as_user(SCIENCE), ids[1], decision="return", comment="Dalil yetarli emas")
    # Tavsiya davri o'tgan: ball qo'yilmagan bo'lsa ham natija tasdiqlanadi.
    db_session.scalar(select(PeriodDeadline)).recommendation_until = date(2001, 1, 1)
    db_session.commit()
    assert as_user(ADMIN).patch(f"{API}/kpi-results/{result['id']}/approve", json={"comment": "Kengash qarori"}).status_code == 200
    assert submit(as_user(EMPLOYEE), indicator, content=PDF + b"2b").status_code == 409
    assert submit(as_user(EMPLOYEE), indicator, content=PDF + b"3").status_code == 409
    sheet = as_user("rector@test.com").get(f"{API}/recommendations").json()["rows"]
    assert next(row for row in sheet if row["user_id"] == staff["employee"].id)["is_final"]


@pytest.mark.parametrize("name,content,code", [
    ("virus.exe", b"MZ", 400), ("rasm.svg", b"<svg onload=alert(1)>", 400), ("soxta.pdf", b"<html>", 400),
    ("bosh.pdf", b"", 400), ("../../etc/passwd.pdf", PDF, 201),
])
def test_upload_rules(as_user, bands, name, content, code, tmp_path):
    response = submit(as_user(EMPLOYEE), without_subs(bands), name=name, content=content)
    assert response.status_code == code
    if code == 201:
        stored = response.json()["files"][0]
        assert stored["original_filename"] == "passwd.pdf"
        assert all(p.parent.parent == tmp_path / "arizalar" for p in (tmp_path / "arizalar").rglob("*.pdf"))


def test_file_access_and_headers(as_user, bands, staff):
    ariza = submit(as_user(EMPLOYEE), without_subs(bands)).json()
    url = f"{API}/arizalar/{ariza['id']}/files/{ariza['files'][0]['id']}"
    assert as_user("other@test.com").get(url).status_code == 404
    response = as_user(SCIENCE).get(url)
    assert response.content == PDF and response.headers["content-disposition"].startswith("attachment")
    inline = as_user(SCIENCE).get(url + "?inline=true")
    assert inline.headers["content-disposition"].startswith("inline")
    assert inline.headers["x-frame-options"] == "SAMEORIGIN"


def test_duplicate_file_is_flagged_for_reviewer(as_user, bands):
    client = as_user(EMPLOYEE)
    first, second = (submit(client, without_subs(bands), title=t).json() for t in ("Birinchi", "Ikkinchi"))
    assert second["duplicates"] == []
    seen = as_user(SCIENCE).get(f"{API}/arizalar/{second['id']}").json()
    assert [d["ariza_id"] for d in seen["duplicates"]] == [first["id"]] and seen["duplicates"][0]["same_user"]


def test_cannot_submit_to_other_track_or_leadership(as_user, staff, seed_kpi_template, db_session):
    def first(template, code):
        return db_session.scalar(
            select(KpiIndicator).join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
            .where(KpiCategory.kpi_template_id == template.id, KpiCategory.code == code)
        )
    client = as_user(EMPLOYEE)
    assert submit(client, first(seed_kpi_template["untitled"], "science")).status_code == 404
    assert submit(client, first(seed_kpi_template["template"], "leadership")).status_code == 404
    assert submit(as_user("other@test.com"), first(seed_kpi_template["template"], "science")).status_code == 403


def test_responsibles_api(as_user, staff):
    client = as_user(ADMIN)
    result = client.put(f"{API}/responsibles/social", json={"user_ids": [staff["manager"].id]})
    assert result.status_code == 200
    assert [u["id"] for u in next(r for r in result.json() if r["category_code"] == "social")["users"]] == [staff["manager"].id]
    assert client.put(f"{API}/responsibles/social", json={"user_ids": [staff["quality"].id]}).status_code == 400
    assert client.put(f"{API}/responsibles/leadership", json={"user_ids": []}).status_code == 404
    assert as_user("manager@test.com").get(f"{API}/auth/me").json()["capabilities"]["review_categories"] == ["social"]
    assert as_user(EMPLOYEE).put(f"{API}/responsibles/social", json={"user_ids": []}).status_code == 403


def test_responsible_who_left_or_became_scorer(as_user, staff, db_session):
    client = as_user("superadmin@test.com")
    url, manager = f"{API}/responsibles/social", staff["manager"]
    people = lambda rows: next(r for r in rows if r["category_code"] == "social")["users"]  # noqa: E731
    assert client.put(url, json={"user_ids": [staff["admin"].id]}).status_code == 400
    assert people(client.put(url, json={"user_ids": [manager.id]}).json())
    client.patch(f"{API}/users/{manager.id}", json={"is_active": False})
    assert people(client.get(f"{API}/responsibles").json()) == []
    client.patch(f"{API}/users/{manager.id}", json={"is_active": True})
    assert people(client.get(f"{API}/responsibles").json())
    client.patch(f"{API}/users/{manager.id}", json={"role": "quality_control"})
    assert people(client.get(f"{API}/responsibles").json()) == []


def test_overview(as_user, bands):
    submit(as_user(EMPLOYEE), without_subs(bands))
    data = as_user("rector@test.com").get(f"{API}/dashboard/overview").json()
    assert next(r for r in data["pipeline"] if r["category_code"] == "science")["submitted"] == 1
    assert data["unassigned_categories"] == ["international", "social"]
    assert as_user(EMPLOYEE).get(f"{API}/dashboard/overview").status_code == 403


def test_ariza_period_is_frozen(db_session, as_user, bands):
    submit(as_user(EMPLOYEE), without_subs(bands))
    assert db_session.scalar(select(Ariza.period)) == current_academic_year()


def test_content_takes_one_upload_and_lists_hints(as_user, staff, seed_kpi_template, db_session):
    """1-band: a/b/c/d faqat tavsiya; hujjat bandga bitta umumiy yuklanadi va 5 ball chegarasida baholanadi."""
    content = db_session.scalar(
        select(KpiIndicator).join(KpiCategory, KpiCategory.id == KpiIndicator.kpi_category_id)
        .where(KpiCategory.kpi_template_id == seed_kpi_template["template"].id, KpiIndicator.key == "content")
    )
    assert db_session.scalars(select(KpiIndicatorSubItem).where(KpiIndicatorSubItem.kpi_indicator_id == content.id)).all() == []
    assert [h[:2] for h in content.hints] == ["a)", "b)", "c)", "d)"] and "Videodarslar" in content.hints[1]

    client = as_user(EMPLOYEE)
    shown = next(i for c in client.get(f"{API}/dashboard/my-kpi").json()["categories"] for i in c["indicators"] if i["id"] == content.id)
    assert shown["sub_items"] == [] and shown["hints"] == content.hints

    ariza = submit(client, content, title="Videodars: Oliy matematika", name="havola.pdf")
    assert ariza.status_code == 201, ariza.text
    assert review(as_user(METHODICAL), ariza.json()["id"]).json()["status"] == "verified"
    assert score(as_user(QUALITY), ariza.json()["id"], 5).json()["awarded_score"] == 5
    # Band to'ldi: boshqa tavsiya bo'yicha ham ortiqcha ball berilmaydi
    second = submit(as_user(EMPLOYEE), content, title="Taqdimotlar")
    review(as_user(METHODICAL), second.json()["id"])
    assert score(as_user(QUALITY), second.json()["id"], 1).status_code in (400, 409)
