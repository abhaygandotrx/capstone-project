"""Incidents, AI analyses, and the recovery action registry / execution history."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPrimaryKey
from app.models.enums import (
    IncidentCategory,
    IncidentSource,
    IncidentStatus,
    RecoveryImpact,
    RecoveryStatus,
    Severity,
    str_enum,
)


class Incident(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "incidents"

    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[Severity] = mapped_column(str_enum(Severity), default=Severity.MEDIUM, index=True)
    status: Mapped[IncidentStatus] = mapped_column(
        str_enum(IncidentStatus), default=IncidentStatus.DETECTED, index=True
    )
    category: Mapped[IncidentCategory] = mapped_column(str_enum(IncidentCategory, 40), default=IncidentCategory.UNKNOWN)
    source: Mapped[IncidentSource] = mapped_column(str_enum(IncidentSource), default=IncidentSource.MANUAL)
    # Stable key of the triggering condition — used to de-duplicate repeated alerts.
    fingerprint: Mapped[str | None] = mapped_column(String(255), index=True)
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"), index=True
    )
    environment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("environments.id", ondelete="SET NULL"))
    deployment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deployment_records.id", ondelete="SET NULL"))
    affected_service: Mapped[str] = mapped_column(String(255), default="")
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    labels: Mapped[dict] = mapped_column(JSON, default=dict)
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    analyses: Mapped[list["IncidentAnalysis"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan", order_by="IncidentAnalysis.created_at"
    )
    recoveries: Mapped[list["RecoveryExecution"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan", order_by="RecoveryExecution.created_at"
    )


class IncidentAnalysis(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "incident_analyses"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)  # openai | local | rule-based
    model: Mapped[str | None] = mapped_column(String(128))
    input_context: Mapped[dict] = mapped_column(JSON, default=dict)
    category: Mapped[IncidentCategory] = mapped_column(str_enum(IncidentCategory, 40), default=IncidentCategory.UNKNOWN)
    severity: Mapped[Severity] = mapped_column(str_enum(Severity), default=Severity.MEDIUM)
    severity_reasoning: Mapped[str] = mapped_column(Text, default="")
    root_cause: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence: Mapped[list[dict]] = mapped_column(JSON, default=list)  # evidence-backed findings
    hypotheses: Mapped[list[dict]] = mapped_column(JSON, default=list)  # AI-generated, unverified
    recommendations: Mapped[list[dict]] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str | None] = mapped_column(Text)

    incident: Mapped[Incident] = relationship(back_populates="analyses")


class RecoveryAction(UUIDPrimaryKey, Timestamps, Base):
    """Allowlisted recovery operation. Only actions in this registry can ever be executed."""

    __tablename__ = "recovery_actions"

    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    impact: Mapped[RecoveryImpact] = mapped_column(str_enum(RecoveryImpact), default=RecoveryImpact.LOW)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, default=300)
    max_retries: Mapped[int] = mapped_column(Integer, default=1)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=120)
    max_executions_per_hour: Mapped[int] = mapped_column(Integer, default=6)
    parameters_schema: Mapped[dict] = mapped_column(JSON, default=dict)


class RecoveryExecution(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "recovery_executions"

    incident_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    action_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recovery_actions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("incident_analyses.id", ondelete="SET NULL"))
    status: Mapped[RecoveryStatus] = mapped_column(
        str_enum(RecoveryStatus), default=RecoveryStatus.PENDING_APPROVAL, index=True
    )
    target: Mapped[str] = mapped_column(String(512), default="")  # e.g. namespace/deployment
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict)
    requested_by: Mapped[str] = mapped_column(String(64), default="system")
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    post_check_status: Mapped[str | None] = mapped_column(String(32))

    incident: Mapped[Incident | None] = relationship(back_populates="recoveries")
    action: Mapped[RecoveryAction] = relationship(lazy="joined")
