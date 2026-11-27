"""Import every model so Base.metadata is complete (Alembic autogenerate, create_all in tests)."""

from app.db.base import Base
from app.models.application import Application, Environment, Repository
from app.models.delivery import BuildRecord, DeploymentRecord, PipelineExecution
from app.models.incident import Incident, IncidentAnalysis, RecoveryAction, RecoveryExecution
from app.models.platform import AuditLog, BackgroundJob, Notification, SecurityScanResult, SystemSetting
from app.models.user import Role, User
from app.models.webhook import WebhookDelivery

__all__ = [
    "Application",
    "AuditLog",
    "BackgroundJob",
    "Base",
    "BuildRecord",
    "DeploymentRecord",
    "Environment",
    "Incident",
    "IncidentAnalysis",
    "Notification",
    "PipelineExecution",
    "RecoveryAction",
    "RecoveryExecution",
    "Repository",
    "Role",
    "SecurityScanResult",
    "SystemSetting",
    "User",
    "WebhookDelivery",
]
