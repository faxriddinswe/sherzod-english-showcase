"""JWT access tokens and password hashing."""

import uuid
from datetime import timedelta

import jwt
import pytest

from app.common.time import utcnow
from app.core.config import Settings
from app.core.errors import InvalidTokenError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_token_round_trip(settings: Settings) -> None:
    sid = uuid.uuid4()
    issued = create_access_token(
        settings, user_id=7, role="teacher", token_version=3, session_id=sid
    )
    claims = decode_access_token(settings, issued.token)
    assert (claims.user_id, claims.role, claims.ver, claims.sid) == (7, "teacher", 3, sid)
    assert issued.expires_in == settings.access_token_ttl_min * 60


def test_expired_token_is_rejected(settings: Settings) -> None:
    old = utcnow() - timedelta(hours=2)
    issued = create_access_token(settings, user_id=1, role="student", token_version=1, now=old)
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, issued.token)


def test_token_signed_with_another_secret_is_rejected(settings: Settings) -> None:
    other = Settings(_env_file=None, jwt_secret="y" * 40, env="test")  # type: ignore[call-arg]
    issued = create_access_token(other, user_id=1, role="student", token_version=1)
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, issued.token)


def test_wrong_audience_is_rejected(settings: Settings) -> None:
    issued = create_access_token(settings, user_id=1, role="student", token_version=1)
    payload = jwt.decode(issued.token, options={"verify_signature": False})
    payload["aud"] = "someone-else"
    forged = jwt.encode(payload, settings.jwt_secret_bytes, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, forged)


def test_non_access_token_type_is_rejected(settings: Settings) -> None:
    issued = create_access_token(settings, user_id=1, role="student", token_version=1)
    payload = jwt.decode(issued.token, options={"verify_signature": False})
    payload["typ"] = "refresh"
    forged = jwt.encode(payload, settings.jwt_secret_bytes, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, forged)


def test_alg_none_token_is_rejected(settings: Settings) -> None:
    issued = create_access_token(settings, user_id=1, role="student", token_version=1)
    payload = jwt.decode(issued.token, options={"verify_signature": False})
    unsigned = jwt.encode(payload, key=None, algorithm="none")  # type: ignore[arg-type]
    with pytest.raises(InvalidTokenError):
        decode_access_token(settings, unsigned)


def test_password_hash_and_verify() -> None:
    hashed = hash_password("correct horse")
    assert hashed.startswith("$argon2id$")
    assert verify_password("correct horse", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("anything", None)
    assert not verify_password("anything", "not-a-hash")
