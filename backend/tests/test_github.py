"""GitHub integration: repository connection, branches/commits, webhook security and pipeline triggering.

GitHub is replaced by an in-process fake (httpx.MockTransport) — the real client code runs unchanged.
"""

import hashlib
import hmac
import json
import uuid

import httpx
import pytest

from app.core.security import decrypt_secret
from app.integrations import github
from app.integrations.github import parse_repository, verify_signature
from app.models import Notification, PipelineExecution, Repository, WebhookDelivery
from app.models.enums import PipelineStatus

HEAD_SHA = "a" * 40
GOOD_TOKEN = "github_pat_valid_token_123"  # noqa: S105 - test fixture


def _repo_json(name: str, private: bool = False) -> dict:
    return {
        "name": name,
        "full_name": f"acme/{name}",
        "owner": {"login": "acme"},
        "private": private,
        "html_url": f"https://github.com/acme/{name}",
        "clone_url": f"https://github.com/acme/{name}.git",
        "default_branch": "main",
        "description": "Demo shop",
        "language": "Python",
        "stargazers_count": 7,
        "pushed_at": "2026-11-27T10:00:00Z",
    }


def _commit_json(sha: str, msg: str = "Add checkout endpoint") -> dict:
    return {
        "sha": sha,
        "html_url": f"https://github.com/acme/shop/commit/{sha}",
        "commit": {"message": msg + "\n\nbody", "author": {"name": "Dev One", "date": "2026-11-27T10:00:00Z"}},
        "author": {"login": "devone"},
    }


class FakeGitHub:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.hooks: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        auth = request.headers.get("Authorization", "")
        if auth and auth != f"Bearer {GOOD_TOKEN}":
            return httpx.Response(401, json={"message": "Bad credentials"})
        path = request.url.path
        if path.startswith("/repos/acme/private") and not auth:
            return httpx.Response(404, json={"message": "Not Found"})
        if path in ("/repos/acme/shop", "/repos/acme/private"):
            return httpx.Response(200, json=_repo_json(path.rsplit("/", 1)[1], private="private" in path))
        if path.endswith("/commits/main"):
            return httpx.Response(200, json=_commit_json(HEAD_SHA))
        if path.endswith("/branches"):
            return httpx.Response(
                200,
                json=[
                    {"name": "main", "commit": {"sha": HEAD_SHA}, "protected": True},
                    {"name": "feature/x", "commit": {"sha": "b" * 40}, "protected": False},
                ],
            )
        if path.endswith("/commits"):
            return httpx.Response(200, json=[_commit_json(HEAD_SHA), _commit_json("c" * 40, "Initial commit")])
        if path.endswith("/hooks") and request.method == "POST":
            if not auth:
                return httpx.Response(404, json={"message": "Not Found"})
            body = json.loads(request.content)
            self.hooks.append(body)
            return httpx.Response(201, json={"id": 4242, **body})
        if "/hooks/" in path and request.method == "PATCH":
            return httpx.Response(200, json={"id": 4242})
        return httpx.Response(404, json={"message": "Not Found"})


@pytest.fixture
def fake_github(monkeypatch):
    fake = FakeGitHub()
    monkeypatch.setattr(github, "_transport", httpx.MockTransport(fake))
    return fake


@pytest.fixture
def connected(client, developer_headers, fake_github):
    resp = client.post("/api/v1/repositories", headers=developer_headers, json={"repository": "acme/shop"})
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.fixture
def shop_app(client, developer_headers, connected):
    resp = client.post(
        "/api/v1/applications",
        headers=developer_headers,
        json={
            "name": "shop",
            "repository_id": connected["id"],
            "branch": "main",
            "environments": [{"name": "dev", "auto_deploy": True}, {"name": "prod", "tier": "production"}],
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def send_webhook(
    client, secret: str, event: str, payload: dict, delivery: str | None = None, signature: str | None = None
):
    body = json.dumps(payload).encode()
    return client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-GitHub-Event": event,
            "X-GitHub-Delivery": delivery or str(uuid.uuid4()),
            "X-Hub-Signature-256": signature if signature is not None else sign(secret, body),
        },
    )


def push_payload(branch: str = "main", sha: str = "d" * 40, full_name: str = "acme/shop") -> dict:
    return {
        "ref": f"refs/heads/{branch}",
        "after": sha,
        "deleted": False,
        "repository": {"full_name": full_name},
        "sender": {"login": "devone"},
        "head_commit": {"id": sha, "message": "Fix cart total\n\ndetails", "author": {"username": "devone"}},
    }


