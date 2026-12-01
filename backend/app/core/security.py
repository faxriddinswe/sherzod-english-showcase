"""JWT access tokens and teacher password hashing."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.common.time import utcnow
from app.core.config import Settings
from app.core.errors import InvalidTokenError

JWT_ALGORITHM = "HS256"
TOKEN_TYPE_ACCESS = "access"


@dataclass(frozen=True, slots=True)
class AccessClaims:
    user_id: int
    role: str
    ver: int
    sid: uuid.UUID | None


@dataclass(frozen=True, slots=True)
class IssuedAccessToken:
    token: str
    expires_in: int


def create_access_token(
    settings: Settings,
    *,
    user_id: int,
    role: str,
    token_version: int,
    session_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> IssuedAccessToken:
    issued_at = now or utcnow()
    ttl = timedelta(minutes=settings.access_token_ttl_min)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "ver": token_version,
        "iat": int(issued_at.timestamp()),
        "exp": int((issued_at + ttl).timestamp()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "typ": TOKEN_TYPE_ACCESS,
    }
    if session_id is not None:
        payload["sid"] = str(session_id)
    token = jwt.encode(payload, settings.jwt_secret_bytes, algorithm=JWT_ALGORITHM)
    return IssuedAccessToken(token=token, expires_in=int(ttl.total_seconds()))


def decode_access_token(settings: Settings, token: str) -> AccessClaims:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_bytes,
            algorithms=[JWT_ALGORITHM],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError() from exc
    if payload.get("typ") != TOKEN_TYPE_ACCESS:
        raise InvalidTokenError()
    try:
        user_id = int(payload["sub"])
        ver = int(payload["ver"])
        role = str(payload["role"])
        sid_raw = payload.get("sid")
        sid = uuid.UUID(str(sid_raw)) if sid_raw is not None else None
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidTokenError() from exc
    return AccessClaims(user_id=user_id, role=role, ver=ver, sid=sid)


@lru_cache
def _password_hasher() -> PasswordHash:
    return PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    return _password_hasher().hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Constant-ish time: an unknown user still pays for one Argon2 verification."""
    hasher = _password_hasher()
    if password_hash is None:
        hasher.verify(password, _dummy_hash())
        return False
    try:
        return hasher.verify(password, password_hash)
    except Exception:  # malformed hash in DB
        return False


@lru_cache
def _dummy_hash() -> str:
    return _password_hasher().hash("dummy-password-for-timing")
