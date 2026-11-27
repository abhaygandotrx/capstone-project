"""Role-based access control. The code mapping is the source of truth; the roles table mirrors it."""

from enum import StrEnum

from app.models.enums import RoleName


class Permission(StrEnum):
    # Read-only
    DASHBOARD_READ = "dashboard:read"
    APPLICATIONS_READ = "applications:read"
    PIPELINES_READ = "pipelines:read"
    DEPLOYMENTS_READ = "deployments:read"
    KUBERNETES_READ = "kubernetes:read"
    MONITORING_READ = "monitoring:read"
    LOGS_READ = "logs:read"
    INCIDENTS_READ = "incidents:read"
    SECURITY_READ = "security:read"
    AI_USE = "ai:use"
    # Developer
    APPLICATIONS_WRITE = "applications:write"
    REPOSITORIES_WRITE = "repositories:write"
    PIPELINES_TRIGGER = "pipelines:trigger"
    DEPLOYMENTS_WRITE = "deployments:write"
    INCIDENTS_WRITE = "incidents:write"
    SECURITY_SCAN = "security:scan"
    # Administrator
    USERS_MANAGE = "users:manage"
    KUBERNETES_WRITE = "kubernetes:write"
    RECOVERY_APPROVE = "recovery:approve"
    RECOVERY_POLICY_MANAGE = "recovery:policy"
    SETTINGS_MANAGE = "settings:manage"
    AUDIT_READ = "audit:read"


_VIEWER = {
    Permission.DASHBOARD_READ,
    Permission.APPLICATIONS_READ,
    Permission.PIPELINES_READ,
    Permission.DEPLOYMENTS_READ,
    Permission.KUBERNETES_READ,
    Permission.MONITORING_READ,
    Permission.LOGS_READ,
    Permission.INCIDENTS_READ,
    Permission.SECURITY_READ,
    Permission.AI_USE,
}
_DEVELOPER = _VIEWER | {
    Permission.APPLICATIONS_WRITE,
    Permission.REPOSITORIES_WRITE,
    Permission.PIPELINES_TRIGGER,
    Permission.DEPLOYMENTS_WRITE,
    Permission.INCIDENTS_WRITE,
    Permission.SECURITY_SCAN,
}
_ADMIN = set(Permission)

ROLE_PERMISSIONS: dict[RoleName, frozenset[Permission]] = {
    RoleName.VIEWER: frozenset(_VIEWER),
    RoleName.DEVELOPER: frozenset(_DEVELOPER),
    RoleName.ADMIN: frozenset(_ADMIN),
}

ROLE_DESCRIPTIONS: dict[RoleName, str] = {
    RoleName.ADMIN: "Manages users, infrastructure, configuration, deployments and recovery policies.",
    RoleName.DEVELOPER: "Manages applications, repositories, builds and deployments.",
    RoleName.VIEWER: "Read-only access to dashboards, monitoring, logs and incidents.",
}


def has_permission(role: RoleName, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())
