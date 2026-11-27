import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.models.enums import JobStatus, Severity
from app.schemas.common import ORMModel


class AuditLogOut(ORMModel):
    id: uuid.UUID
    created_at: datetime
    actor_email: str
    action: str
    resource_type: str
    resource_id: str | None
    outcome: str
    details: dict
    ip_address: str | None
    request_id: str | None


class NotificationOut(ORMModel):
    id: uuid.UUID
    created_at: datetime
    type: str
    severity: Severity
    title: str
    message: str
    link: str | None
    read_at: datetime | None


class JobOut(ORMModel):
    id: uuid.UUID
    type: str
    status: JobStatus
    progress: int
    resource_type: str | None
    resource_id: str | None
    result: dict
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


IntegrationState = Literal["connected", "unavailable", "not_configured", "degraded"]


class IntegrationStatus(BaseModel):
    name: str
    state: IntegrationState
    detail: str = ""
    url: str | None = None
    latency_ms: float | None = None
    checked_at: datetime


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    checks: dict[str, Any]
