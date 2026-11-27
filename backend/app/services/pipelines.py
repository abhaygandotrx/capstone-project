"""Pipeline run creation and dispatch. Execution itself happens in Jenkins (see worker/pipeline_tasks.py)."""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Application, Environment, PipelineExecution, User
from app.models.enums import PipelineStatus, PipelineTrigger
from app.services import jobs

logger = logging.getLogger(__name__)

# Ordered stage catalogue, mirrored by infrastructure/jenkins/Jenkinsfile stage names.
PIPELINE_STAGES = [
    "Checkout",
    "Install dependencies",
    "Lint",
    "Unit tests",
    "Integration tests",
    "Code quality",
    "Security scan",
    "Dependency scan",
    "Docker build",
    "Image scan",
    "Push image",
    "Deploy",
    "Verify",
    "Rollback",
]


def create_run(
    db: Session,
    app: Application,
    *,
    trigger: PipelineTrigger,
    branch: str,
    commit_sha: str | None,
    commit_message: str | None = None,
    commit_author: str | None = None,
    environment: Environment | None = None,
    user: User | None = None,
) -> PipelineExecution | None:
    """Create a queued run and dispatch it. Returns None if an automatic run for this commit already exists."""
    dedupe_key = f"{app.id}:{commit_sha}" if trigger == PipelineTrigger.WEBHOOK and commit_sha else None
    if dedupe_key and db.scalar(select(PipelineExecution.id).where(PipelineExecution.dedupe_key == dedupe_key)):
        return None
    run = PipelineExecution(
        application_id=app.id,
        environment_id=environment.id if environment else None,
        status=PipelineStatus.QUEUED,
        trigger=trigger,
        branch=branch,
        commit_sha=commit_sha,
        commit_message=commit_message,
        commit_author=commit_author,
        jenkins_job=app.build_config.get("jenkins_job", "autoops-pipeline"),
        dedupe_key=dedupe_key,
        triggered_by_id=user.id if user else None,
        stages=[],
    )
    db.add(run)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent delivery for the same commit won the race — the unique key protects us.
        db.rollback()
        return None
    dispatch(db, run, user)
    return run


def dispatch(db: Session, run: PipelineExecution, user: User | None = None) -> None:
    from app.worker.pipeline_tasks import start_pipeline

    try:
        jobs.enqueue(
            db,
            start_pipeline,
            "pipeline.start",
            user=user,
            resource_type="pipeline",
            resource_id=str(run.id),
            task_kwargs={"pipeline_id": str(run.id)},
        )
    except jobs.QueueUnavailableError:
        run.status = PipelineStatus.ERROR
        run.failure_reason = "Background worker queue (Redis) is unavailable — pipeline was not started"
        db.commit()


def environment_for(app: Application, environment_id: uuid.UUID | None) -> Environment | None:
    if environment_id:
        return next((e for e in app.environments if e.id == environment_id), None)
    auto = [e for e in app.environments if e.auto_deploy]
    return auto[0] if auto else None