# ── unit ─────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "raw", ["acme/shop", "https://github.com/acme/shop", "https://github.com/acme/shop.git", " acme/shop/ "]
)
def test_parse_repository_accepts_common_forms(raw):
    assert parse_repository(raw) == ("acme", "shop")


@pytest.mark.parametrize("raw", ["acme", "https://gitlab.com/acme/shop", "acme/shop; rm -rf /", "../etc/passwd"])
def test_parse_repository_rejects_garbage(raw):
    with pytest.raises(ValueError):
        parse_repository(raw)


def test_verify_signature():
    body = b'{"a":1}'
    assert verify_signature("s3cret", body, sign("s3cret", body))
    assert not verify_signature("s3cret", body, sign("other", body))
    assert not verify_signature("s3cret", body, None)
    assert not verify_signature("", body, sign("", body))
    assert not verify_signature("s3cret", body, "sha1=abc")


# ── repositories ─────────────────────────────────────────────
def test_connect_public_repository(client, developer_headers, connected, db):
    assert connected["full_name"] == "acme/shop"
    assert connected["last_commit_sha"] == HEAD_SHA
    assert connected["language"] == "Python" and connected["stars"] == 7
    assert connected["has_token"] is False
    assert len(connected["webhook_secret"]) == 64
    assert connected["webhook"]["payload_url"].endswith("/api/v1/webhooks/github")
    # Secret is shown once: never in subsequent reads.
    again = client.get(f"/api/v1/repositories/{connected['id']}", headers=developer_headers).json()
    assert "webhook_secret" not in again
    stored = db.get(Repository, uuid.UUID(connected["id"]))
    assert connected["webhook_secret"] not in (stored.encrypted_webhook_secret or "")
    assert decrypt_secret(stored.encrypted_webhook_secret) == connected["webhook_secret"]


