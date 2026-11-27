from celery import Celery
from celery.signals import after_setup_logger

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()

celery_app = Celery(
    "autoops",
    broker=settings.redis_url or "memory://",
    backend=settings.redis_url or "cache+memory://",
    include=["app.worker.tasks", "app.worker.pipeline_tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    task_time_limit=1800,
    task_soft_time_limit=1700,
    result_expires=86400,
    broker_connection_retry_on_startup=True,
    task_always_eager=settings.environment == "test",
)


@after_setup_logger.connect
def _setup_logging(**_kwargs) -> None:
    configure_logging(settings.log_level, service="autoops-worker")
