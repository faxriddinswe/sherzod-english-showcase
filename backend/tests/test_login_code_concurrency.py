"""Concurrency guarantees of the one-time login code store."""

import asyncio

import pytest
from fakeredis import aioredis as fake_aioredis
from redis.asyncio.client import Pipeline

from app.core.errors import CodeLockedError, InvalidCodeError
from app.modules.auth.codes import LOCK_SECONDS, MAX_ATTEMPTS, LoginCodeStore

PHONE = "+998901112233"


class LatencyRedis(fake_aioredis.FakeRedis):
    """fakeredis answers without yielding; a real Redis round trip lets other tasks run."""

    async def execute_command(self, *args, **options):  # type: ignore[no-untyped-def]
        await asyncio.sleep(0)
        return await super().execute_command(*args, **options)


@pytest.fixture(autouse=True)
def pipeline_latency(monkeypatch: pytest.MonkeyPatch) -> None:
    """Also yield inside WATCH-mode pipeline commands so transactions really interleave."""
    original = Pipeline.immediate_execute_command

    async def slow(self, *args, **options):  # type: ignore[no-untyped-def]
        await asyncio.sleep(0)
        return await original(self, *args, **options)

    monkeypatch.setattr(Pipeline, "immediate_execute_command", slow)


def make_store() -> LoginCodeStore:
    redis = LatencyRedis(decode_responses=True)
    return LoginCodeStore(redis, b"test-secret-" + b"x" * 32, ttl_sec=180)


async def outcomes(store: LoginCodeStore, codes: list[str]) -> list[str]:
    async def one(code: str) -> str:
        try:
            await store.verify(PHONE, code)
        except InvalidCodeError:
            return "invalid"
        except CodeLockedError:
            return "locked"
        return "ok"

    return list(await asyncio.gather(*(one(c) for c in codes)))


@pytest.mark.parametrize("parallel", [2, 5, 10])
async def test_correct_code_is_consumed_exactly_once_under_concurrency(parallel: int) -> None:
    store = make_store()
    code = await store.issue(PHONE)
    results = await outcomes(store, [code] * parallel)
    assert results.count("ok") == 1
    assert results.count("invalid") == parallel - 1
    with pytest.raises(InvalidCodeError):
        await store.verify(PHONE, code)


async def test_concurrent_wrong_codes_count_every_attempt_and_lock() -> None:
    store = make_store()
    code = await store.issue(PHONE)
    wrong = "000000" if code != "000000" else "111111"
    results = await outcomes(store, [wrong] * (MAX_ATTEMPTS * 2))
    assert "ok" not in results
    assert results.count("locked") >= MAX_ATTEMPTS + 1
    assert await store.is_locked(PHONE)
    with pytest.raises(CodeLockedError):
        await store.verify(PHONE, code)
    ttl = await store._redis.ttl(store._lock_key(PHONE))
    assert 0 < ttl <= LOCK_SECONDS


async def test_attempt_limit_is_preserved_sequentially() -> None:
    store = make_store()
    code = await store.issue(PHONE)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(MAX_ATTEMPTS - 1):
        with pytest.raises(InvalidCodeError):
            await store.verify(PHONE, wrong)
    with pytest.raises(CodeLockedError):
        await store.verify(PHONE, wrong)
    with pytest.raises(CodeLockedError):
        await store.verify(PHONE, code)


async def test_mixed_correct_and_wrong_codes_never_double_succeed() -> None:
    store = make_store()
    code = await store.issue(PHONE)
    wrong = "000000" if code != "000000" else "111111"
    results = await outcomes(store, [code, wrong, code, wrong, code])
    assert results.count("ok") <= 1