def test_private_repository_needs_token(client, developer_headers, fake_github, db):
    resp = client.post("/api/v1/repositories", headers=developer_headers, json={"repository": "acme/private"})
    assert resp.status_code == 404
    assert "access token" in resp.json()["detail"]
    resp = client.post(
        "/api/v1/repositories",
        headers=developer_headers,
        json={"repository": "https://github.com/acme/private", "access_token": GOOD_TOKEN},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["is_private"] is True and body["has_token"] is True
    assert GOOD_TOKEN not in json.dumps(body)
    stored = db.get(Repository, uuid.UUID(body["id"]))
    assert GOOD_TOKEN not in stored.encrypted_token
    assert decrypt_secret(stored.encrypted_token) == GOOD_TOKEN
    # The token is never written to the audit trail either.
    logs = client.get("/api/v1/audit-logs?action=repository.", headers=_admin(client)).text
    assert GOOD_TOKEN not in logs


def _admin(client):
    from tests.conftest import ADMIN, login

    return login(client, *ADMIN)


def test_bad_token_is_rejected(client, developer_headers, fake_github):
    resp = client.post(
        "/api/v1/repositories", headers=developer_headers, json={"repository": "acme/shop", "access_token": "nope"}
    )
    assert resp.status_code == 400
    assert "rejected the access token" in resp.json()["detail"]


def test_duplicate_and_permissions(client, developer_headers, viewer_headers, connected):
    assert (
        client.post("/api/v1/repositories", headers=developer_headers, json={"repository": "ACME/shop"}).status_code
        == 409
    )
    assert (
        client.post("/api/v1/repositories", headers=viewer_headers, json={"repository": "acme/other"}).status_code
        == 403
    )
    assert client.get("/api/v1/repositories", headers=viewer_headers).status_code == 200


def test_branches_and_commits(client, viewer_headers, connected):
    branches = client.get(f"/api/v1/repositories/{connected['id']}/branches", headers=viewer_headers).json()
    assert [b["name"] for b in branches] == ["main", "feature/x"]
    assert branches[0]["protected"] is True
    commits = client.get(f"/api/v1/repositories/{connected['id']}/commits?branch=main", headers=viewer_headers).json()
    assert commits[0]["short_sha"] == HEAD_SHA[:7]
    assert commits[0]["message"] == "Add checkout endpoint"  # first line only
    assert commits[0]["author_login"] == "devone"


def test_register_webhook_requires_token(client, developer_headers, connected, fake_github):
    rid = connected["id"]
    resp = client.post(f"/api/v1/repositories/{rid}/webhook/register", headers=developer_headers)
    assert resp.status_code == 400
    client.put(f"/api/v1/repositories/{rid}/token", headers=developer_headers, json={"access_token": GOOD_TOKEN})
    resp = client.post(f"/api/v1/repositories/{rid}/webhook/register", headers=developer_headers)
    assert resp.status_code == 200
    assert resp.json()["webhook"]["registered_on_github"] is True
    hook = fake_github.hooks[0]
    assert hook["events"] == ["push", "ping"]
    assert hook["config"]["secret"] == connected["webhook_secret"]
    assert hook["config"]["url"].endswith("/api/v1/webhooks/github")


def test_rotate_secret_invalidates_old_one(client, developer_headers, connected):
    old = connected["webhook_secret"]
    new = client.post(
        f"/api/v1/repositories/{connected['id']}/webhook/rotate-secret", headers=developer_headers
    ).json()["webhook_secret"]
    assert new != old
    assert send_webhook(client, old, "ping", {"repository": {"full_name": "acme/shop"}}).status_code == 401
    assert send_webhook(client, new, "ping", {"repository": {"full_name": "acme/shop"}}).status_code == 200


# ── applications ─────────────────────────────────────────────
def test_application_crud(client, developer_headers, viewer_headers, shop_app):
    assert shop_app["repository"]["full_name"] == "acme/shop"
    assert [e["name"] for e in shop_app["environments"]] == ["dev", "prod"]
    assert shop_app["environments"][0]["namespace"] == "shop-dev"
    assert shop_app["build_config"]["trigger_on_push"] is True
    page = client.get("/api/v1/applications?q=sho", headers=viewer_headers).json()
    assert page["total"] == 1
    resp = client.patch(
        f"/api/v1/applications/{shop_app['id']}",
        headers=developer_headers,
        json={"description": "Storefront", "branch": "release/1.0"},
    )
    assert resp.json()["description"] == "Storefront" and resp.json()["branch"] == "release/1.0"
    assert (
        client.patch(
            f"/api/v1/applications/{shop_app['id']}", headers=viewer_headers, json={"description": "x"}
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Bad Name"},
        {"name": "x"},
        {"name": "ok-app", "branch": "../../etc"},
        {"name": "ok-app", "build_config": {"jenkins_job": "job; curl evil"}},
        {"name": "ok-app", "build_config": {"dockerfile": "$(whoami)"}},
        {"name": "ok-app", "environments": [{"name": "dev", "namespace": "Not_Valid"}]},
    ],
)
def test_application_validation(client, developer_headers, body):
    assert client.post("/api/v1/applications", headers=developer_headers, json=body).status_code == 422


def test_default_environment_and_duplicates(client, developer_headers):
    resp = client.post("/api/v1/applications", headers=developer_headers, json={"name": "solo"})
    assert resp.status_code == 201
    assert [(e["name"], e["auto_deploy"]) for e in resp.json()["environments"]] == [("dev", True)]
    assert client.post("/api/v1/applications", headers=developer_headers, json={"name": "solo"}).status_code == 409
    unknown_repo = {"name": "ghost", "repository_id": str(uuid.uuid4())}
    assert client.post("/api/v1/applications", headers=developer_headers, json=unknown_repo).status_code == 422


def test_environment_management(client, developer_headers, shop_app):
    app_id = shop_app["id"]
    env = client.post(
        f"/api/v1/applications/{app_id}/environments",
        headers=developer_headers,
        json={"name": "staging", "tier": "staging", "strategy": "canary"},
    ).json()
    assert env["namespace"] == "shop-staging" and env["strategy"] == "canary"
    resp = client.patch(f"/api/v1/environments/{env['id']}", headers=developer_headers, json={"replicas": 4})
    assert resp.json()["replicas"] == 4
    for e in client.get(f"/api/v1/applications/{app_id}", headers=developer_headers).json()["environments"][:-1]:
        assert client.delete(f"/api/v1/environments/{e['id']}", headers=developer_headers).status_code == 204
    last = client.get(f"/api/v1/applications/{app_id}", headers=developer_headers).json()["environments"][0]
    assert client.delete(f"/api/v1/environments/{last['id']}", headers=developer_headers).status_code == 409


# ── webhooks ─────────────────────────────────────────────────
def test_webhook_rejects_bad_signature_and_audits(client, connected, db):
    resp = send_webhook(client, "wrong-secret", "push", push_payload())
    assert resp.status_code == 401
    assert db.query(PipelineExecution).count() == 0
    assert db.query(WebhookDelivery).count() == 0
    repo = db.get(Repository, uuid.UUID(connected["id"]))
    db.refresh(repo)
    assert repo.webhook_last_status == "rejected"
    admin = _admin(client)
    assert client.get("/api/v1/audit-logs?action=webhook.signature_rejected", headers=admin).json()["total"] == 1


def test_webhook_missing_signature_and_headers(client, connected):
    assert send_webhook(client, connected["webhook_secret"], "push", push_payload(), signature="").status_code == 401
    resp = client.post("/api/v1/webhooks/github", content=b"{}", headers={"X-GitHub-Event": "push"})
    assert resp.status_code == 400


def test_webhook_unknown_repository(client, connected):
    resp = send_webhook(client, connected["webhook_secret"], "push", push_payload(full_name="evil/repo"))
    assert resp.status_code == 404


def test_ping_activates_webhook(client, developer_headers, connected):
    resp = send_webhook(client, connected["webhook_secret"], "ping", {"repository": {"full_name": "acme/shop"}})
    assert resp.status_code == 200 and resp.json()["detail"] == "pong"
    repo = client.get(f"/api/v1/repositories/{connected['id']}", headers=developer_headers).json()
    assert repo["webhook"]["active"] is True and repo["webhook"]["last_event"] == "ping"


def test_push_triggers_pipeline(client, developer_headers, connected, shop_app, db):
    resp = send_webhook(client, connected["webhook_secret"], "push", push_payload(sha="e" * 40))
    assert resp.status_code == 202, resp.text
    assert resp.json()["status"] == "accepted"
    [pid] = resp.json()["pipelines"]
    run = db.get(PipelineExecution, uuid.UUID(pid))
    assert run.trigger == "webhook" and run.branch == "main"
    assert run.commit_sha == "e" * 40 and run.commit_message == "Fix cart total" and run.commit_author == "devone"
    assert run.environment_id is not None  # the auto_deploy environment ("dev")
    # Jenkins is not configured in tests → honest ERROR status, never a fake success.
    assert run.status == PipelineStatus.ERROR
    assert "Jenkins is not configured" in run.failure_reason
    assert db.query(Notification).filter_by(type="pipeline.triggered").count() == 1
    repo = client.get(f"/api/v1/repositories/{connected['id']}", headers=developer_headers).json()
    assert repo["last_commit_sha"] == "e" * 40
    deliveries = client.get(f"/api/v1/repositories/{connected['id']}/deliveries", headers=developer_headers).json()
    assert deliveries["items"][0]["pipelines_triggered"] == [pid]


def test_redelivery_never_triggers_twice(client, connected, shop_app, db):
    secret = connected["webhook_secret"]
    first = send_webhook(client, secret, "push", push_payload(sha="f" * 40), delivery="delivery-1")
    assert first.status_code == 202
    # Same delivery ID (GitHub retry / "Redeliver" button)
    again = send_webhook(client, secret, "push", push_payload(sha="f" * 40), delivery="delivery-1")
    assert again.json()["status"] == "duplicate"
    # New delivery ID but the same commit (e.g. webhook configured twice)
    twin = send_webhook(client, secret, "push", push_payload(sha="f" * 40), delivery="delivery-2")
    assert twin.json()["pipelines"] == []
    assert db.query(PipelineExecution).count() == 1


def test_push_to_untracked_branch_or_tag_is_ignored(client, connected, shop_app, db):
    secret = connected["webhook_secret"]
    resp = send_webhook(client, secret, "push", push_payload(branch="feature/x"))
    assert resp.status_code == 200 and "No application tracks branch" in resp.json()["detail"]
    tag = push_payload()
    tag["ref"] = "refs/tags/v1.0.0"
    assert send_webhook(client, secret, "push", tag).json()["status"] == "ignored"
    deleted = push_payload(sha="0" * 40)
    assert send_webhook(client, secret, "push", deleted).json()["status"] == "ignored"
    assert (
        send_webhook(client, secret, "issues", {"repository": {"full_name": "acme/shop"}}).json()["status"] == "ignored"
    )
    assert db.query(PipelineExecution).count() == 0


def test_trigger_on_push_disabled(client, developer_headers, connected, shop_app, db):
    client.patch(
        f"/api/v1/applications/{shop_app['id']}",
        headers=developer_headers,
        json={"build_config": {"trigger_on_push": False}},
    )
    resp = send_webhook(client, connected["webhook_secret"], "push", push_payload())
    assert "automatic triggering disabled" in resp.json()["detail"]
    assert db.query(PipelineExecution).count() == 0


def test_pipeline_errors_are_excluded_from_success_rate(client, admin_headers, connected, shop_app):
    send_webhook(client, connected["webhook_secret"], "push", push_payload())
    body = client.get("/api/v1/dashboard/overview", headers=admin_headers).json()
    assert body["pipeline_success_rate"] is None  # an un-runnable pipeline is not a "failed build"
