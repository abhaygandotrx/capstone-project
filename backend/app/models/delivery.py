"""CI/CD records: pipeline executions, builds (images) and deployments."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPrimaryKey
from app.models.enums import (
    BuildStatus,
    DeploymentStatus,
    DeploymentStrategy,
    HealthStatus,
    PipelineStatus,
    PipelineTrigger,
    str_enum,
)


class PipelineExecution(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "pipeline_executions"

    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("environments.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[PipelineStatus] = mapped_column(str_enum(PipelineStatus), default=PipelineStatus.QUEUED, index=True)
    trigger: Mapped[PipelineTrigger] = mapped_column(str_enum(PipelineTrigger), default=PipelineTrigger.MANUAL)
    jenkins_job: Mapped[str | None] = mapped_column(String(255))
    jenkins_queue_id: Mapped[int | None] = mapped_column(Integer)
    jenkins_build_number: Mapped[int | None] = mapped_column(Integer)
    jenkins_url: Mapped[str | None] = mapped_column(String(1024))
    branch: Mapped[str] = mapped_column(String(255), default="main")
    commit_sha: Mapped[str | None] = mapped_column(String(64), index=True)
    commit_message: Mapped[str | None] = mapped_column(Text)
    commit_author: Mapped[str | None] = mapped_column(String(255))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    stages: Mapped[list[dict]] = mapped_column(JSON, default=list)
    # "<application_id>:<commit_sha>" for automatic triggers — a unique key so a re-delivered webhook can
    # never start a second pipeline for the same commit. NULL for manual runs (re-running is intentional).
    dedupe_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict)
    triggered_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    builds: Mapped[list["BuildRecord"]] = relationship(back_populates="pipeline", cascade="all, delete-orphan")


class BuildRecord(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "build_records"

    pipeline_execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pipeline_executions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_repository: Mapped[str] = mapped_column(String(512), nullable=False)
    image_tag: Mapped[str] = mapped_column(String(128), nullable=False)
    image_digest: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[BuildStatus] = mapped_column(str_enum(BuildStatus), default=BuildStatus.BUILDING)
    size_bytes: Mapped[int | None] = mapped_column(Integer)

    pipeline: Mapped[PipelineExecution] = relationship(back_populates="builds")


class DeploymentRecord(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "deployment_records"

    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("environments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pipeline_execution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pipeline_executions.id", ondelete="SET NULL")
    )
    version: Mapped[str] = mapped_column(String(128), nullable=False)
    image: Mapped[str] = mapped_column(String(640), nullable=False)
    strategy: Mapped[DeploymentStrategy] = mapped_column(
        str_enum(DeploymentStrategy), default=DeploymentStrategy.ROLLING
    )
    status: Mapped[DeploymentStatus] = mapped_column(
        str_enum(DeploymentStatus), default=DeploymentStatus.PENDING, index=True
    )
    health_status: Mapped[HealthStatus] = mapped_column(str_enum(HealthStatus), default=HealthStatus.UNKNOWN)
    canary_weight: Mapped[int | None] = mapped_column(Integer)
    previous_deployment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("deployment_records.id", ondelete="SET NULL")
    )
    rollback_of_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deployment_records.id", ondelete="SET NULL"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    logs: Mapped[str] = mapped_column(Text, default="")
    failure_reason: Mapped[str | None] = mapped_column(Text)
    triggered_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
