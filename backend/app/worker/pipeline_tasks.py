"""Pipeline execution tasks. The pipeline runs in Jenkins; this worker starts it and tracks its progress."""

import logging
import uuid
from typing import Any

from app.core.config import get_settings
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import BackgroundJob, PipelineExecution
from app.models.enums import PipelineStatus
from app.worker.celery_app import celery_app
from app.worker.tasks import run_tracked

logger = logging.getLogger(__name__)


def _mark_error(pipeline_id: str, reason: str) -> None:
    with SessionLocal() as db:
        run = db.get(PipelineExecution, uuid.UUID(pipeline_id))
        if run is not None:
            run.status = PipelineStatus.ERROR
            run.failure_reason = reason
            run.finished_at = utcnow()
            db.commit()


class PipelineNotStartedError(RuntimeError):
    """The pipeline could not be executed. The job is marked failed; the run is marked ERROR."""


@celery_app.task(name="pipeline.start")
def start_pipeline(job_id: str, pipeline_id: str) -> dict[str, Any]:
    def work(_: BackgroundJob) -> dict[str, Any]:
        if not get_settings().jenkins_url:
            reason = "Jenkins is not configured (JENKINS_URL) — the pipeline cannot run"
            _mark_error(pipeline_id, reason)
            raise PipelineNotStartedError(reason)
        raise NotImplementedError("Jenkins execution is added in the CI/CD milestone")

    return run_tracked(job_id, work)
