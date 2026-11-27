from datetime import timedelta

from app.db.base import utcnow
from app.models import (
    Application,
    DeploymentRecord,
    Environment,
    Incident,
    Notification,
    PipelineExecution,
    RecoveryAction,
)
from app.models.enums import (
    DeploymentStatus,
    HealthStatus,
    IncidentStatus,
    PipelineStatus,
    Severity,
)


def test_health_and_ready(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["checks"]["postgresql"] == "connected"
    assert client.get("/ready").json()["ready"] is True
    assert "X-Request-ID" in health.headers
    assert health.headers["X-Content-Type-Options"] == "nosniff"


def test_request_id_is_propagated(client):
    resp = client.get("/health", headers={"X-Request-ID": "abc123def456"})
    assert resp.headers["X-Request-ID"] == "abc123def456"


def test_metrics_endpoint_exposes_custom_metrics(client, admin_headers):
    client.get("/api/v1/auth/me", headers=admin_headers)
    body = client.get("/metrics").text
    assert "autoops_http_requests_total" in body
    assert 'route="/api/v1/auth/me"' in body
    assert "autoops_http_request_duration_seconds_bucket" in body


def test_openapi_docs_available(client):
    spec = client.get("/openapi.json").json()
    assert spec["info"]["title"] == "AutoOps AI API"
    assert "/api/v1/auth/login" in spec["paths"]
    assert client.get("/docs").status_code == 200


def test_bootstrap_seeds_roles_and_recovery_allowlist(client, db):
    keys = {a.key for a in db.query(RecoveryAction).all()}
    assert {"restart_pod", "scale_deployment", "rollback_deployment"} <= keys
    rollback = db.query(RecoveryAction).filter_by(key="rollback_deployment").one()
    assert rollback.requires_approval is True  # high-impact actions always need a human


def test_overview_empty_state_reports_unavailable_metrics(client, viewer_headers):
    body = client.get("/api/v1/dashboard/overview", headers=viewer_headers).json()
    assert body["applications_total"] == 0
    assert body["pipeline_success_rate"] is None
    assert body["avg_deployment_duration_seconds"] is None
    for key in ("cpu_utilization", "memory_utilization", "error_rate", "running_containers"):
        assert body[key]["available"] is False
        assert body[key]["value"] is None
        assert body[key]["reason"]
    assert len(body["deployment_history"]) == 14


def test_overview_aggregates_real_records(client, admin_headers, db):
    now = utcnow()
    app = Application(name="payments", health_status=HealthStatus.HEALTHY)
    app2 = Application(name="orders", health_status=HealthStatus.UNHEALTHY)
    db.add_all([app, app2])
    db.flush()
    env = Environment(application_id=app.id, name="staging", namespace="payments-staging")
    db.add(env)
    db.flush()
    db.add_all(
        [
            PipelineExecution(application_id=app.id, status=PipelineStatus.SUCCESS),
            PipelineExecution(application_id=app.id, status=PipelineStatus.SUCCESS),
            PipelineExecution(application_id=app.id, status=PipelineStatus.SUCCESS),
            PipelineExecution(application_id=app.id, status=PipelineStatus.FAILED),
            PipelineExecution(application_id=app.id, status=PipelineStatus.RUNNING),  # not finished → excluded
            DeploymentRecord(
                application_id=app.id,
                environment_id=env.id,
                version="v1",
                image="r/p:v1",
                status=DeploymentStatus.SUCCEEDED,
                duration_seconds=60,
            ),
            DeploymentRecord(
                application_id=app.id,
                environment_id=env.id,
                version="v2",
                image="r/p:v2",
                status=DeploymentStatus.SUCCEEDED,
                duration_seconds=120,
            ),
            DeploymentRecord(
                application_id=app.id,
                environment_id=env.id,
                version="v3",
                image="r/p:v3",
                status=DeploymentStatus.IN_PROGRESS,
            ),
            Incident(
                title="High error rate",
                severity=Severity.HIGH,
                status=IncidentStatus.DETECTED,
                detected_at=now,
                affected_service="payments",
            ),
            Incident(
                title="Old", severity=Severity.LOW, status=IncidentStatus.CLOSED, detected_at=now - timedelta(days=2)
            ),
        ]
    )
    db.commit()

    body = client.get("/api/v1/dashboard/overview", headers=admin_headers).json()
    assert body["applications_total"] == 2
    assert body["healthy_services"] == 1
    assert body["unhealthy_services"] == 1
    assert body["active_deployments"] == 1
    assert body["open_incidents"] == 1
    assert body["pipeline_success_rate"] == 75.0
    assert body["pipelines_finished_30d"] == 4
    assert body["avg_deployment_duration_seconds"] == 90.0
    assert body["recent_deployments"][0]["application"] == "payments"
    today = body["deployment_history"][-1]
    assert today["succeeded"] == 2
    assert sum(d["high"] for d in body["incident_trend"]) == 1
    assert body["recent_activity"], "login audit entries should appear as activity"


def test_integrations_report_not_configured(client, viewer_headers):
    items = {i["name"]: i for i in client.get("/api/v1/integrations", headers=viewer_headers).json()}
    assert items["postgresql"]["state"] == "connected"
    for name in ("jenkins", "prometheus", "loki", "github"):
        assert items[name]["state"] == "not_configured"


def test_background_job_runs_and_reports_status(client, admin_headers):
    resp = client.post("/api/v1/integrations/check", headers=admin_headers)
    assert resp.status_code == 202
    job_id = resp.json()["id"]
    job = client.get(f"/api/v1/jobs/{job_id}", headers=admin_headers).json()
    assert job["status"] == "succeeded"  # eager mode in tests
    assert any(i["name"] == "postgresql" for i in job["result"]["integrations"])


def test_notifications_scoped_and_markable(client, admin_headers, viewer_headers, db):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    import uuid

    db.add_all(
        [
            Notification(user_id=None, type="incident.created", title="Broadcast"),
            Notification(user_id=uuid.UUID(me["id"]), type="deployment.succeeded", title="Admin only"),
        ]
    )
    db.commit()
    assert client.get("/api/v1/notifications", headers=viewer_headers).json()["total"] == 1
    admin_list = client.get("/api/v1/notifications", headers=admin_headers).json()
    assert admin_list["total"] == 2
    assert client.get("/api/v1/notifications/unread-count", headers=admin_headers).json()["count"] == 2
    private = next(n for n in admin_list["items"] if n["title"] == "Admin only")
    # A viewer cannot touch someone else's notification.
    assert client.post(f"/api/v1/notifications/{private['id']}/read", headers=viewer_headers).status_code == 404
    client.post("/api/v1/notifications/read-all", headers=admin_headers)
    assert client.get("/api/v1/notifications/unread-count", headers=admin_headers).json()["count"] == 0


def test_validation_errors_are_structured(client):
    resp = client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "x"})
    assert resp.status_code == 422
    body = resp.json()
    assert body["detail"] == "Validation failed"
    assert body["errors"][0]["field"] == "email"


def test_log_redaction():
    from app.core.logging import redact

    out = redact('Authorization: Bearer abc.def.ghi password="hunter2" token=ghp_aaaaaaaaaaaaaaaaaaaaaaaa')
    assert "abc.def.ghi" not in out and "hunter2" not in out and "ghp_aaaa" not in out


def test_probes_never_call_external_integrations(client, monkeypatch):
    """Regression: liveness/readiness must not depend on Jenkins/GitHub/etc. (a slow integration
    would otherwise make Kubernetes restart a healthy pod)."""
    from app.services import integrations as integ

    def boom(*_a, **_kw):
        raise AssertionError("probe called an external integration")

    monkeypatch.setattr(integ, "_http_check", boom)
    integ._cache = None
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
