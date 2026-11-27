import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKey, utcnow


class WebhookDelivery(UUIDPrimaryKey, Base):
    """Every webhook GitHub sends us. `delivery_id` is unique, which makes processing idempotent:
    GitHub retries and manual "Redeliver" clicks are recognised and never trigger a second pipeline."""

    __tablename__ = "webhook_deliveries"

    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    provider: Mapped[str] = mapped_column(String(32), default="github")
    delivery_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    repository_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    event: Mapped[str] = mapped_column(String(64), nullable=False)
    ref: Mapped[str | None] = mapped_column(String(255))
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    sender: Mapped[str | None] = mapped_column(String(255))
    signature_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    # accepted | ignored | rejected | error
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="")
    pipelines_triggered: Mapped[list[str]] = mapped_column(JSON, default=list)
