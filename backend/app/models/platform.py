"""Cross-cutting platform records: security scans, audit log, notifications, settings, background jobs."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey, utcnow
from app.models.enums import JobStatus, ScanStatus, ScanType, Severity, str_enum


class SecurityScanResult(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "security_scan_results"

    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    pipeline_execution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pipeline_executions.id", ondelete="SET NULL"), index=True
    )
    scanner: Mapped[str] = mapped_column(String(32), nullable=False)  # trivy | bandit | checkov | sonarqube
    scan_type: Mapped[ScanType] = mapped_column(str_enum(ScanType), nullable=False)
    target: Mapped[str] = mapped_column(String(640), nullable=False)
    status: Mapped[ScanStatus] = mapped_column(str_enum(ScanStatus), default=ScanStatus.RUNNING)
    counts: Mapped[dict] = mapped_column(JSON, default=dict)  # {"critical": n, "high": n, ...}
    findings: Mapped[list[dict]] = mapped_column(JSON, default=list)
    raw_report_ref: Mapped[str | None] = mapped_column(String(1024))


class AuditLog(UUIDPrimaryKey, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_resource", "resource_type", "resource_id"),)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_email: Mapped[str] = mapped_column(String(255), default="system")
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), default="")
    resource_id: Mapped[str | None] = mapped_column(String(128))
    outcome: Mapped[str] = mapped_column(String(16), default="success")
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(64))


class Notification(UUIDPrimaryKey, Base):
    __tablename__ = "notifications"

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # NULL user_id → broadcast to all users.
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(64), nullable=False)  # deployment.succeeded, incident.created …
    severity: Mapped[Severity] = mapped_column(str_enum(Severity), default=Severity.LOW)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str | None] = mapped_column(String(512))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_channels: Mapped[list[str]] = mapped_column(JSON, default=list)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    description: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class BackgroundJob(UUIDPrimaryKey, Timestamps, Base):
    """Tracks long-running work dispatched to Celery so the API can report status."""

    __tablename__ = "background_jobs"

    type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[JobStatus] = mapped_column(str_enum(JobStatus), default=JobStatus.PENDING, index=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(64), index=True)
    resource_type: Mapped[str | None] = mapped_column(String(64))
    resource_id: Mapped[str | None] = mapped_column(String(128))
    progress: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
