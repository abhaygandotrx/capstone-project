"""Prometheus instrumentation for the AutoOps backend."""

import time

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

HTTP_REQUESTS = Counter("autoops_http_requests_total", "HTTP requests handled", ["method", "route", "status"])
HTTP_ERRORS = Counter("autoops_http_errors_total", "HTTP responses with status >= 500", ["method", "route"])
HTTP_DURATION = Histogram(
    "autoops_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
HTTP_IN_FLIGHT = Gauge("autoops_http_requests_in_flight", "HTTP requests currently being processed")

BACKGROUND_TASKS = Counter(
    "autoops_background_tasks_total", "Background tasks by type and final status", ["task", "status"]
)
DEPLOYMENTS = Counter("autoops_deployments_total", "Deployments by strategy and outcome", ["strategy", "status"])
PIPELINE_DURATION = Histogram(
    "autoops_pipeline_duration_seconds",
    "CI/CD pipeline execution duration",
    ["status"],
    buckets=(30, 60, 120, 300, 600, 900, 1800, 3600),
)
INCIDENTS = Counter("autoops_incidents_total", "Incidents created", ["severity", "category", "source"])
RECOVERIES = Counter("autoops_recovery_executions_total", "Recovery executions", ["action", "status"])


def _route_template(request: Request) -> str:
    # Use the route template (e.g. /api/v1/users/{user_id}) to keep label cardinality bounded.
    route = request.scope.get("route")
    return getattr(route, "path", None) or "unmatched"


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path == "/metrics":
            return await call_next(request)
        HTTP_IN_FLIGHT.inc()
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            HTTP_IN_FLIGHT.dec()
            route = _route_template(request)
            HTTP_DURATION.labels(request.method, route).observe(time.perf_counter() - start)
            HTTP_REQUESTS.labels(request.method, route, str(status_code)).inc()
            if status_code >= 500:
                HTTP_ERRORS.labels(request.method, route).inc()
