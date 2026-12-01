"""Fixed-window rate limits in Redis.

Identities (IP, phone, Telegram id) are hashed before they become part of a key, so Redis
never stores raw phone numbers.
"""

import hashlib
from dataclasses import dataclass

from redis.asyncio import Redis

from app.core.errors import RateLimitedError


@dataclass(frozen=True, slots=True)
class Limit:
    name: str
    max_hits: int
    window_sec: int


class Limits:
    APPLICATION_IP = Limit("app_ip", 5, 3600)
    # Up to 5 login code requests per phone per 15 minutes; a successful login resets it.
    CODE_REQUEST_PHONE = Limit("code_req_phone_15m", 5, 900)
    CODE_REQUEST_IP = Limit("code_req_ip", 20, 3600)
    CODE_VERIFY_IP = Limit("code_verify_ip", 10, 900)
    PASSWORD_IP = Limit("pwd_ip", 5, 900)
    PASSWORD_PHONE = Limit("pwd_phone", 5, 900)
    TELEGRAM_AUTH_IP = Limit("tg_auth_ip", 30, 60)
    BOT_CONTACT = Limit("bot_contact", 5, 3600)
    BOT_START = Limit("bot_start", 20, 3600)


def _identity_key(limit: Limit, identity: str) -> str:
    digest = hashlib.sha256(identity.encode()).hexdigest()[:24]
    return f"rl:{limit.name}:{digest}"


class RateLimiter:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def hit(self, limit: Limit, identity: str) -> None:
        """Count one hit; raise ``RateLimitedError`` when the window is exhausted."""
        key = _identity_key(limit, identity)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, limit.window_sec, nx=True)
            count, _ = await pipe.execute()
        if int(count) > limit.max_hits:
            ttl = await self._redis.ttl(key)
            raise RateLimitedError(retry_after=ttl if ttl > 0 else limit.window_sec)

    async def is_exhausted(self, limit: Limit, identity: str) -> bool:
        value = await self._redis.get(_identity_key(limit, identity))
        return value is not None and int(value) >= limit.max_hits

    async def reset(self, limit: Limit, identity: str) -> None:
        await self._redis.delete(_identity_key(limit, identity))
