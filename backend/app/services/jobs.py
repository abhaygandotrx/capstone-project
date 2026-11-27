"""Dispatch long-running work to Celery and track it in the background_jobs table."""

import logging

from celery import Task
from kombu.exceptions import OperationalError
from sqlalchemy.orm import Session

from app.models import BackgroundJob, User
from app.models.enums import JobStatus

logger = logging.getLogger(__name__)


class QueueUnavailableError(RuntimeError):
    pass


def enqueue(
    db: Session,
    task: Task,
    job_type: str,
    *,
    user: User | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    payload: dict | None = None,
    task_kwargs: dict | None = None,
) -> BackgroundJob:
    job = BackgroundJob(
        type=job_type,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=payload or {},
        created_by_id=user.id if user else None,
    )
    db.add(job)
    db.commit()  # the worker must be able to see the row before it starts
    try:
        result = task.apply_async(kwargs={"job_id": str(job.id), **(task_kwargs or {})})
    except OperationalError as exc:
        job.status, job.error = JobStatus.FAILED, "Task queue (Redis) unavailable"
        db.commit()
        logger.error("could not enqueue job", extra={"job_type": job_type, "error_type": type(exc).__name__})
        raise QueueUnavailableError("Task queue unavailable") from exc
    db.refresh(job)
    if job.celery_task_id is None:
        job.celery_task_id = result.id
        db.commit()
    return job
