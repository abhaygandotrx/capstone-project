from enum import StrEnum

import sqlalchemy as sa


def str_enum(enum_cls: type[StrEnum], length: int = 32) -> sa.Enum:
    """Portable enum column: stored as VARCHAR (no native PG enum → painless migrations)."""
    return sa.Enum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


class RoleName(StrEnum):
    ADMIN = "admin"
    DEVELOPER = "developer"
    VIEWER = "viewer"


class EnvironmentTier(StrEnum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class DeploymentStrategy(StrEnum):
    ROLLING = "rolling"
    BLUE_GREEN = "blue-green"
    CANARY = "canary"


class PipelineStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    ABORTED = "aborted"
    UNSTABLE = "unstable"
    # The pipeline could not be executed at all (e.g. Jenkins unreachable). Not a build failure,
    # so it is excluded from the pipeline success rate.
    ERROR = "error"


class PipelineTrigger(StrEnum):
    MANUAL = "manual"
    WEBHOOK = "webhook"
    API = "api"


class BuildStatus(StrEnum):
    BUILDING = "building"
    BUILT = "built"
    SCANNED = "scanned"
    PUSHED = "pushed"
    FAILED = "failed"


class DeploymentStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class HealthStatus(StrEnum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class IncidentStatus(StrEnum):
    DETECTED = "detected"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    CLOSED = "closed"


class IncidentCategory(StrEnum):
    APPLICATION_ERROR = "application_error"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    NETWORK_FAILURE = "network_failure"
    DATABASE_FAILURE = "database_failure"
    CONFIGURATION_ERROR = "configuration_error"
    DEPLOYMENT_FAILURE = "deployment_failure"
    SECURITY_EVENT = "security_event"
    UNKNOWN = "unknown"


class IncidentSource(StrEnum):
    ALERTMANAGER = "alertmanager"
    HEALTH_CHECK = "health_check"
    KUBERNETES = "kubernetes"
    PIPELINE = "pipeline"
    MANUAL = "manual"


class RecoveryImpact(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RecoveryStatus(StrEnum):
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMED_OUT = "timed_out"


class ScanType(StrEnum):
    CONTAINER = "container"
    DEPENDENCY = "dependency"
    CODE = "code"
    IAC = "iac"


class ScanStatus(StrEnum):
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
