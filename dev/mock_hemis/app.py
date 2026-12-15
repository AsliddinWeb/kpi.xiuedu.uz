"""Lokal sinov uchun soxta HEMIS (OAuth + REST). Faqat ishlab chiqishda: docs/HEMIS_OAUTH.md.

http://mock-hemis.localhost:6190 - xodim lavozimi, darajasi va fanlarini o'zgartirish sahifasi.
Keyingi HEMIS orqali kirishda o'zgarish KPI tizimida avtomatik ko'rinishi kerak.
"""

import html
import io
import re
import secrets

from fastapi import FastAPI, Form, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from PIL import Image, ImageDraw

from people import GROUPS, PEOPLE

app = FastAPI()
REST_TOKEN = "mock-token"
CODES: dict[str, str] = {}

POSITIONS = [
    "Stajyor-o'qituvchi", "Assistent", "O'qituvchi", "Katta o'qituvchi", "Dotsent", "Professor", "Kafedra mudiri",
    "Rektor", "Birinchi prorektor", "O'quv ishlari bo'yicha prorektor", "Xalqaro hamkorlik bo'yicha prorektor", "Prorektor",
    "Bo'lim boshlig'i", "Bosh mutaxassis", "Bosh hisobchi",
]
DEGREES = ["Darajasiz", "Falsafa doktori (PhD)", "Fan doktori (DSc)"]
RANKS = ["Unvonsiz", "Dotsent", "Professor"]


def options(values, current):
    return "".join(f"<option{' selected' if v == current else ''}>{html.escape(v)}</option>" for v in values)


PAGE = """<!doctype html><meta charset=utf-8><title>Soxta HEMIS</title>
<style>body{{font:15px system-ui;max-width:980px;margin:40px auto;padding:0 16px}}form,li{{margin:10px 0}}
input,select,button{{font:inherit;padding:5px}}
h2{{font-size:17px;margin:28px 0 8px}}ul{{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:10px;padding:0;list-style:none}}
li{{margin:0;padding:12px 14px;border:1px solid #ddd;border-radius:10px;font-size:13px;color:#555}}li a{{font-size:15px;font-weight:600}}
input[name=subjects]{{width:340px}}</style><h1>Soxta HEMIS</h1>{body}"""


@app.get("/", response_class=HTMLResponse)
def index():
    rows = "".join(
        f"<form method=post action='/people/{p['number']}'><b>{html.escape(p['name'])}</b> ({p['number']})<br>"
        f"<select name=position>{options(POSITIONS, p['jobs'][0])}</select> "
        f"<select name=degree>{options(DEGREES, p['degree'])}</select> <select name=rank>{options(RANKS, p['rank'])}</select> "
        f"<input name=subjects value=\"{html.escape(', '.join(p['subjects']))}\"> <button>Saqlash</button></form>"
        for p in PEOPLE.values() if p["jobs"]
    )
    return PAGE.format(body=rows)


@app.post("/people/{number}")
def update(number: str, position: str = Form(), degree: str = Form(), rank: str = Form(), subjects: str = Form("")):
    p = PEOPLE[number]
    p["jobs"][0], p["degree"], p["rank"] = position, degree, rank
    p["subjects"] = [s.strip() for s in subjects.split(",") if s.strip()]
    return RedirectResponse("/", status_code=303)


@app.get("/oauth/authorize", response_class=HTMLResponse)
def authorize(redirect_uri: str, state: str):
    body = "<p>Kim sifatida kirasiz?</p>"
    for group, people in GROUPS.items():
        items = ""
        for p in people:
            code = secrets.token_urlsafe(16)
            CODES[code] = p["number"]
            link = f"{html.escape(redirect_uri)}?code={code}&state={html.escape(state)}"
            items += (
                f"<li><a href='{link}'>{html.escape(p['name'])}</a><br>"
                f"{html.escape(', '.join(p['jobs']))}, {html.escape(p['department'][1])}"
            )
        body += f"<h2>{html.escape(group)}</h2><ul>{items}</ul>"
    body += (
        "<h2>Administrator va bosh administrator</h2><p>HEMIS orqali kirmaydi: "
        "<a href='http://localhost:6100/login/admin'>KPI tizimidagi administrator kirishi</a></p>"
        f"<p><a href='{html.escape(redirect_uri)}?error=access_denied'>Kirishni rad etish</a></p>"
    )
    return PAGE.format(body=body)


@app.post("/oauth/access-token")
def token(code: str = Form()):
    number = CODES.pop(code, None)  # kod bir martalik
    if number is None:
        raise HTTPException(400, "invalid_grant")
    return {"access_token": f"user-{number}", "token_type": "Bearer"}


@app.get("/oauth/api/user")
def profile(authorization: str = Header()):
    p = PEOPLE[authorization.removeprefix("Bearer user-")]
    surname, *rest = p["name"].split()
    return {
        "uuid": f"mock-uuid-{p['number']}", "id": int(p["number"]), "employee_id_number": p["number"], "type": p["kind"],
        "name": p["name"], "login": p["number"], "email": p["email"], "surname": surname, "firstname": rest[0],
        "roles": [{"code": "teacher", "name": "O'qituvchi"}], "university_id": 1, "birth_date": "1990-01-01",
    }


