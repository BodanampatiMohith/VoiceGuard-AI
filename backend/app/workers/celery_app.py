from celery import Celery
from app.config import settings

celery_app = Celery(
    "voiceguard",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_routes={
        "app.workers.tasks.process_audit": {"queue": "audits"},
        "app.workers.tasks.generate_alerts": {"queue": "alerts"},
    },
    task_soft_time_limit=120,
    task_time_limit=180,
    worker_max_tasks_per_child=100,
    broker_connection_retry_on_startup=True,
)
