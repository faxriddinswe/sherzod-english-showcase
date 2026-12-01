"""Fixed-window rate limiter."""

import pytest

from app.core.errors import RateLimitedError
from app.core.rate_limit import Limit, RateLimiter

LIMIT = Limit("test", 3, 60)


async def test_blocks_after_max_hits(redis) -> None:
    limiter = RateLimiter(redis)
    for _ in range(3):
        await limiter.hit(LIMIT, "1.2.3.4")
    assert await limiter.is_exhausted(LIMIT, "1.2.3.4")
    with pytest.raises(RateLimitedError) as info:
        await limiter.hit(LIMIT, "1.2.3.4")
    assert 0 < info.value.retry_after <= 60


async def test_identities_are_independent(redis) -> None:
    limiter = RateLimiter(redis)
    for _ in range(3):
        await limiter.hit(LIMIT, "a")
    await limiter.hit(LIMIT, "b")


async def test_reset_clears_the_window(redis) -> None:
    limiter = RateLimiter(redis)
    for _ in range(3):
        await limiter.hit(LIMIT, "a")
    await limiter.reset(LIMIT, "a")
    assert not await limiter.is_exhausted(LIMIT, "a")
    await limiter.hit(LIMIT, "a")


async def test_raw_identity_is_not_in_the_key(redis) -> None:
    await RateLimiter(redis).hit(LIMIT, "+998901234567")
    keys = list(await redis.keys("*"))
    assert keys and all("998901234567" not in k for k in keys)