def rest(items):
    return {"success": True, "error": None, "data": {
        "items": items, "pagination": {"totalCount": len(items), "pageSize": 200, "pageCount": 1, "page": 1}}}


def check(authorization):
    if authorization != f"Bearer {REST_TOKEN}":
        raise HTTPException(401)


TEACHING = re.compile(r"assistent|stajyor|o'qituvchi|dotsent|professor|kafedra mudiri", re.I)
COLORS = ["#5b5bd6", "#1f9d6b", "#d6408f", "#c77d12", "#2f80c2", "#8e4ec6"]


def image_url(number: str) -> str | None:
    """Haqiqiy HEMIS'dagidek turlicha: to'liq http manzil, nisbiy yo'l yoki rasm yo'q."""
    tail = int(number) % 3
    if tail == 0:
        return None
    path = f"/static/crop/320__90_{number}.jpg"
    return f"http://mock-hemis.localhost:6190{path}" if tail == 1 else path


@app.get("/static/crop/320__90_{number}.jpg")
def photo(number: str):
    p = PEOPLE.get(number)
    if p is None:
        raise HTTPException(404)
    image = Image.new("RGB", (480, 600), COLORS[int(number) % len(COLORS)])
    draw = ImageDraw.Draw(image)
    draw.ellipse((150, 120, 330, 300), fill="#f4e4d4")
    draw.rounded_rectangle((90, 330, 390, 640), radius=120, fill="#f4e4d4")
    out = io.BytesIO()
    image.save(out, "JPEG")
    return Response(out.getvalue(), media_type="image/jpeg")


@app.get("/rest/v1/data/employee-list")
def employees(search: str = "", type: str = "all", authorization: str = Header("")):
    check(authorization)
    rows = []
    for p in PEOPLE.values():
        if search not in p["number"]:
            continue
        for n, job in enumerate(p["jobs"]):
            kind = "teacher" if TEACHING.search(job) else "employee"
            if type not in ("all", kind):
                continue
            department_id, department = p["department"] if n == 0 else (
                (702, "Axborot texnologiyalari kafedrasi") if p["number"] == "4004" else (703, "Oliy matematika kafedrasi")
            )
            picture = image_url(p["number"])
            rows.append({
                "id": int(p["number"]) + 50000, "meta_id": int(p["number"]) * 10 + n, "employee_id_number": int(p["number"]),
                # Haqiqiy HEMIS kabi: asl fayl (image_full) 404, kesilgan nusxa (image) ishlaydi
                "full_name": p["name"], "image": picture,
                "image_full": picture and picture.replace(f"/static/crop/320__90_{p['number']}", f"/static/uploads/pi/{p['number']}"),
                "employeeType": {"code": "12" if kind == "teacher" else "11", "name": "O'qituvchi" if kind == "teacher" else "Xodim"},
                "department": {"id": department_id, "name": department, "parent": None,
                               "structureType": {"code": "12" if "kafedra" in department else "13",
                                                 "name": "Kafedra" if "kafedra" in department else "Bo'lim"}},
                "academicDegree": {"code": "1", "name": p["degree"]}, "academicRank": {"code": "1", "name": p["rank"]},
                "staffPosition": {"code": "1", "name": job}, "employeeStatus": {"code": "11", "name": "Ishlamoqda"},
                "employmentForm": {"code": "11", "name": "Asosiy ish joyi" if n == 0 else "O'rindoshlik (ichki)"},
                "employmentStaff": {"code": "11", "name": "1.0 stavka" if n == 0 else "0.5 stavka"}, "active": True,
            })
    return rest(rows)


@app.get("/rest/v1/data/teacher-workload")
def workload(employee: int = Query(alias="_employee"), authorization: str = Header("")):
    check(authorization)
    p = PEOPLE.get(str(employee - 50000))
    return rest([
        {"employee": {"id": employee, "full_name": p["name"]}, "department": {"name": p["department"][1]},
         "subject": {"name": name}, "educationType": {"code": "11", "name": "Bakalavr"}, "total_hours": 46 - i * 14}
        for i, name in enumerate(p["subjects"] if p else [])
    ])


@app.get("/rest/v1/data/employee-subject-list")
def subjects(employee: int = Query(alias="_employee"), authorization: str = Header("")):
    check(authorization)
    p = PEOPLE.get(str(employee - 50000))
    return rest([
        {"subject": {"id": 900 + abs(hash(name)) % 10000, "name": name, "code": f"F-{i + 1}"},
         "semester": {"code": "11", "name": f"{i % 2 + 1}-semestr"}, "trainingType": {"code": kind, "name": kind},
         "group": {"id": i, "name": f"21-{i + 1:02d}"}, "educationYear": {"code": "2026", "name": "2026-2027"}}
        for i, name in enumerate(p["subjects"] if p else []) for kind in ("Ma'ruza", "Amaliy")
    ])
