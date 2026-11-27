"""Dashboard, audit log, notifications, background jobs and integration status endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require
from app.core.permissions import Permission
from app.db.base import utcnow
from app.db.session import get_db
from app.models import AuditLog, BackgroundJob, Notification, User
from app.schemas.common import Message, Page, PageParams
from app.schemas.dashboard import OverviewOut
from app.schemas.platform import AuditLogOut, IntegrationStatus, JobOut, NotificationOut
from app.services import dashboard, integrations, jobs

router = APIRouter(tags=["Platform"])


@router.get("/dashboard/overview", response_model=OverviewOut)
def overview(db: Session = Depends(get_db), _: User = Depends(require(Permission.DASHBOARD_READ))) -> OverviewOut:
    return dashboard.build_overview(db)


@router.get("/integrations", response_model=list[IntegrationStatus])
def integration_status(
    refresh: bool = Query(False), _: User = Depends(require(Permission.DASHBOARD_READ))
) -> list[IntegrationStatus]:
    return integrations.check_all(force=refresh)


@router.post("/integrations/check", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
def queue_integration_check(
    db: Session = Depends(get_db), user: User = Depends(require(Permission.DASHBOARD_READ))
) -> JobOut:
    """Run a full integration health sweep in the background worker; poll /jobs/{id} for the result."""
    from app.worker.tasks import check_integrations

    try:
        job = jobs.enqueue(db, check_integrations, "system.check_integrations", user=user)
    except jobs.QueueUnavailableError:
        raise HTTPException(status_code=503, detail="Background worker queue is unavailable") from None
    return JobOut.model_validate(job)


@router.get("/audit-logs", response_model=Page[AuditLogOut])
def audit_logs(
    params: PageParams = Depends(),
    action: str | None = Query(None, max_length=128),
    actor: str | None = Query(None, max_length=255),
    resource_type: str | None = Query(None, max_length=64),
    db: Session = Depends(get_db),
    _: User = Depends(require(Permission.AUDIT_READ)),
) -> Page[AuditLogOut]:
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action.startswith(action))
    if actor:
        stmt = stmt.where(AuditLog.actor_email.ilike(f"%{actor}%"))
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AuditLog.created_at.desc()).offset(params.offset).limit(params.size)).all()
    return Page(items=[AuditLogOut.model_validate(r) for r in rows], total=total, page=params.page, size=params.size)


def _visible_notifications(user: User):
    return or_(Notification.user_id == user.id, Notification.user_id.is_(None))


@router.get("/notifications", response_model=Page[NotificationOut])
def list_notifications(
    params: PageParams = Depends(),
    unread_only: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Page[NotificationOut]:
    stmt = select(Notification).where(_visible_notifications(user))
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Notification.created_at.desc()).offset(params.offset).limit(params.size)).all()
    return Page(
        items=[NotificationOut.model_validate(r) for r in rows], total=total, page=params.page, size=params.size
    )


@router.get("/notifications/unread-count")
def unread_count(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, int]:
    count = db.scalar(
        select(func.count(Notification.id)).where(_visible_notifications(user), Notification.read_at.is_(None))
    )
    return {"count": count or 0}


@router.post("/notifications/{notification_id}/read", response_model=Message)
def mark_read(
    notification_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Message:
    n = db.get(Notification, notification_id)
    if n is None or (n.user_id is not None and n.user_id != user.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    n.read_at = n.read_at or utcnow()
    db.commit()
    return Message(detail="Marked as read")


@router.post("/notifications/read-all", response_model=Message)
def mark_all_read(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Message:
    db.execute(
        update(Notification)
        .where(_visible_notifications(user), Notification.read_at.is_(None))
        .values(read_at=utcnow())
    )
    db.commit()
    return Message(detail="All notifications marked as read")


@router.get("/jobs", response_model=Page[JobOut])
def list_jobs(
    params: PageParams = Depends(),
    db: Session = Depends(get_db),
    _: User = Depends(require(Permission.DASHBOARD_READ)),
) -> Page[JobOut]:
    total = db.scalar(select(func.count(BackgroundJob.id))) or 0
    rows = db.scalars(
        select(BackgroundJob).order_by(BackgroundJob.created_at.desc()).offset(params.offset).limit(params.size)
    ).all()
    return Page(items=[JobOut.model_validate(r) for r in rows], total=total, page=params.page, size=params.size)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(
    job_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(require(Permission.DASHBOARD_READ))
) -> JobOut:
    job = db.get(BackgroundJob, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return JobOut.model_validate(job)
