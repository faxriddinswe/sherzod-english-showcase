import pytest
from fakeredis import FakeAsyncRedis

from app.core.config import Settings

BOT_TOKEN = "123456:TEST-token-not-real"


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, jwt_secret="x" * 40, env="test")  # type: ignore[call-arg]


@pytest.fixture
async def redis():
    client = FakeAsyncRedis(decode_responses=True)
    yield client
    await client.flushall()
    await client.aclose()
