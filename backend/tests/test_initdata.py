"""Telegram Mini App initData verification."""

import json
from datetime import timedelta

import pytest

from app.common.time import utcnow
from app.core.errors import InitDataExpiredError, InvalidInitDataError
from app.modules.auth.initdata import sign_init_data, verify_init_data
from tests.conftest import BOT_TOKEN


def make(user_id: int = 42, *, age_sec: int = 0, token: str = BOT_TOKEN) -> str:
    fields = {
        "auth_date": str(int(utcnow().timestamp()) - age_sec),
        "query_id": "AAHexample",
        "user": json.dumps({"id": user_id, "first_name": "Ali", "username": "ali_v"}),
    }
    return sign_init_data(fields, token)


def verify(init_data: str, max_age_sec: int = 3600):
    return verify_init_data(init_data, bot_token=BOT_TOKEN, max_age_sec=max_age_sec)


def test_valid_init_data_returns_user() -> None:
    user = verify(make(42))
    assert (user.id, user.username, user.first_name) == (42, "ali_v", "Ali")


def test_signature_from_another_bot_is_rejected() -> None:
    with pytest.raises(InvalidInitDataError):
        verify(make(token="999:other-bot"))


def test_tampered_field_is_rejected() -> None:
    forged = make(42).replace("%22id%22%3A+42", "%22id%22%3A+1")
    assert forged != make(42)
    with pytest.raises(InvalidInitDataError):
        verify(forged)


def test_expired_init_data_is_distinguished_from_invalid() -> None:
    with pytest.raises(InitDataExpiredError):
        verify(make(age_sec=7200), max_age_sec=3600)


def test_auth_date_far_in_the_future_is_rejected() -> None:
    with pytest.raises(InvalidInitDataError):
        verify(make(age_sec=-3600))


@pytest.mark.parametrize("raw", ["", "hash=abc", "a=1&a=2&hash=x", "x" * 5000])
def test_malformed_input_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidInitDataError):
        verify(raw)


def test_expiry_boundary_uses_injected_clock() -> None:
    init_data = make(age_sec=100)
    now = utcnow() + timedelta(seconds=50)
    user = verify_init_data(init_data, bot_token=BOT_TOKEN, max_age_sec=200, now=now)
    assert user.id == 42
