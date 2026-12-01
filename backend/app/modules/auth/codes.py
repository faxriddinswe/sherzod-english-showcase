"""One-time login codes delivered to the user's linked Telegram chat.

Redis layout (keys use a hash of the phone, never the phone itself):
- ``otp:<h>``      hash {"h": HMAC(code), "a": attempts}, TTL = OTP_TTL_SEC
- ``otp_lock:<h>`` set for 15 minutes after the 5th wrong attempt
"""

from redis.asyncio import Redis
from redis.exceptions import WatchError

from app.common.tokens import (
    constant_time_equals,
    generate_numeric_code,
    hmac_sha256_hex,
    sha256_hex,
)
from app.core.errors import CodeLockedError, InvalidCodeError

MAX_ATTEMPTS = 5
LOCK_SECONDS = 15 * 60
MAX_TRANSACTION_RETRIES = 32


class LoginCodeStore:
    def __init__(self, redis: Redis, secret: bytes, ttl_sec: int) -> None:
        self._redis = redis
        self._secret = secret
        self._ttl = ttl_sec

    @staticmethod
    def _key(phone: str) -> str:
        return f"otp:{sha256_hex(phone)[:32]}"

    @staticmethod
    def _lock_key(phone: str) -> str:
        return f"otp_lock:{sha256_hex(phone)[:32]}"

    def _digest(self, phone: str, code: str) -> str:
        return hmac_sha256_hex(self._secret, f"{phone}:{code}")

    async def is_locked(self, phone: str) -> bool:
        return bool(await self._redis.exists(self._lock_key(phone)))

    async def issue(self, phone: str) -> str:
        """Create a fresh code (replacing any previous one) and return it."""
        code = generate_numeric_code(6)
        key = self._key(phone)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.delete(key)
            pipe.hset(key, mapping={"h": self._digest(phone, code), "a": 0})
            pipe.expire(key, self._ttl)
            await pipe.execute()
        return code

    async def verify(self, phone: str, code: str) -> None:
        """Consume the code or raise ``InvalidCodeError`` / ``CodeLockedError``.

        Check, attempt counting and consumption run as one optimistic Redis transaction
        (WATCH/MULTI): concurrent calls can never consume the same code twice or skip
        an attempt. A transaction that lost the race is retried on fresh state.
        """
        key, lock_key = self._key(phone), self._lock_key(phone)
        digest = self._digest(phone, code)
        async with self._redis.pipeline(transaction=True) as pipe:
            for _ in range(MAX_TRANSACTION_RETRIES):
                try:
                    await pipe.watch(key, lock_key)
                    locked = bool(await pipe.exists(lock_key))
                    stored, raw_attempts = await pipe.hmget(key, ["h", "a"])
                    attempts = int(raw_attempts or 0) + 1
                    matched = stored is not None and constant_time_equals(str(stored), digest)
                    pipe.multi()  # type: ignore[no-untyped-call]
                    # Every decision, read-only ones included, is confirmed by EXEC: if a
                    # watched key changed meanwhile, EXEC fails and the state is re-read.
                    outcome: type[Exception] | None
                    if locked:
                        pipe.exists(lock_key)
                        outcome = CodeLockedError
                    elif stored is None:
                        pipe.exists(key)
                        outcome = InvalidCodeError
                    elif matched and attempts <= MAX_ATTEMPTS:
                        pipe.delete(key)
                        outcome = None
                    elif attempts >= MAX_ATTEMPTS:
                        pipe.delete(key)
                        pipe.set(lock_key, "1", ex=LOCK_SECONDS)
                        outcome = CodeLockedError
                    else:
                        pipe.hset(key, "a", attempts)
                        outcome = InvalidCodeError
                    await pipe.execute()
                except WatchError:
                    continue
                if outcome is not None:
                    raise outcome()
                return
        # Persistent contention: fail closed rather than risk a double consumption.
        raise InvalidCodeError()
