import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import require
from app.core.permissions import Permission
from app.db.session import get_db
from app.models import Application, Environment, PipelineExecution, Repository, User
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationUpdate,
    EnvironmentIn,
    EnvironmentOut,
    EnvironmentUpdate,
    LatestPipeline,
)
from app.schemas.common import Page, PageParams
from app.services import audit

router = APIRouter(prefix="/applications", tags=["Applications"])
env_router = APIRouter(prefix="/environments", tags=["Applications"])

can_read = require(Permission.APPLICATIONS_READ)
can_write = require(Permission.APPLICATIONS_WRITE)


def _get(db: Session, app_id: uuid.UUID) -> Application:
    app = db.scalar(
        select(Application)
        .where(Application.id == app_id)
        .options(selectinload(Application.environments), selectinload(Application.repository))
    )
    if app is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return app


def _out(db: Session, app: Application, latest: PipelineExecution | None = None) -> ApplicationOut:
    if latest is None:
        latest = db.scalar(
            select(PipelineExecution)
            .where(PipelineExecution.application_id == app.id)
            .order_by(PipelineExecution.created_at.desc())
            .limit(1)
        )
    out = ApplicationOut.model_validate(app)
    if latest is not None:
        out.latest_pipeline = LatestPipeline(
            id=latest.id, status=latest.status, commit_sha=latest.commit_sha, created_at=latest.created_at
        )
    out.environments.sort(key=lambda e: ["development", "staging", "production"].index(e.tier.value))
    return out


def _new_environment(app: Application, body: EnvironmentIn) -> Environment:
    return Environment(
        application_id=app.id,
        name=body.name,
        tier=body.tier,
        namespace=body.namespace or f"{app.name}-{body.name}"[:63].rstrip("-"),
        strategy=body.strategy,
        replicas=body.replicas,
        auto_deploy=body.auto_deploy,
        requires_approval=body.requires_approval,
        health_check_path=body.health_check_path,
    )


def _check_repository(db: Session, repo_id: uuid.UUID | None) -> None:
    if repo_id is not None and db.get(Repository, repo_id) is None:
        raise HTTPException(status_code=422, detail="repository_id does not reference a connected repository")


@router.get("", response_model=Page[ApplicationOut])
def list_applications(
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    db: Session = Depends(get_db),
    _: User = Depends(can_read),
) -> Page[ApplicationOut]:
    stmt = select(Application)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Application.name.ilike(like), Application.display_name.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    apps = db.scalars(
        stmt.options(selectinload(Application.environments), selectinload(Application.repository))
        .order_by(Application.name)
        .offset(params.offset)
        .limit(params.size)
    ).all()
    # Latest pipeline per application in one query (avoids N+1).
    latest: dict[uuid.UUID, PipelineExecution] = {}
    if apps:
        for run in db.scalars(
            select(PipelineExecution)
            .where(PipelineExecution.application_id.in_([a.id for a in apps]))
            .order_by(PipelineExecution.created_at.desc())
        ):
            latest.setdefault(run.application_id, run)
    items = [_out(db, a, latest.get(a.id)) if a.id in latest else _out_no_pipeline(a) for a in apps]
    return Page(items=items, total=total, page=params.page, size=params.size)


def _out_no_pipeline(app: Application) -> ApplicationOut:
    out = ApplicationOut.model_validate(app)
    out.environments.sort(key=lambda e: ["development", "staging", "production"].index(e.tier.value))
    return out


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(
    body: ApplicationCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> ApplicationOut:
    if db.scalar(select(Application.id).where(Application.name == body.name)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An application with this name exists")
    _check_repository(db, body.repository_id)
    names = [e.name for e in body.environments]
    if len(names) != len(set(names)):
        raise HTTPException(status_code=422, detail="Environment names must be unique")
    app = Application(
        name=body.name,
        display_name=body.display_name or body.name,
        description=body.description,
        repository_id=body.repository_id,
        branch=body.branch,
        build_config=body.build_config.model_dump(),
        owner_id=user.id,
    )
    db.add(app)
    db.flush()
    envs = body.environments or [EnvironmentIn(name="dev", auto_deploy=True)]
    for env in envs:
        db.add(_new_environment(app, env))
    db.flush()
    audit.record(
        db,
        "application.created",
        actor=user,
        resource_type="application",
        resource_id=app.id,
        details={"name": app.name, "repository_id": str(body.repository_id) if body.repository_id else None},
        request=request,
    )
    return _out(db, _get(db, app.id))


@router.get("/{app_id}", response_model=ApplicationOut)
def get_application(app_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(can_read)) -> ApplicationOut:
    return _out(db, _get(db, app_id))


@router.patch("/{app_id}", response_model=ApplicationOut)
def update_application(
    app_id: uuid.UUID,
    body: ApplicationUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(can_write),
) -> ApplicationOut:
    app = _get(db, app_id)
    changes = body.model_dump(exclude_unset=True, mode="json")
    if "repository_id" in changes:
        _check_repository(db, body.repository_id)
        app.repository_id = body.repository_id
    if body.display_name is not None:
        app.display_name = body.display_name
    if body.description is not None:
        app.description = body.description
    if body.branch is not None:
        app.branch = body.branch
    if body.build_config is not None:
        app.build_config = body.build_config.model_dump()
    audit.record(
        db,
        "application.updated",
        actor=user,
        resource_type="application",
        resource_id=app.id,
        details=changes,
        request=request,
    )
    return _out(db, _get(db, app_id))


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    app_id: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> None:
    app = _get(db, app_id)
    name = app.name
    db.delete(app)
    audit.record(
        db,
        "application.deleted",
        actor=user,
        resource_type="application",
        resource_id=app_id,
        details={"name": name},
        request=request,
    )


@router.post("/{app_id}/environments", response_model=EnvironmentOut, status_code=status.HTTP_201_CREATED)
def add_environment(
    app_id: uuid.UUID,
    body: EnvironmentIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(can_write),
) -> EnvironmentOut:
    app = _get(db, app_id)
    if any(e.name == body.name for e in app.environments):
        raise HTTPException(status_code=409, detail="Environment already exists")
    env = _new_environment(app, body)
    db.add(env)
    db.flush()
    audit.record(
        db,
        "environment.created",
        actor=user,
        resource_type="environment",
        resource_id=env.id,
        details={"application": app.name, "name": env.name},
        request=request,
    )
    return EnvironmentOut.model_validate(env)


@env_router.patch("/{env_id}", response_model=EnvironmentOut)
def update_environment(
    env_id: uuid.UUID,
    body: EnvironmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(can_write),
) -> EnvironmentOut:
    env = db.get(Environment, env_id)
    if env is None:
        raise HTTPException(status_code=404, detail="Environment not found")
    changes = body.model_dump(exclude_unset=True, mode="json")
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(env, key, value)
    audit.record(
        db,
        "environment.updated",
        actor=user,
        resource_type="environment",
        resource_id=env.id,
        details=changes,
        request=request,
    )
    return EnvironmentOut.model_validate(env)


@env_router.delete("/{env_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_environment(
    env_id: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(can_write)
) -> None:
    env = db.get(Environment, env_id)
    if env is None:
        raise HTTPException(status_code=404, detail="Environment not found")
    remaining = db.scalar(select(func.count(Environment.id)).where(Environment.application_id == env.application_id))
    if (remaining or 0) <= 1:
        raise HTTPException(status_code=409, detail="An application must keep at least one environment")
    db.delete(env)
    audit.record(
        db,
        "environment.deleted",
        actor=user,
        resource_type="environment",
        resource_id=env_id,
        details={"name": env.name},
        request=request,
    )
