"""GitHub webhook processing: signature verification → idempotency → pipeline triggering."""

import json
import logging
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utcnow
from app.integrations.github import verify_signature
from app.models import Application, Repository, WebhookDelivery
from app.models.enums import PipelineTrigger, Severity
from app.services import audit, notifications, pipelines
from app.services.repositories import webhook_secret

logger = logging.getLogger(__name__)

ZERO_SHA = "0" * 40


@dataclass
class WebhookResult:
    http_status: int
    status: str  # accepted | ignored | rejected | duplicate | error
    detail: str
    pipelines: list[str] = field(default_factory=list)


def _record(db: Session, **kwargs) -> bool:
    """Store the delivery. Returns False if this delivery ID was already processed (race-safe)."""
    db.add(WebhookDelivery(**kwargs))
    try:
        db.commit()
        return True
    except IntegrityError:
        db.rollback()
        return False


def process_github(
    db: Session, *, body: bytes, event: str | None, delivery_id: str | None, signature: str | None
) -> WebhookResult:
    if not event or not delivery_id or len(delivery_id) > 64:
        return WebhookResult(400, "rejected", "Missing X-GitHub-Event or X-GitHub-Delivery header")
    try:
        payload = json.loads(body)
        full_name = payload["repository"]["full_name"]
    except (ValueError, KeyError, TypeError):
        return WebhookResult(400, "rejected", "Payload is not a GitHub repository event")

    repo = db.scalar(select(Repository).where(func.lower(Repository.full_name) == str(full_name).lower()))
    if repo is None:
        # Don't store deliveries for unknown repositories (unauthenticated callers could fill the table).
        return WebhookResult(404, "rejected", "Repository is not connected to AutoOps")

    secrets_to_try = [webhook_secret(repo)]
    if get_settings().github_webhook_secret:
        secrets_to_try.append(get_settings().github_webhook_secret)
    if not any(verify_signature(s, body, signature) for s in secrets_to_try):
        _touch(repo, event, "rejected")
        db.commit()
        audit.record(
            db,
            "webhook.signature_rejected",
            resource_type="repository",
            resource_id=repo.id,
            details={"delivery_id": delivery_id, "event": event},
            outcome="failure",
        )
        logger.warning("webhook signature rejected", extra={"repository": repo.full_name, "event": event})
        return WebhookResult(401, "rejected", "Invalid webhook signature")

    if db.scalar(select(WebhookDelivery.id).where(WebhookDelivery.delivery_id == delivery_id)):
        return WebhookResult(200, "duplicate", "Delivery already processed")

    sender = (payload.get("sender") or {}).get("login")
    if event == "ping":
        repo.webhook_active = True
        _touch(repo, event, "accepted")
        ok = _record(
            db,
            delivery_id=delivery_id,
            repository_id=repo.id,
            event=event,
            sender=sender,
            signature_valid=True,
            status="accepted",
            detail="Webhook connected",
        )
        return WebhookResult(200, "accepted" if ok else "duplicate", "pong")

    if event != "push":
        _touch(repo, event, "ignored")
        _record(
            db,
            delivery_id=delivery_id,
            repository_id=repo.id,
            event=event,
            sender=sender,
            signature_valid=True,
            status="ignored",
            detail=f"Event '{event}' does not trigger pipelines",
        )
        return WebhookResult(200, "ignored", f"Event '{event}' ignored")

    return _handle_push(db, repo, payload, delivery_id, sender)


def _touch(repo: Repository, event: str, status: str) -> None:
    repo.webhook_last_delivery_at = utcnow()
    repo.webhook_last_event = event
    repo.webhook_last_status = status


def _handle_push(db: Session, repo: Repository, payload: dict, delivery_id: str, sender: str | None) -> WebhookResult:
    ref: str = payload.get("ref", "")
    after: str = payload.get("after", "")
    repo.webhook_active = True
    base = {
        "delivery_id": delivery_id,
        "repository_id": repo.id,
        "event": "push",
        "ref": ref,
        "commit_sha": after or None,
        "sender": sender,
        "signature_valid": True,
    }

    if not ref.startswith("refs/heads/") or payload.get("deleted") or after == ZERO_SHA:
        _touch(repo, "push", "ignored")
        _record(db, **base, status="ignored", detail="Tag push or branch deletion — nothing to build")
        return WebhookResult(200, "ignored", "Not a branch update")

    branch = ref.removeprefix("refs/heads/")
    head = payload.get("head_commit") or {}
    if branch == repo.default_branch:
        repo.last_commit_sha = after

    apps = db.scalars(
        select(Application).where(Application.repository_id == repo.id, Application.branch == branch)
    ).all()
    targets = [a for a in apps if (a.build_config or {}).get("trigger_on_push", True)]

    # Claim the delivery ID *before* triggering, so a concurrent redelivery cannot double-trigger.
    _touch(repo, "push", "accepted")
    if not _record(db, **base, status="accepted", detail="Processing"):
        return WebhookResult(200, "duplicate", "Delivery already processed")
    delivery = db.scalar(select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id))

    triggered: list[str] = []
    for app in targets:
        run = pipelines.create_run(
            db,
            app,
            trigger=PipelineTrigger.WEBHOOK,
            branch=branch,
            commit_sha=after,
            commit_message=(head.get("message") or "").split("\n", 1)[0][:500] or None,
            commit_author=(head.get("author") or {}).get("username") or (head.get("author") or {}).get("name"),
            environment=pipelines.environment_for(app, None),
        )
        if run is not None:
            triggered.append(str(run.id))
            notifications.notify(
                db,
                "pipeline.triggered",
                f"Pipeline triggered for {app.name}",
                f"Push to {branch} by {sender or 'unknown'} ({after[:7]})",
                severity=Severity.LOW,
                link=f"/pipelines/{run.id}",
            )

    if not apps:
        detail = f"No application tracks branch '{branch}'"
    elif not targets:
        detail = "Applications on this branch have automatic triggering disabled"
    else:
        detail = f"Triggered {len(triggered)} pipeline(s)" + (
            "" if len(triggered) == len(targets) else f"; {len(targets) - len(triggered)} already ran for this commit"
        )
    if delivery is not None:
        delivery.status = "accepted" if triggered else "ignored"
        delivery.detail = detail
        delivery.pipelines_triggered = triggered
    repo.webhook_last_status = "accepted" if triggered else "ignored"
    db.commit()
    audit.record(
        db,
        "webhook.push_received",
        actor_email=f"github:{sender or 'unknown'}",
        resource_type="repository",
        resource_id=repo.id,
        details={"branch": branch, "commit": after[:12], "pipelines": triggered},
    )
    return WebhookResult(202 if triggered else 200, "accepted" if triggered else "ignored", detail, triggered)
