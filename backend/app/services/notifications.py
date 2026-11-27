"""In-app notifications. External channels (Slack, email) are optional and configured per deployment."""

import uuid

from sqlalchemy.orm import Session

from app.models import Notification
from app.models.enums import Severity


def notify(
    db: Session,
    type: str,
    title: str,
    message: str = "",
    *,
    severity: Severity = Severity.LOW,
    link: str | None = None,
    user_id: uuid.UUID | None = None,
    commit: bool = False,
) -> Notification:
    """Create a notification. `user_id=None` broadcasts to every user."""
    n = Notification(
        type=type,
        title=title[:255],
        message=message,
        severity=severity,
        link=link,
        user_id=user_id,
        delivered_channels=["in_app"],
    )
    db.add(n)
    if commit:
        db.commit()
    return n
