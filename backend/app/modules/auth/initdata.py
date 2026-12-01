"""Telegram Mini App ``initData`` verification.

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import parse_qsl, urlencode

from app.common.time import utcnow
from app.core.errors import InitDataExpiredError, InvalidInitDataError

MAX_INIT_DATA_LENGTH = 4096
MAX_CLOCK_SKEW_SEC = 300


@dataclass(frozen=True, slots=True)
class InitDataUser:
    id: int
    username: str | None
    first_name: str | None


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def sign_init_data(fields: dict[str, str], bot_token: str) -> str:
    """Build a signed ``initData`` string (used by tests and local tooling)."""
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    digest = hmac.new(_secret_key(bot_token), check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


def verify_init_data(
    init_data: str, *, bot_token: str, max_age_sec: int, now: datetime | None = None
) -> InitDataUser:
    if not init_data or len(init_data) > MAX_INIT_DATA_LENGTH or not bot_token:
        raise InvalidInitDataError()
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise InvalidInitDataError() from exc

    fields: dict[str, str] = {}
    for key, value in pairs:
        if key in fields:  # duplicated keys are never produced by Telegram
            raise InvalidInitDataError()
        fields[key] = value

    received_hash = fields.pop("hash", None)
    if not received_hash:
        raise InvalidInitDataError()

    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    expected = hmac.new(_secret_key(bot_token), check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise InvalidInitDataError()

    try:
        auth_date = int(fields["auth_date"])
        user_raw = json.loads(fields["user"])
        user_id = int(user_raw["id"])
    except (KeyError, ValueError, TypeError) as exc:
        raise InvalidInitDataError() from exc

    current = int((now or utcnow()).timestamp())
    age = current - auth_date
    if age < -MAX_CLOCK_SKEW_SEC:
        raise InvalidInitDataError()
    if age > max_age_sec:
        raise InitDataExpiredError()

    username = user_raw.get("username")
    first_name = user_raw.get("first_name")
    return InitDataUser(
        id=user_id,
        username=str(username)[:64] if username else None,
        first_name=str(first_name)[:100] if first_name else None,
    )
