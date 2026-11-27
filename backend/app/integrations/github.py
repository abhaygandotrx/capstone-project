"""Minimal, typed GitHub REST client (only what AutoOps needs).

Tokens are passed per call and never logged. Errors are mapped to user-meaningful messages.
"""

import contextlib
import hashlib
import hmac
import json
import logging
import re
from datetime import datetime
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.redis import get_redis

logger = logging.getLogger(__name__)

# Tests replace this with httpx.MockTransport; production uses the default network transport.
_transport: httpx.BaseTransport | None = None

_REPO_RE = re.compile(
    r"^(?:https?://github\.com/)?([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?$"
)


class GitHubError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def parse_repository(value: str) -> tuple[str, str]:
    """Accept `owner/name`, `https://github.com/owner/name` or `…/name.git`."""
    m = _REPO_RE.match(value.strip())
    if not m:
        raise ValueError("Expected 'owner/name' or a https://github.com/owner/name URL")
    return m.group(1), m.group(2)


def verify_signature(secret: str, body: bytes, signature_header: str | None) -> bool:
    """Validate GitHub's `X-Hub-Signature-256` (HMAC-SHA256 of the raw body) in constant time."""
    if not secret or not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


class GitHubClient:
    def __init__(self, token: str | None = None) -> None:
        settings = get_settings()
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AutoOps-AI",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._authenticated = bool(token)
        self._cache_scope = hashlib.sha256((token or "anonymous").encode()).hexdigest()[:12]
        self._client = httpx.Client(
            base_url=settings.github_api_url,
            headers=headers,
            timeout=httpx.Timeout(10.0, connect=5.0),
            transport=_transport,
        )

    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *_exc: object) -> None:
        self._client.close()

    # ── low level ────────────────────────────────────────────
    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            resp = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise GitHubError(f"Could not reach GitHub ({type(exc).__name__})", 503) from exc
        if resp.status_code < 300:
            return resp.json() if resp.content else None
        if resp.status_code == 401:
            raise GitHubError("GitHub rejected the access token (expired or revoked)", 400)
        if resp.status_code in (403, 429) and resp.headers.get("x-ratelimit-remaining") == "0":
            reset = resp.headers.get("x-ratelimit-reset")
            when = datetime.fromtimestamp(int(reset)).strftime("%H:%M") if reset and reset.isdigit() else "later"
            hint = "" if self._authenticated else " — configure a GitHub token for a higher limit"
            raise GitHubError(f"GitHub API rate limit reached; resets at {when}{hint}", 429)
        if resp.status_code == 403:
            raise GitHubError("The token does not have permission for this operation", 403)
        if resp.status_code == 404:
            hint = "" if self._authenticated else " (private repositories need an access token)"
            raise GitHubError(f"Repository or branch not found{hint}", 404)
        if resp.status_code == 422:
            detail = resp.json().get("errors", [{}])[0].get("message") if resp.content else None
            raise GitHubError(f"GitHub rejected the request: {detail or 'validation failed'}", 400)
        raise GitHubError(f"GitHub returned HTTP {resp.status_code}", 502)

    def _cached(self, key: str, loader):
        """Short-lived Redis cache for read endpoints (saves API rate limit). Degrades to no cache."""
        ttl = get_settings().github_cache_seconds
        client = get_redis() if ttl else None
        full_key = f"github:{self._cache_scope}:{key}"
        if client is not None:
            try:
                hit = client.get(full_key)
                if hit:
                    return json.loads(hit)
            except Exception:  # noqa: BLE001 - cache is best effort
                client = None
        value = loader()
        if client is not None:
            with contextlib.suppress(Exception):  # cache is best effort
                client.setex(full_key, ttl, json.dumps(value))
        return value

    # ── API ──────────────────────────────────────────────────
    def get_repository(self, owner: str, name: str) -> dict[str, Any]:
        return self._request("GET", f"/repos/{owner}/{name}")

    def list_branches(self, full_name: str) -> list[dict[str, Any]]:
        def load():
            data = self._request("GET", f"/repos/{full_name}/branches", params={"per_page": 100})
            return [
                {"name": b["name"], "sha": b["commit"]["sha"], "protected": b.get("protected", False)} for b in data
            ]

        return self._cached(f"branches:{full_name}", load)

    def list_commits(self, full_name: str, branch: str, limit: int = 20) -> list[dict[str, Any]]:
        def load():
            data = self._request("GET", f"/repos/{full_name}/commits", params={"sha": branch, "per_page": limit})
            return [_commit_dict(c) for c in data]

        return self._cached(f"commits:{full_name}:{branch}:{limit}", load)

    def get_branch_head(self, full_name: str, branch: str) -> dict[str, Any]:
        """Latest commit on a branch (uncached: used right before triggering a pipeline)."""
        return _commit_dict(self._request("GET", f"/repos/{full_name}/commits/{branch}"))

    def create_webhook(self, full_name: str, url: str, secret: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/repos/{full_name}/hooks",
            json={
                "name": "web",
                "active": True,
                "events": ["push", "ping"],
                "config": {"url": url, "content_type": "json", "secret": secret, "insecure_ssl": "0"},
            },
        )

    def update_webhook_secret(self, full_name: str, hook_id: int, url: str, secret: str) -> dict[str, Any]:
        return self._request(
            "PATCH",
            f"/repos/{full_name}/hooks/{hook_id}",
            json={"config": {"url": url, "content_type": "json", "secret": secret, "insecure_ssl": "0"}},
        )

    def delete_webhook(self, full_name: str, hook_id: int) -> None:
        self._request("DELETE", f"/repos/{full_name}/hooks/{hook_id}")


def _commit_dict(c: dict[str, Any]) -> dict[str, Any]:
    commit = c.get("commit", {})
    author = commit.get("author") or {}
    return {
        "sha": c["sha"],
        "short_sha": c["sha"][:7],
        "message": (commit.get("message") or "").split("\n", 1)[0][:300],
        "author_name": author.get("name") or "",
        "author_login": (c.get("author") or {}).get("login"),
        "authored_at": author.get("date"),
        "html_url": c.get("html_url", ""),
    }
