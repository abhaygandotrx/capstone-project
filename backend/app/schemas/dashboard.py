import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import DeploymentStatus, DeploymentStrategy, IncidentStatus, Severity


class MetricValue(BaseModel):
    """A live infrastructure metric. When `available` is false, `value` is null and `reason` explains why."""

    available: bool
    value: float | None = None
    unit: str = ""
    reason: str | None = None
    source: str | None = None


class RecentDeployment(BaseModel):
    id: uuid.UUID
    application: str
    environment: str
    version: str
    strategy: DeploymentStrategy
    status: DeploymentStatus
    created_at: datetime
    duration_seconds: float | None


class RecentIncident(BaseModel):
    id: uuid.UUID
    title: str
    severity: Severity
    status: IncidentStatus
    affected_service: str
    detected_at: datetime


class ActivityItem(BaseModel):
    id: uuid.UUID
    created_at: datetime
    actor_email: str
    action: str
    resource_type: str
    resource_id: str | None


class DailyDeployments(BaseModel):
    date: str
    succeeded: int
    failed: int
    rolled_back: int


class DailyIncidents(BaseModel):
    date: str
    critical: int
    high: int
    medium: int
    low: int


class OverviewOut(BaseModel):
    generated_at: datetime
    applications_total: int
    active_deployments: int
    healthy_services: int
    unhealthy_services: int
    unknown_services: int
    open_incidents: int
    pipeline_success_rate: float | None  # percent, null when no finished pipelines
    pipelines_finished_30d: int
    avg_deployment_duration_seconds: float | None
    running_containers: MetricValue
    cluster_health: MetricValue
    cpu_utilization: MetricValue
    memory_utilization: MetricValue
    error_rate: MetricValue
    recent_deployments: list[RecentDeployment]
    recent_incidents: list[RecentIncident]
    recent_activity: list[ActivityItem]
    deployment_history: list[DailyDeployments]
    incident_trend: list[DailyIncidents]
