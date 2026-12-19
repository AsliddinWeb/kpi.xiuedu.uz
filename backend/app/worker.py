from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery("kpi_platform", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Tashkent",
    beat_schedule={
        # Kirmagan o'qituvchilarning ham lavozimi, darajasi va fanlari har kuni yangilanadi.
        "hemis-daily-sync": {"task": "hemis.sync_all", "schedule": crontab(hour=3, minute=0)},
        # 1-sentabrda yangi o'quv yili jadvallari o'zi yaratiladi va biriktiriladi.
        "nizom-templates": {"task": "nizom.refresh_assignments", "schedule": crontab(hour=0, minute=10)},
        "purge-sessions": {"task": "auth.purge_sessions", "schedule": crontab(hour=4, minute=0)},
    },
)

import app.tasks.maintenance  # noqa: E402,F401  registers tasks with celery_app
import app.tasks.payroll_export  # noqa: E402,F401
import app.tasks.council_report  # noqa: E402,F401
