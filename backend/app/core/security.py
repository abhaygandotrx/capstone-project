"""Password hashing (bcrypt), JWT issuing/validation, and symmetric encryption for stored tokens."""

import base64
import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

TokenType = Literal["access", "refresh"]


# ── Passwords ────────────────────────────────────────────────
def hash_password(password: str) -> str:
    # bcrypt only uses the first 72 bytes; pre-hash to keep long passphrases meaningful.
    digest = base64.b64encode(hashlib.sha256(password.encode()).digest())
    return bcrypt.hashpw(digest, bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    digest = base64.b64encode(hashlib.sha256(password.encode()).digest())
    try:
        return bcrypt.checkpw(digest, hashed.encode())
    except ValueError:
        return False


# ── JWT ──────────────────────────────────────────────────────
def create_token(subject: str, token_type: TokenType, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    lifetimes = {"access": settings.access_token_expire_minutes, "refresh": settings.refresh_token_expire_minutes}
    minutes = lifetimes[token_type]
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
        "jti": uuid.uuid4().hex,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "type"]},
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


# ── Encryption at rest for third-party tokens ───────────────
def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.token_encryption_key
    if not key:
        if settings.environment in ("production", "staging"):
            raise RuntimeError("TOKEN_ENCRYPTION_KEY is required")
        # Development fallback: derive a key from the JWT secret so local demos work without extra setup.
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.jwt_secret_key.encode()).digest()).decode()
    return Fernet(key.encode())


def encrypt_secret(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Stored secret could not be decrypted — was TOKEN_ENCRYPTION_KEY rotated?") from exc


def mask_secret(value: str, visible: int = 4) -> str:
    if not value:
        return ""
    return "•" * 8 + value[-visible:]
