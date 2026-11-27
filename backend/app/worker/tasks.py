"""Background tasks. Each task updates its BackgroundJob row so the API can report progress."""

import logging
import uuid
from collections.abc import Callable
from typing import Any

from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import BackgroundJob
from app.models.enums import JobStatus
from app.monitoring.metrics import BACKGROUND_TASKS
from app.services import integrations
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)


def run_tracked(job_id: str, fn: Callable[[BackgroundJob], dict[str, Any]]) -> dict[str, Any]:
    """Wrap a unit of work with job-status bookkeeping, metrics and error capture."""
    with SessionLocal() as db:
        job = db.get(BackgroundJob, uuid.UUID(job_id))
        if job is None:
            raise ValueError(f"Background job {job_id} not found")
        job.status, job.started_at = JobStatus.RUNNING, utcnow()
        db.commit()
        try:
            result = fn(job)
            job.status, job.result, job.progress = JobStatus.SUCCEEDED, result, 100
            BACKGROUND_TASKS.labels(job.type, "succeeded").inc()
            return result
        except Exception as exc:
            job.status, job.error = JobStatus.FAILED, f"{type(exc).__name__}: {exc}"
            BACKGROUND_TASKS.labels(job.type, "failed").inc()
            logger.exception("background job failed", extra={"job_id": job_id, "job_type": job.type})
            raise
        finally:
            job.finished_at = utcnow()
            db.commit()


@celery_app.task(name="system.check_integrations")
def check_integrations(job_id: str) -> dict[str, Any]:
    def work(_: BackgroundJob) -> dict[str, Any]:
        return {"integrations": [s.model_dump(mode="json") for s in integrations.check_all(force=True)]}

    return run_tracked(job_id, work)
