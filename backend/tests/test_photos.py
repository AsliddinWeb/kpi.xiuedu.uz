"""Xodim rasmi: HEMIS'dan server o'zi oladi, tekshiradi va tizim ichidan beradi."""

import io

import pytest
from PIL import Image

from app.models.user_photo import UserPhoto
from app.services import hemis_rest, photos
from tests.test_hemis_sync import row

API = "/api/v1"


def picture(fmt="PNG", size=(400, 500)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "#3366cc").save(out, fmt)
    return out.getvalue()


@pytest.fixture()
def served(monkeypatch):
    calls = []

    def fake(url, timeout):
        calls.append(url)
        return picture()

    monkeypatch.setattr(photos, "_download", fake)
    return calls


@pytest.mark.parametrize("raw,expected", [
    ("/static/crop/1.jpg", "https://student.xiuedu.uz/static/crop/1.jpg"),  # nisbiy yo'l HEMIS'ga ulanadi
    ("http://hemis.xiuedu.uz/static/crop/1.jpg", "http://hemis.xiuedu.uz/static/crop/1.jpg"),
    ("https://cdn.xiuedu.uz/a.jpg", "https://cdn.xiuedu.uz/a.jpg"),
    ("https://evil.example/a.jpg", None),  # begona domendan olinmaydi
    ("http://169.254.169.254/latest", None),
    ("file:///etc/passwd", None),
    ("data:image/png;base64,AAAA", None),
    ("", None),
    (None, None),
])
def test_only_hemis_addresses_are_fetched(raw, expected):
    assert photos.resolve(raw) == expected


def test_normalize_makes_small_square_jpeg_without_metadata():
    out = Image.open(io.BytesIO(photos.normalize(picture("PNG", (900, 1200)))))
    assert out.format == "JPEG" and out.size == (photos.SIZE, photos.SIZE) and "exif" not in out.info


@pytest.mark.parametrize("raw", [b"<html>not an image</html>", b"%PDF-1.4", b""])
def test_non_images_are_rejected(raw):
    with pytest.raises(photos.PhotoError):
        photos.normalize(raw)


def test_photo_is_stored_once_and_served_to_signed_in_users(client, as_user, db_session, seed_users, served):
    user = seed_users["employee"]
    assert photos.refresh_photo(db_session, user, ["/static/crop/7.jpg"]) is True
    db_session.commit()
    assert user.photo_url == f"/api/v1/users/{user.id}/photo?v={user.photo_version}"
    # manzil o'zgarmasa qayta yuklanmaydi
    assert photos.refresh_photo(db_session, user, ["/static/crop/7.jpg"]) is False and len(served) == 1

    client.cookies.clear()
    assert client.get(f"{API}/users/{user.id}/photo").status_code == 401
    api = as_user("manager@test.com")
    response = api.get(user.photo_url)
    assert response.status_code == 200 and response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"].startswith("private")
    assert api.get(user.photo_url, headers={"If-None-Match": response.headers["etag"]}).status_code == 304
    assert api.get(f"{API}/users/{seed_users['manager'].id}/photo").status_code == 404
    assert api.get(f"{API}/auth/me").json()["photo_url"] is None


def test_failed_download_keeps_previous_photo(db_session, seed_users, served, monkeypatch):
    user = seed_users["employee"]
    photos.refresh_photo(db_session, user, ["/a.jpg"])
    version = user.photo_version

    def broken(url, timeout):
        raise photos.PhotoError("HTTP 500")

    monkeypatch.setattr(photos, "_download", broken)
    assert photos.refresh_photo(db_session, user, ["/b.jpg"]) is False
    assert user.photo_version == version and db_session.get(UserPhoto, user.id).source_url.endswith("/a.jpg")


def test_sync_takes_teacher_row_and_downloads_its_photo(db_session, seed_users, monkeypatch, served):
    """Bir odam ham bo'lim boshlig'i (xodim), ham dotsent (o'qituvchi): profil o'qituvchilikdan olinadi,
    rol esa ikkala lavozimdan aniqlanadi."""
    user = seed_users["employee"]
    user.hemis_employee_id_number = "12345"
    staff = row("Bo'lim boshlig'i", department="Ilmiy ishlar bo'limi", meta_id=1, image_full=None, image=None)
    teaching = row("Dotsent", department="Pedagogika kafedrasi", form="O'rindoshlik (ichki)", meta_id=2,
                   degree="Falsafa doktori (PhD)", rank="Dotsent", image_full="/static/crop/12345.jpg")
    asked = []

    def fake(path, params, timeout):
        if path.endswith("employee-list"):
            asked.append(params["type"])
            return [teaching] if params["type"] == "teacher" else [staff]
        return []

    monkeypatch.setattr(hemis_rest, "_get_all", fake)
    hemis_rest.sync_user(db_session, user)
    db_session.commit()

    assert asked == ["teacher", "employee"]
    assert user.hemis_staff_position_name == "Dotsent" and user.hemis_department_name == "Pedagogika kafedrasi"
    assert user.academic_degree.value == "dotsent"
    assert {p["kind"] for p in user.hemis_positions} == {"teacher", "employee"}
    assert served == ["https://student.xiuedu.uz/static/crop/12345.jpg"] and user.photo_version


def test_crop_is_tried_before_missing_original(db_session, seed_users, monkeypatch):
    """Haqiqiy HEMIS: image_full (/static/uploads) 404, image (/static/crop 320px) ishlaydi."""
    user = seed_users["employee"]
    user.hemis_employee_id_number = "12345"
    user.hemis_picture_url = "https://hemis.xiuedu.uz/static/crop/2/4/120_120_90_1.jpg"
    tried = []

    def fake_download(url, timeout):
        tried.append(url)
        if "/uploads/" in url:
            raise photos.PhotoError("HTTP 404")
        return picture()

    teaching = row("Dotsent", image="https://hemis.xiuedu.uz/static/crop/2/4/320__90_1.jpg",
                   image_full="https://hemis.xiuedu.uz/static/uploads/pi/4/7/x.jpg")
    monkeypatch.setattr(photos, "_download", fake_download)
    monkeypatch.setattr(hemis_rest, "_get_all", lambda path, params, timeout: [teaching] if params.get("type") == "teacher" else [])
    hemis_rest.sync_user(db_session, user)
    assert tried == ["https://hemis.xiuedu.uz/static/crop/2/4/320__90_1.jpg"]
    assert user.photo_version and user.hemis_image_url.endswith("320__90_1.jpg")

    # kesilgan nusxa ham yo'qolsa: asl fayl, keyin profil rasmi sinaladi
    tried.clear()
    def only_profile_picture(url, timeout):
        tried.append(url)
        if "120_120" not in url:
            raise photos.PhotoError("HTTP 404")
        return picture()

    monkeypatch.setattr(photos, "_download", only_profile_picture)
    teaching["image"] = "https://hemis.xiuedu.uz/static/crop/2/4/320__90_2.jpg"
    hemis_rest.sync_user(db_session, user)
    assert [u.rsplit("/", 1)[1] for u in tried] == ["320__90_2.jpg", "x.jpg", "120_120_90_1.jpg"]

