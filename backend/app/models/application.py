import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPrimaryKey
from app.models.enums import DeploymentStrategy, EnvironmentTier, HealthStatus, str_enum


class Repository(UUIDPrimaryKey, Timestamps, Base):
    """A connected source repository. Access tokens are stored encrypted, never in plaintext."""

    __tablename__ = "repositories"

    provider: Mapped[str] = mapped_column(String(32), default="github", nullable=False)
    owner: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    html_url: Mapped[str] = mapped_column(String(1024), default="")
    clone_url: Mapped[str] = mapped_column(String(1024), default="")
    default_branch: Mapped[str] = mapped_column(String(255), default="main")
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)
    encrypted_token: Mapped[str | None] = mapped_column(Text)
    encrypted_webhook_secret: Mapped[str | None] = mapped_column(Text)
    last_commit_sha: Mapped[str | None] = mapped_column(String(64))
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    repo_metadata: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    connected_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Webhook state (the secret itself lives in encrypted_webhook_secret).
    webhook_id: Mapped[int | None] = mapped_column(Integer)  # set when registered on GitHub via the API
    webhook_active: Mapped[bool] = mapped_column(Boolean, default=False)
    webhook_last_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    webhook_last_event: Mapped[str | None] = mapped_column(String(64))
    webhook_last_status: Mapped[str | None] = mapped_column(String(32))

    applications: Mapped[list["Application"]] = relationship(back_populates="repository")


class Application(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "applications"

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    repository_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("repositories.id", ondelete="SET NULL"), index=True
    )
    branch: Mapped[str] = mapped_column(String(255), default="main")
    build_config: Mapped[dict] = mapped_column(JSON, default=dict)
    health_status: Mapped[HealthStatus] = mapped_column(str_enum(HealthStatus), default=HealthStatus.UNKNOWN)
    health_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    repository: Mapped[Repository | None] = relationship(back_populates="applications")
    environments: Mapped[list["Environment"]] = relationship(back_populates="application", cascade="all, delete-orphan")


class Environment(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "environments"
    __table_args__ = (UniqueConstraint("application_id", "name", name="uq_environments_app_name"),)

    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    tier: Mapped[EnvironmentTier] = mapped_column(str_enum(EnvironmentTier), default=EnvironmentTier.DEVELOPMENT)
    namespace: Mapped[str] = mapped_column(String(63), nullable=False)
    strategy: Mapped[DeploymentStrategy] = mapped_column(
        str_enum(DeploymentStrategy), default=DeploymentStrategy.ROLLING
    )
    replicas: Mapped[int] = mapped_column(Integer, default=2)
    auto_deploy: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    health_check_path: Mapped[str] = mapped_column(String(255), default="/health")
    config: Mapped[dict] = mapped_column(JSON, default=dict)

    application: Mapped[Application] = relationship(back_populates="environments")
