"""One-time login codes stored in Redis."""

import pytest

from app.core.errors import CodeLockedError, InvalidCodeError
from app.modules.auth.codes import MAX_ATTEMPTS, LoginCodeStore

PHONE = "+998901234567"


@pytest.fixture
def store(redis) -> LoginCodeStore:
    return LoginCodeStore(redis, secret=b"s" * 32, ttl_sec=180)


async def test_code_works_once(store: LoginCodeStore) -> None:
    code = await store.issue(PHONE)
    assert len(code) == 6 and code.isdigit()
    await store.verify(PHONE, code)
    with pytest.raises(InvalidCodeError):
        await store.verify(PHONE, code)


async def test_wrong_code_is_rejected_and_real_code_still_works(store: LoginCodeStore) -> None:
    code = await store.issue(PHONE)
    wrong = "000000" if code != "000000" else "111111"
    with pytest.raises(InvalidCodeError):
        await store.verify(PHONE, wrong)
    await store.verify(PHONE, code)


async def test_new_code_replaces_previous(store: LoginCodeStore) -> None:
    first = await store.issue(PHONE)
    second = await store.issue(PHONE)
    if first != second:
        with pytest.raises(InvalidCodeError):
            await store.verify(PHONE, first)
    await store.verify(PHONE, second)


async def test_lock_after_too_many_wrong_attempts(store: LoginCodeStore) -> None:
    code = await store.issue(PHONE)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(MAX_ATTEMPTS - 1):
        with pytest.raises(InvalidCodeError):
            await store.verify(PHONE, wrong)
    with pytest.raises(CodeLockedError):
        await store.verify(PHONE, wrong)
    assert await store.is_locked(PHONE)
    # even the correct code is refused while locked
    with pytest.raises(CodeLockedError):
        await store.verify(PHONE, code)


async def test_phone_is_never_stored_in_redis_keys(store: LoginCodeStore, redis) -> None:
    await store.issue(PHONE)
    keys = list(await redis.keys("*"))
    assert keys and all("998901234567" not in k for k in keys)


async def test_codes_are_per_phone(store: LoginCodeStore) -> None:
    code = await store.issue(PHONE)
    with pytest.raises(InvalidCodeError):
        await store.verify("+998907654321", code)
