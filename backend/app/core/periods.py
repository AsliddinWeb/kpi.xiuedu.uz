from datetime import date

ACADEMIC_YEAR_START_MONTH = 9


def current_academic_year(today: date | None = None) -> str:
    """O'quv yili 1-sentabrda boshlanadi: 2026-12-14 -> "2026-2027"."""
    today = today or date.today()
    start = today.year if today.month >= ACADEMIC_YEAR_START_MONTH else today.year - 1
    return f"{start}-{start + 1}"


def academic_year_start(period: str) -> int:
    return int(period.split("-")[0])


def plan_report_opens(period: str) -> date:
    """Ish rejaning yillik hisoboti va 2-semestr xulosasi o'quv yili yakunida: 1-maydan."""
    return date(academic_year_start(period) + 1, 5, 1)


def review_opens(period: str, semester: int) -> date:
    """Semestr xulosasi semestr oxirida yoziladi: birinchisi 1-dekabrdan, ikkinchisi yillik hisobot bilan birga."""
    return date(academic_year_start(period), 12, 1) if semester == 1 else plan_report_opens(period)


def default_recommendation_window(period: str) -> tuple[date, date]:
    """Rahbariyat tavsiyasi yil yakunida qo'yiladi: 1-maydan o'quv yili oxirigacha."""
    end_year = academic_year_start(period) + 1
    return date(end_year, 5, 1), date(end_year, 8, 31)
