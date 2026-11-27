"""Overview dashboard aggregation — computed from the database and live integrations only."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Application, AuditLog, DeploymentRecord, Environment, Incident, PipelineExecution
from app.models.enums import DeploymentStatus, HealthStatus, IncidentStatus, PipelineStatus, Severity
from app.schemas.dashboard import (
    ActivityItem,
    DailyDeployments,
    DailyIncidents,
    MetricValue,
    OverviewOut,
    RecentDeployment,
    RecentIncident,
)

HISTORY_DAYS = 14


def _as_utc(dt: datetime) -> datetime:
    # SQLite drops tzinfo; PostgreSQL keeps it. Normalize for date bucketing.
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _unavailable_metric(unit: str, source: str, reason: str) -> MetricValue:
    return MetricValue(available=False, unit=unit, source=source, reason=reason)


def _infrastructure_metrics() -> dict[str, MetricValue]:
    """Live infrastructure metrics. Reported as unavailable until Prometheus/Kubernetes are connected."""
    s = get_settings()
    # Short reasons — the Settings → Integrations page explains how to configure each source.
    prom_reason = "Prometheus not configured" if not s.prometheus_url else "Prometheus queries arrive in Phase 5"
    k8s_reason = "Kubernetes not connected" if not s.kubeconfig_path else "Kubernetes client arrives in Phase 4"
    return {
        "running_containers": _unavailable_metric("containers", "kubernetes", k8s_reason),
        "cluster_health": _unavailable_metric("%", "kubernetes", k8s_reason),
        "cpu_utilization": _unavailable_metric("%", "prometheus", prom_reason),
        "memory_utilization": _unavailable_metric("%", "prometheus", prom_reason),
        "error_rate": _unavailable_metric("%", "prometheus", prom_reason),
    }


def build_overview(db: Session) -> OverviewOut:
    now = datetime.now(UTC)
    since_30d = now - timedelta(days=30)
    history_start = (now - timedelta(days=HISTORY_DAYS - 1)).replace(hour=0, minute=0, second=0, microsecond=0)

    apps_total = db.scalar(select(func.count(Application.id))) or 0
    health_counts = dict(
        db.execute(select(Application.health_status, func.count()).group_by(Application.health_status)).all()
    )
    active_deployments = (
        db.scalar(
            select(func.count(DeploymentRecord.id)).where(
                DeploymentRecord.status.in_(
                    [DeploymentStatus.PENDING, DeploymentStatus.IN_PROGRESS, DeploymentStatus.PAUSED]
                )
            )
        )
        or 0
    )
    open_incidents = (
        db.scalar(
            select(func.count(Incident.id)).where(
                Incident.status.in_([IncidentStatus.DETECTED, IncidentStatus.INVESTIGATING])
            )
        )
        or 0
    )

    finished_statuses = [PipelineStatus.SUCCESS, PipelineStatus.FAILED, PipelineStatus.UNSTABLE, PipelineStatus.ABORTED]
    pipeline_counts = dict(
        db.execute(
            select(PipelineExecution.status, func.count())
            .where(PipelineExecution.created_at >= since_30d, PipelineExecution.status.in_(finished_statuses))
            .group_by(PipelineExecution.status)
        ).all()
    )
    finished = sum(pipeline_counts.values())
    success_rate = round(100 * pipeline_counts.get(PipelineStatus.SUCCESS, 0) / finished, 1) if finished else None

    avg_duration = db.scalar(
        select(func.avg(DeploymentRecord.duration_seconds)).where(
            DeploymentRecord.status == DeploymentStatus.SUCCEEDED,
            DeploymentRecord.duration_seconds.is_not(None),
            DeploymentRecord.created_at >= since_30d,
        )
    )

    recent_deploys = db.execute(
        select(DeploymentRecord, Application.name, Environment.name)
        .join(Application, Application.id == DeploymentRecord.application_id)
        .join(Environment, Environment.id == DeploymentRecord.environment_id)
        .order_by(DeploymentRecord.created_at.desc())
        .limit(6)
    ).all()
    recent_incidents = db.scalars(select(Incident).order_by(Incident.detected_at.desc()).limit(6)).all()
    activity = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(10)).all()

    # Daily buckets (computed in Python so the query is portable across PostgreSQL and SQLite).
    days = [(history_start + timedelta(days=i)).date().isoformat() for i in range(HISTORY_DAYS)]
    dep_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"succeeded": 0, "failed": 0, "rolled_back": 0})
    for status, created in db.execute(
        select(DeploymentRecord.status, DeploymentRecord.created_at).where(DeploymentRecord.created_at >= history_start)
    ):
        if status.value in ("succeeded", "failed", "rolled_back"):
            dep_buckets[_as_utc(created).date().isoformat()][status.value] += 1
    inc_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {s.value: 0 for s in Severity})
    for severity, detected in db.execute(
        select(Incident.severity, Incident.detected_at).where(Incident.detected_at >= history_start)
    ):
        inc_buckets[_as_utc(detected).date().isoformat()][severity.value] += 1

    return OverviewOut(
        generated_at=now,
        applications_total=apps_total,
        active_deployments=active_deployments,
        healthy_services=health_counts.get(HealthStatus.HEALTHY, 0),
        unhealthy_services=health_counts.get(HealthStatus.UNHEALTHY, 0) + health_counts.get(HealthStatus.DEGRADED, 0),
        unknown_services=health_counts.get(HealthStatus.UNKNOWN, 0),
        open_incidents=open_incidents,
        pipeline_success_rate=success_rate,
        pipelines_finished_30d=finished,
        avg_deployment_duration_seconds=round(avg_duration, 1) if avg_duration is not None else None,
        **_infrastructure_metrics(),
        recent_deployments=[
            RecentDeployment(
                id=d.id,
                application=app_name,
                environment=env_name,
                version=d.version,
                strategy=d.strategy,
                status=d.status,
                created_at=d.created_at,
                duration_seconds=d.duration_seconds,
            )
            for d, app_name, env_name in recent_deploys
        ],
        recent_incidents=[
            RecentIncident(
                id=i.id,
                title=i.title,
                severity=i.severity,
                status=i.status,
                affected_service=i.affected_service,
                detected_at=i.detected_at,
            )
            for i in recent_incidents
        ],
        recent_activity=[ActivityItem.model_validate(a, from_attributes=True) for a in activity],
        deployment_history=[DailyDeployments(date=d, **dep_buckets[d]) for d in days],
        incident_trend=[DailyIncidents(date=d, **inc_buckets[d]) for d in days],
    )
