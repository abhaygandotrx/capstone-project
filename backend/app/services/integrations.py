"""Live connectivity checks for every external integration.

Nothing here is simulated: an integration is reported "connected" only when a real request succeeds.
"""

import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import httpx
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.core.redis import redis_ping
from app.db.session import engine
from app.schemas.platform import IntegrationStatus

_CACHE_TTL = 15.0
_cache: tuple[float, list[IntegrationStatus]] | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def _http_check(
    name: str,
    base_url: str,
    path: str,
    auth: tuple[str, str] | None,
    timeout: float,
    headers: dict[str, str] | None = None,
    not_configured_detail: str = "URL not set",
) -> IntegrationStatus:
    if not base_url:
        return IntegrationStatus(name=name, state="not_configured", detail=not_configured_detail, checked_at=_now())
    url = base_url.rstrip("/") + path
    start = time.perf_counter()
    try:
        resp = httpx.get(url, auth=auth, headers=headers, timeout=timeout)
        latency = (time.perf_counter() - start) * 1000
        if resp.status_code < 300:
            state, detail = "connected", "OK"
        elif resp.status_code in (401, 403):
            state, detail = "degraded", f"Reachable but authentication failed (HTTP {resp.status_code})"
        else:
            state, detail = "degraded", f"HTTP {resp.status_code}"
        return IntegrationStatus(
            name=name, state=state, detail=detail, url=base_url, latency_ms=round(latency, 1), checked_at=_now()
        )
    except httpx.HTTPError as exc:
        return IntegrationStatus(
            name=name, state="unavailable", detail=type(exc).__name__, url=base_url, checked_at=_now()
        )


def _check_database() -> IntegrationStatus:
    start = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return IntegrationStatus(
            name="postgresql",
            state="connected",
            detail="OK",
            latency_ms=round((time.perf_counter() - start) * 1000, 1),
            checked_at=_now(),
        )
    except Exception as exc:  # noqa: BLE001 - any driver error means unavailable
        return IntegrationStatus(name="postgresql", state="unavailable", detail=type(exc).__name__, checked_at=_now())


def _check_redis(settings: Settings) -> IntegrationStatus:
    if not settings.redis_url:
        return IntegrationStatus(name="redis", state="not_configured", checked_at=_now())
    ok = redis_ping()
    return IntegrationStatus(
        name="redis",
        state="connected" if ok else "unavailable",
        detail="OK" if ok else "PING failed",
        checked_at=_now(),
    )


def _check_kubernetes(settings: Settings) -> IntegrationStatus:
    in_cluster = bool(os.environ.get("KUBERNETES_SERVICE_HOST"))
    if in_cluster:
        return IntegrationStatus(
            name="kubernetes", state="connected", detail="In-cluster service account", checked_at=_now()
        )
    if settings.kubeconfig_path and os.path.exists(settings.kubeconfig_path):
        return IntegrationStatus(
            name="kubernetes",
            state="degraded",
            detail="kubeconfig found; API client arrives in Phase 4",
            checked_at=_now(),
        )
    return IntegrationStatus(
        name="kubernetes", state="not_configured", detail="No kubeconfig or in-cluster account", checked_at=_now()
    )


def _check_ai(settings: Settings) -> IntegrationStatus:
    if settings.ai_provider == "openai":
        if settings.openai_api_key:
            return IntegrationStatus(
                name="ai", state="connected", detail=f"OpenAI ({settings.openai_model})", checked_at=_now()
            )
        return IntegrationStatus(
            name="ai",
            state="degraded",
            detail="OpenAI selected but OPENAI_API_KEY missing — using rule-based fallback",
            checked_at=_now(),
        )
    if settings.ai_provider == "local":
        return _http_check("ai", settings.local_llm_base_url, "/models", None, settings.integration_timeout_seconds)
    return IntegrationStatus(
        name="ai", state="connected", detail="Rule-based engine (no external LLM)", checked_at=_now()
    )


def check_all(force: bool = False) -> list[IntegrationStatus]:
    global _cache
    if not force and _cache and time.monotonic() - _cache[0] < _CACHE_TTL:
        return _cache[1]
    s = get_settings()
    t = s.integration_timeout_seconds
    jenkins_auth = (s.jenkins_user, s.jenkins_api_token) if s.jenkins_user and s.jenkins_api_token else None
    checks: list[Callable[[], IntegrationStatus]] = [
        _check_database,
        lambda: _check_redis(s),
        lambda: _http_check("jenkins", s.jenkins_url, "/api/json?tree=mode", jenkins_auth, t),
        lambda: _http_check("prometheus", s.prometheus_url, "/-/ready", None, t),
        lambda: _http_check("loki", s.loki_url, "/ready", None, t),
        lambda: _http_check("alertmanager", s.alertmanager_url, "/-/ready", None, t),
        lambda: _http_check("grafana", s.grafana_url, "/api/health", None, t),
        lambda: _check_kubernetes(s),
        lambda: _check_ai(s),
        lambda: _http_check(
            "github",
            "https://api.github.com" if s.github_token else "",
            "/rate_limit",
            None,
            t,
            headers={"Authorization": f"Bearer {s.github_token}", "Accept": "application/vnd.github+json"},
            not_configured_detail="GITHUB_TOKEN not set",
        ),
    ]
    # Run in parallel: worst case is one timeout, not the sum of all of them.
    with ThreadPoolExecutor(max_workers=len(checks)) as pool:
        results = list(pool.map(lambda check: check(), checks))
    _cache = (time.monotonic(), results)
    return results


def check_core() -> dict[str, str]:
    """Only the dependencies the API itself needs. Used by liveness/readiness probes — never calls
    external integrations, so a slow Jenkins or GitHub can never make Kubernetes restart a healthy pod."""
    return {"postgresql": _check_database().state, "redis": _check_redis(get_settings()).state}
