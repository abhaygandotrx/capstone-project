import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require
from app.core.permissions import Permission
from app.core.security import hash_password
from app.db.session import get_db
from app.models import Role, User
from app.models.enums import RoleName
from app.schemas.auth import UserCreate, UserOut, UserUpdate
from app.schemas.common import Page, PageParams
from app.services import audit

router = APIRouter(prefix="/users", tags=["Users"])
admin_only = require(Permission.USERS_MANAGE)


def _role(db: Session, name: RoleName) -> Role:
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:  # pragma: no cover - roles are seeded at startup
        raise HTTPException(status_code=500, detail="Roles not initialised")
    return role


def _get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def _active_admin_count(db: Session) -> int:
    return (
        db.scalar(select(func.count(User.id)).join(Role).where(Role.name == RoleName.ADMIN, User.is_active.is_(True)))
        or 0
    )


@router.get("", response_model=Page[UserOut])
def list_users(
    params: PageParams = Depends(), db: Session = Depends(get_db), _: User = Depends(admin_only)
) -> Page[UserOut]:
    total = db.scalar(select(func.count(User.id))) or 0
    users = db.scalars(select(User).order_by(User.created_at).offset(params.offset).limit(params.size)).all()
    return Page(items=[UserOut.model_validate(u) for u in users], total=total, page=params.page, size=params.size)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_only)
) -> UserOut:
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A user with this email already exists")
    user = User(
        email=email, full_name=body.full_name, hashed_password=hash_password(body.password), role=_role(db, body.role)
    )
    db.add(user)
    db.flush()
    audit.record(
        db,
        "user.created",
        actor=actor,
        resource_type="user",
        resource_id=user.id,
        details={"email": email, "role": body.role.value},
        request=request,
    )
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(admin_only),
) -> UserOut:
    user = _get_user(db, user_id)
    changes = body.model_dump(exclude_unset=True)
    demoting_admin = user.role_name == RoleName.ADMIN and (
        (body.role is not None and body.role != RoleName.ADMIN) or body.is_active is False
    )
    if demoting_admin and _active_admin_count(db) <= 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot remove the last active administrator")
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.role is not None:
        user.role = _role(db, body.role)
    if body.is_active is not None:
        user.is_active = body.is_active
    audit.record(
        db,
        "user.updated",
        actor=actor,
        resource_type="user",
        resource_id=user.id,
        details={k: (v.value if hasattr(v, "value") else v) for k, v in changes.items()},
        request=request,
    )
    return UserOut.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: uuid.UUID, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_only)
) -> None:
    user = _get_user(db, user_id)
    if user.id == actor.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You cannot delete your own account")
    if user.role_name == RoleName.ADMIN and _active_admin_count(db) <= 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot delete the last administrator")
    email = user.email
    db.delete(user)
    audit.record(
        db,
        "user.deleted",
        actor=actor,
        resource_type="user",
        resource_id=user_id,
        details={"email": email},
        request=request,
    )
