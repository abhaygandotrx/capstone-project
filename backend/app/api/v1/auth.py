import uuid

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.permissions import ROLE_PERMISSIONS
from app.core.rate_limit import check_failures, enforce, record_failure
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.base import utcnow
from app.db.session import get_db
from app.models import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MeOut,
    ProfileUpdate,
    RefreshRequest,
    TokenResponse,
)
from app.schemas.common import Message
from app.services import audit

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Used to equalize timing when the email does not exist (prevents user enumeration via latency).
_DUMMY_HASH = hash_password("timing-equalizer-not-a-real-password")


def _issue_tokens(user: User) -> TokenResponse:
    settings = get_settings()
    return TokenResponse(
        access_token=create_token(str(user.id), "access", {"role": user.role_name.value}),
        refresh_token=create_token(str(user.id), "refresh"),
        expires_in=settings.access_token_expire_minutes * 60,
    )


def _me(user: User) -> MeOut:
    return MeOut.model_validate(
        {
            **{k: getattr(user, k) for k in ("id", "email", "full_name", "is_active", "last_login_at", "created_at")},
            "role_name": user.role_name,
            "permissions": sorted(p.value for p in ROLE_PERMISSIONS[user.role_name]),
        }
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    limit = get_settings().rate_limit_login_per_minute
    check_failures(request, "login-failures", limit)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    valid = verify_password(body.password, user.hashed_password if user else _DUMMY_HASH)
    if not user or not valid or not user.is_active:
        record_failure(request, "login-failures", limit)
        audit.record(
            db,
            "auth.login_failed",
            actor_email=body.email.lower(),
            resource_type="user",
            outcome="failure",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    user.last_login_at = utcnow()
    audit.record(db, "auth.login", actor=user, resource_type="user", resource_id=user.id, request=request)
    return _issue_tokens(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    enforce(request, "refresh", 30)
    try:
        payload = decode_token(body.refresh_token, "refresh")
        user = db.get(User, uuid.UUID(payload["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError):
        user = None
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    return _issue_tokens(user)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)) -> MeOut:
    return _me(user)


@router.patch("/me", response_model=MeOut)
def update_profile(
    body: ProfileUpdate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> MeOut:
    user.full_name = body.full_name.strip()
    audit.record(db, "user.profile_updated", actor=user, resource_type="user", resource_id=user.id, request=request)
    return _me(user)


@router.post("/change-password", response_model=Message)
def change_password(
    body: ChangePasswordRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Message:
    enforce(request, f"change-password:{user.id}", 5)
    if not verify_password(body.current_password, user.hashed_password):
        audit.record(
            db,
            "user.password_change_failed",
            actor=user,
            resource_type="user",
            resource_id=user.id,
            outcome="failure",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    user.hashed_password = hash_password(body.new_password)
    audit.record(db, "user.password_changed", actor=user, resource_type="user", resource_id=user.id, request=request)
    return Message(detail="Password updated")
