"""Idempotent seeding: roles, the bootstrap administrator, default recovery-action registry."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.permissions import ROLE_DESCRIPTIONS, ROLE_PERMISSIONS
from app.core.security import hash_password
from app.models import RecoveryAction, Role, User
from app.models.enums import RecoveryImpact, RoleName
from app.services import audit

logger = logging.getLogger(__name__)

# The allowlist of operations the self-healing engine may run. Nothing outside this list is executable.
DEFAULT_RECOVERY_ACTIONS: list[dict] = [
    {
        "key": "restart_pod",
        "name": "Restart unhealthy pod",
        "description": "Delete a single unhealthy pod so its controller recreates it.",
        "impact": RecoveryImpact.LOW,
        "requires_approval": False,
        "cooldown_seconds": 300,
        "max_retries": 2,
        "timeout_seconds": 120,
        "max_executions_per_hour": 6,
        "parameters_schema": {"namespace": "string", "pod": "string"},
    },
    {
        "key": "rollout_restart",
        "name": "Rolling restart of deployment",
        "description": "Trigger a rolling restart of all pods in a deployment.",
        "impact": RecoveryImpact.MEDIUM,
        "requires_approval": True,
        "cooldown_seconds": 600,
        "max_retries": 1,
        "timeout_seconds": 300,
        "max_executions_per_hour": 3,
        "parameters_schema": {"namespace": "string", "deployment": "string"},
    },
    {
        "key": "scale_deployment",
        "name": "Scale deployment",
        "description": "Change replica count within configured min/max limits.",
        "impact": RecoveryImpact.MEDIUM,
        "requires_approval": False,
        "cooldown_seconds": 600,
        "max_retries": 1,
        "timeout_seconds": 300,
        "max_executions_per_hour": 4,
        "parameters_schema": {"namespace": "string", "deployment": "string", "replicas": "integer"},
    },
    {
        "key": "rollback_deployment",
        "name": "Roll back to previous release",
        "description": "Revert a deployment to the last known-good version.",
        "impact": RecoveryImpact.HIGH,
        "requires_approval": True,
        "cooldown_seconds": 900,
        "max_retries": 1,
        "timeout_seconds": 600,
        "max_executions_per_hour": 2,
        "parameters_schema": {"namespace": "string", "deployment": "string"},
    },
    {
        "key": "abort_rollout",
        "name": "Abort canary / blue-green rollout",
        "description": "Abort an in-progress Argo Rollout and return traffic to the stable version.",
        "impact": RecoveryImpact.HIGH,
        "requires_approval": True,
        "cooldown_seconds": 600,
        "max_retries": 1,
        "timeout_seconds": 300,
        "max_executions_per_hour": 3,
        "parameters_schema": {"namespace": "string", "rollout": "string"},
    },
]


def seed_roles(db: Session) -> None:
    existing = {r.name: r for r in db.scalars(select(Role))}
    for role_name, perms in ROLE_PERMISSIONS.items():
        role = existing.get(role_name)
        if role is None:
            role = Role(name=role_name)
            db.add(role)
        role.description = ROLE_DESCRIPTIONS[role_name]
        role.permissions = sorted(p.value for p in perms)
    db.commit()


def seed_recovery_actions(db: Session) -> None:
    existing = set(db.scalars(select(RecoveryAction.key)))
    for spec in DEFAULT_RECOVERY_ACTIONS:
        if spec["key"] not in existing:
            db.add(RecoveryAction(**spec))
    db.commit()


def ensure_bootstrap_admin(db: Session) -> User | None:
    settings = get_settings()
    if db.scalar(select(User.id).limit(1)) is not None:
        return None
    if not settings.bootstrap_admin_email or not settings.bootstrap_admin_password:
        logger.warning("No users exist and BOOTSTRAP_ADMIN_EMAIL/PASSWORD are not set — nobody can log in")
        return None
    admin_role = db.scalar(select(Role).where(Role.name == RoleName.ADMIN))
    user = User(
        email=settings.bootstrap_admin_email.lower(),
        full_name=settings.bootstrap_admin_name,
        hashed_password=hash_password(settings.bootstrap_admin_password),
        role=admin_role,
    )
    db.add(user)
    db.commit()
    audit.record(db, "user.bootstrap_admin_created", resource_type="user", resource_id=user.id)
    logger.info("bootstrap administrator created", extra={"user_email": user.email})
    return user


def run_bootstrap(db: Session) -> None:
    seed_roles(db)
    seed_recovery_actions(db)
    ensure_bootstrap_admin(db)
