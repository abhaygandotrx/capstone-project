"""Repository connection, token handling and webhook configuration."""

import secrets

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret, encrypt_secret
from app.db.base import utcnow
from app.integrations.github import GitHubClient, GitHubError, parse_repository
from app.models import Application, Repository, User
from app.schemas.applications import RepositoryOut, WebhookInfo

WEBHOOK_PATH = "/api/v1/webhooks/github"


def webhook_url() -> str:
    return get_settings().public_api_url.rstrip("/") + WEBHOOK_PATH


def token_for(repo: Repository | None) -> str | None:
    """Repository-specific token first, then the platform-wide GITHUB_TOKEN, else anonymous."""
    if repo is not None and repo.encrypted_token:
        return decrypt_secret(repo.encrypted_token)
    return get_settings().github_token or None


def client_for(repo: Repository | None) -> GitHubClient:
    return GitHubClient(token_for(repo))


def webhook_secret(repo: Repository) -> str:
    if not repo.encrypted_webhook_secret:
        raise HTTPException(status_code=409, detail="Repository has no webhook secret")
    return decrypt_secret(repo.encrypted_webhook_secret)


def raise_github(exc: GitHubError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _apply_metadata(repo: Repository, data: dict) -> None:
    repo.owner = data["owner"]["login"]
    repo.name = data["name"]
    repo.full_name = data["full_name"]
    repo.html_url = data.get("html_url", "")
    repo.clone_url = data.get("clone_url", "")
    repo.default_branch = data.get("default_branch") or "main"
    repo.is_private = bool(data.get("private"))
    repo.repo_metadata = {
        "description": data.get("description"),
        "language": data.get("language"),
        "stars": data.get("stargazers_count", 0),
        "pushed_at": data.get("pushed_at"),
        "permissions": data.get("permissions") or {},
    }
    repo.last_synced_at = utcnow()


def connect(db: Session, raw: str, token: str | None, user: User) -> tuple[Repository, str]:
    try:
        owner, name = parse_repository(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    existing = db.scalar(select(Repository).where(func.lower(Repository.full_name) == f"{owner}/{name}".lower()))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Repository is already connected")
    try:
        with GitHubClient(token or get_settings().github_token or None) as gh:
            data = gh.get_repository(owner, name)
            head = gh.get_branch_head(data["full_name"], data.get("default_branch") or "main")
    except GitHubError as exc:
        raise_github(exc)
    secret = secrets.token_hex(32)
    repo = Repository(
        provider="github",
        encrypted_token=encrypt_secret(token) if token else None,
        encrypted_webhook_secret=encrypt_secret(secret),
        connected_by_id=user.id,
        last_commit_sha=head["sha"],
    )
    _apply_metadata(repo, data)
    db.add(repo)
    db.flush()
    return repo, secret


def sync(db: Session, repo: Repository) -> Repository:
    try:
        with client_for(repo) as gh:
            data = gh.get_repository(repo.owner, repo.name)
            head = gh.get_branch_head(data["full_name"], data.get("default_branch") or "main")
    except GitHubError as exc:
        raise_github(exc)
    _apply_metadata(repo, data)
    repo.last_commit_sha = head["sha"]
    return repo


def rotate_secret(repo: Repository) -> tuple[str, bool]:
    """New webhook secret. If the hook was registered through the API it is updated on GitHub too."""
    secret = secrets.token_hex(32)
    updated_remote = False
    if repo.webhook_id:
        try:
            with client_for(repo) as gh:
                gh.update_webhook_secret(repo.full_name, repo.webhook_id, webhook_url(), secret)
            updated_remote = True
        except GitHubError as exc:
            raise_github(exc)
    repo.encrypted_webhook_secret = encrypt_secret(secret)
    return secret, updated_remote


def register_webhook(repo: Repository) -> None:
    """Create the webhook on GitHub (needs a token with Webhooks: read & write)."""
    if not token_for(repo):
        raise HTTPException(
            status_code=400,
            detail="Registering a webhook needs an access token with 'Webhooks: read and write' permission. "
            "Add a token, or configure the webhook manually in GitHub using the payload URL and secret.",
        )
    if repo.webhook_id:
        raise HTTPException(status_code=409, detail="Webhook already registered")
    try:
        with client_for(repo) as gh:
            hook = gh.create_webhook(repo.full_name, webhook_url(), webhook_secret(repo))
    except GitHubError as exc:
        raise_github(exc)
    repo.webhook_id = hook["id"]


def to_out(db: Session, repo: Repository) -> RepositoryOut:
    meta = repo.repo_metadata or {}
    apps = db.scalar(select(func.count(Application.id)).where(Application.repository_id == repo.id)) or 0
    return RepositoryOut(
        id=repo.id,
        provider=repo.provider,
        owner=repo.owner,
        name=repo.name,
        full_name=repo.full_name,
        html_url=repo.html_url,
        default_branch=repo.default_branch,
        is_private=repo.is_private,
        has_token=bool(repo.encrypted_token),
        last_commit_sha=repo.last_commit_sha,
        last_synced_at=repo.last_synced_at,
        description=meta.get("description"),
        language=meta.get("language"),
        stars=meta.get("stars") or 0,
        pushed_at=meta.get("pushed_at"),
        applications_count=apps,
        webhook=WebhookInfo(
            payload_url=webhook_url(),
            registered_on_github=bool(repo.webhook_id),
            active=repo.webhook_active,
            last_delivery_at=repo.webhook_last_delivery_at,
            last_event=repo.webhook_last_event,
            last_status=repo.webhook_last_status,
        ),
        created_at=repo.created_at,
    )
