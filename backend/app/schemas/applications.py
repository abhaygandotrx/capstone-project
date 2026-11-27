import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator

from app.models.enums import DeploymentStrategy, EnvironmentTier, HealthStatus, PipelineStatus
from app.schemas.common import ORMModel

SLUG = r"^[a-z][a-z0-9-]{1,48}[a-z0-9]$"
K8S_NAME = r"^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$"
BRANCH = re.compile(r"^(?!/|.*\.\.|.*//|.*@\{)[A-Za-z0-9._/-]{1,200}(?<![/.])$")


def _branch(v: str) -> str:
    if not BRANCH.match(v):
        raise ValueError("Invalid branch name")
    return v


# ── Repositories ─────────────────────────────────────────────
class RepositoryConnect(BaseModel):
    repository: str = Field(description="owner/name or https://github.com/owner/name", max_length=300)
    access_token: SecretStr | None = Field(
        default=None, description="Optional fine-grained PAT. Stored encrypted; never returned by the API."
    )


class RepositoryTokenUpdate(BaseModel):
    access_token: SecretStr | None = Field(default=None, description="New token, or null to remove it")


class WebhookInfo(BaseModel):
    payload_url: str
    content_type: str = "application/json"
    events: list[str] = ["push"]
    registered_on_github: bool
    active: bool
    last_delivery_at: datetime | None
    last_event: str | None
    last_status: str | None


class RepositoryOut(ORMModel):
    id: uuid.UUID
    provider: str
    owner: str
    name: str
    full_name: str
    html_url: str
    default_branch: str
    is_private: bool
    has_token: bool
    last_commit_sha: str | None
    last_synced_at: datetime | None
    description: str | None
    language: str | None
    stars: int
    pushed_at: str | None
    applications_count: int
    webhook: WebhookInfo
    created_at: datetime


class RepositoryCreated(RepositoryOut):
    webhook_secret: str = Field(description="Shown once. Paste into GitHub → Settings → Webhooks → Secret.")


class WebhookSecretOut(BaseModel):
    webhook_secret: str
    registered_on_github: bool


class BranchOut(BaseModel):
    name: str
    sha: str
    protected: bool


class CommitOut(BaseModel):
    sha: str
    short_sha: str
    message: str
    author_name: str
    author_login: str | None
    authored_at: datetime | None
    html_url: str


class WebhookDeliveryOut(ORMModel):
    id: uuid.UUID
    received_at: datetime
    delivery_id: str
    event: str
    ref: str | None
    commit_sha: str | None
    sender: str | None
    signature_valid: bool
    status: str
    detail: str
    pipelines_triggered: list[str]


# ── Applications ─────────────────────────────────────────────
class BuildConfig(BaseModel):
    """How Jenkins builds this application. Values are passed to Jenkins as job parameters, never to a shell
    by AutoOps itself, and are restricted to safe characters."""

    language: Literal["python", "node", "generic"] = "python"
    jenkins_job: str = Field(default="autoops-pipeline", pattern=r"^[A-Za-z0-9._-]{1,100}$")
    dockerfile: str = Field(default="Dockerfile", pattern=r"^[A-Za-z0-9._/-]{1,200}$")
    context: str = Field(default=".", pattern=r"^[A-Za-z0-9._/-]{1,200}$")
    image_repository: str | None = Field(default=None, pattern=r"^[a-z0-9.:/_-]{1,255}$")
    trigger_on_push: bool = True
    fail_on_critical_vulnerabilities: bool = True


class EnvironmentIn(BaseModel):
    name: str = Field(pattern=SLUG.replace("{1,48}", "{0,30}"), examples=["staging"])
    tier: EnvironmentTier = EnvironmentTier.DEVELOPMENT
    namespace: str | None = Field(default=None, pattern=K8S_NAME)
    strategy: DeploymentStrategy = DeploymentStrategy.ROLLING
    replicas: int = Field(default=2, ge=1, le=20)
    auto_deploy: bool = False
    requires_approval: bool = False
    health_check_path: str = Field(default="/health", pattern=r"^/[A-Za-z0-9._/-]{0,200}$")


class EnvironmentUpdate(BaseModel):
    tier: EnvironmentTier | None = None
    strategy: DeploymentStrategy | None = None
    replicas: int | None = Field(default=None, ge=1, le=20)
    auto_deploy: bool | None = None
    requires_approval: bool | None = None
    health_check_path: str | None = Field(default=None, pattern=r"^/[A-Za-z0-9._/-]{0,200}$")


class EnvironmentOut(ORMModel):
    id: uuid.UUID
    name: str
    tier: EnvironmentTier
    namespace: str
    strategy: DeploymentStrategy
    replicas: int
    auto_deploy: bool
    requires_approval: bool
    health_check_path: str
    created_at: datetime


class ApplicationCreate(BaseModel):
    name: str = Field(pattern=SLUG, description="Lowercase slug, used for image and Kubernetes names")
    display_name: str = Field(default="", max_length=255)
    description: str = Field(default="", max_length=2000)
    repository_id: uuid.UUID | None = None
    branch: str = "main"
    build_config: BuildConfig = BuildConfig()
    environments: list[EnvironmentIn] = Field(default_factory=list, max_length=5)

    _b = field_validator("branch")(_branch)


class ApplicationUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    repository_id: uuid.UUID | None = None
    branch: str | None = None
    build_config: BuildConfig | None = None

    @field_validator("branch")
    @classmethod
    def _bb(cls, v: str | None) -> str | None:
        return _branch(v) if v is not None else v


class RepositorySummary(ORMModel):
    id: uuid.UUID
    full_name: str
    html_url: str
    default_branch: str
    is_private: bool


class LatestPipeline(BaseModel):
    id: uuid.UUID
    status: PipelineStatus
    commit_sha: str | None
    created_at: datetime


class ApplicationOut(ORMModel):
    id: uuid.UUID
    name: str
    display_name: str
    description: str
    branch: str
    build_config: BuildConfig
    health_status: HealthStatus
    health_checked_at: datetime | None
    repository: RepositorySummary | None
    environments: list[EnvironmentOut]
    latest_pipeline: LatestPipeline | None = None
    created_at: datetime
    updated_at: datetime
