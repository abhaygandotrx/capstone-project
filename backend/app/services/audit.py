"""Audit trail: every security-relevant or state-changing action is recorded here."""

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.logging import request_id_ctx
from app.models import AuditLog, User


def record(
    db: Session,
    action: str,
    *,
    actor: User | None = None,
    actor_email: str | None = None,
    resource_type: str = "",
    resource_id: Any = None,
    details: dict | None = None,
    outcome: str = "success",
    request: Request | None = None,
    commit: bool = True,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else (actor_email or "system"),
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details or {},
        outcome=outcome,
        ip_address=request.client.host if request and request.client else None,
        request_id=request_id_ctx.get(),
    )
    db.add(entry)
    if commit:
        db.commit()
    return entry
