import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require
from app.core.permissions import Permission
from app.core.rate_limit import enforce
from app.core.security import encrypt_secret
from app.db.session import get_db
from app.integrations.github import GitHubError
from app.models import Repository, User, WebhookDelivery
from app.schemas.applications import (
    BranchOut,
    CommitOut,
    RepositoryConnect,
    RepositoryCreated,
    RepositoryOut,
    RepositoryTokenUpdate,
    WebhookDeliveryOut,
    WebhookSecretOut,
)
from app.schemas.common import Page, PageParams
from app.services import audit, repositories, webhooks

router = APIRouter(prefix="/repositories", tags=["Repositories"])
webhook_router = APIRouter(prefix="/webhooks", tags=["Webhooks"])

can_read = require(Permission.APPLICATIONS_READ)
can_write = require(Permission.REPOSITORIES_WRITE)


def _get(db: Session, repo_id: uuid.UUID) -> Repository:
    repo = db.get(Repository, repo_id)
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return repo


@router.get("", response_model=list[RepositoryOut])
def list_repositories(db: Session = Depends(get_db), _: User = Depends(can_read)) -> list[RepositoryOut]:
    return [repositories.to_out(db, r) for r in db.scalars(select(Repository).order_by(Repository.full_name))]


@router.post("", response_model=RepositoryCreated, status_code=status.HTTP_201_CREATED)
def connect_repository(
    body: RepositoryConnect, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> RepositoryCreated:
    """Validate access, fetch metadata and store the repository. The webhook secret is returned **once**."""
    enforce(request, f"repo-connect:{user.id}", 20)
    token = body.access_token.get_secret_value() if body.access_token else None
    repo, secret = repositories.connect(db, body.repository, token, user)
    audit.record(
        db,
        "repository.connected",
        actor=user,
        resource_type="repository",
        resource_id=repo.id,
        details={"full_name": repo.full_name, "token_provided": bool(token)},
        request=request,
    )
    return RepositoryCreated(**repositories.to_out(db, repo).model_dump(), webhook_secret=secret)


@router.get("/{repo_id}", response_model=RepositoryOut)
def get_repository(repo_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(can_read)) -> RepositoryOut:
    return repositories.to_out(db, _get(db, repo_id))


@router.post("/{repo_id}/sync", response_model=RepositoryOut)
def sync_repository(
    repo_id: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> RepositoryOut:
    repo = repositories.sync(db, _get(db, repo_id))
    audit.record(db, "repository.synced", actor=user, resource_type="repository", resource_id=repo.id, request=request)
    return repositories.to_out(db, repo)


@router.put("/{repo_id}/token", response_model=RepositoryOut)
def update_token(
    repo_id: uuid.UUID,
    body: RepositoryTokenUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(can_write),
) -> RepositoryOut:
    repo = _get(db, repo_id)
    token = body.access_token.get_secret_value() if body.access_token else None
    if token:
        try:  # validate before storing
            with repositories.GitHubClient(token) as gh:
                gh.get_repository(repo.owner, repo.name)
        except GitHubError as exc:
            repositories.raise_github(exc)
    repo.encrypted_token = encrypt_secret(token) if token else None
    audit.record(
        db,
        "repository.token_updated" if token else "repository.token_removed",
        actor=user,
        resource_type="repository",
        resource_id=repo.id,
        request=request,
    )
    return repositories.to_out(db, repo)


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_repository(
    repo_id: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> None:
    repo = _get(db, repo_id)
    if repo.webhook_id:
        try:
            with repositories.client_for(repo) as gh:
                gh.delete_webhook(repo.full_name, repo.webhook_id)
        except GitHubError:
            pass  # best effort: the hook will fail signature checks once the repository is gone
    full_name = repo.full_name
    db.delete(repo)
    audit.record(
        db,
        "repository.disconnected",
        actor=user,
        resource_type="repository",
        resource_id=repo_id,
        details={"full_name": full_name},
        request=request,
    )


@router.get("/{repo_id}/branches", response_model=list[BranchOut])
def list_branches(repo_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(can_read)) -> list[BranchOut]:
    repo = _get(db, repo_id)
    try:
        with repositories.client_for(repo) as gh:
            return [BranchOut(**b) for b in gh.list_branches(repo.full_name)]
    except GitHubError as exc:
        repositories.raise_github(exc)
        raise  # pragma: no cover


@router.get("/{repo_id}/commits", response_model=list[CommitOut])
def list_commits(
    repo_id: uuid.UUID,
    branch: str | None = Query(None, max_length=200),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(can_read),
) -> list[CommitOut]:
    repo = _get(db, repo_id)
    try:
        with repositories.client_for(repo) as gh:
            return [CommitOut(**c) for c in gh.list_commits(repo.full_name, branch or repo.default_branch, limit)]
    except GitHubError as exc:
        repositories.raise_github(exc)
        raise  # pragma: no cover


@router.get("/{repo_id}/deliveries", response_model=Page[WebhookDeliveryOut])
def list_deliveries(
    repo_id: uuid.UUID, params: PageParams = Depends(), db: Session = Depends(get_db), _: User = Depends(can_read)
) -> Page[WebhookDeliveryOut]:
    _get(db, repo_id)
    stmt = select(WebhookDelivery).where(WebhookDelivery.repository_id == repo_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(WebhookDelivery.received_at.desc()).offset(params.offset).limit(params.size))
    return Page(
        items=[WebhookDeliveryOut.model_validate(r) for r in rows], total=total, page=params.page, size=params.size
    )


@router.post("/{repo_id}/webhook/register", response_model=RepositoryOut)
def register_webhook(
    repo_id: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> RepositoryOut:
    repo = _get(db, repo_id)
    repositories.register_webhook(repo)
    audit.record(
        db,
        "repository.webhook_registered",
        actor=user,
        resource_type="repository",
        resource_id=repo.id,
        request=request,
    )
    return repositories.to_out(db, repo)


@router.post("/{repo_id}/webhook/rotate-secret", response_model=WebhookSecretOut)
def rotate_webhook_secret(
    repo_id: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> WebhookSecretOut:
    """Issue a new webhook secret (shown once). Updated on GitHub automatically if the hook was registered here."""
    repo = _get(db, repo_id)
    secret, remote = repositories.rotate_secret(repo)
    audit.record(
        db,
        "repository.webhook_secret_rotated",
        actor=user,
        resource_type="repository",
        resource_id=repo.id,
        details={"updated_on_github": remote},
        request=request,
    )
    return WebhookSecretOut(webhook_secret=secret, registered_on_github=remote)


@webhook_router.post("/github", include_in_schema=True)
async def github_webhook(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """GitHub webhook receiver. Authenticated by HMAC-SHA256 signature, not by JWT."""
    enforce(request, "webhook", 240)
    body = await request.body()
    if len(body) > 5 * 1024 * 1024:
        return JSONResponse(status_code=413, content={"status": "rejected", "detail": "Payload too large"})
    # Raw bytes are needed for the HMAC check; the (sync) DB work runs off the event loop.
    result = await run_in_threadpool(
        webhooks.process_github,
        db,
        body=body,
        event=request.headers.get("X-GitHub-Event"),
        delivery_id=request.headers.get("X-GitHub-Delivery"),
        signature=request.headers.get("X-Hub-Signature-256"),
    )
    return JSONResponse(
        status_code=result.http_status,
        content={"status": result.status, "detail": result.detail, "pipelines": result.pipelines},
    )
