from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "standup_agent",
    broker=settings.resolved_celery_broker,
    backend=settings.resolved_celery_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

celery_app.conf.beat_schedule = {
    "ingest-all-teams-hourly": {
        "task": "app.workers.tasks.ingest_all_teams",
        "schedule": crontab(minute=15),
    },
    "daily-standups-utc-morning": {
        "task": "app.workers.tasks.generate_scheduled_standups",
        "schedule": crontab(hour=7, minute=0),
    },
}
