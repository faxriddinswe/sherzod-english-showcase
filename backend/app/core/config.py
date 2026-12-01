from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_WEAK_SECRETS = {"", "changeme", "secret", "change-me", "dev", "development"}
_DEV_FALLBACK_SECRET = "dev-only-insecure-jwt-secret-do-not-use-in-prod"


class Settings(BaseSettings):
    # The repository root .env is shared by backend and frontend; backend/.env (if any) wins.
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), extra="ignore", case_sensitive=False
    )

    env: Literal["development", "production", "test"] = "development"
    app_domain: str = "localhost"
    app_name: str = Field(default="Sherzod English", min_length=2, max_length=80)
    public_base_url: str = "http://localhost:5173"
    webapp_url: str = "http://localhost:5173"
    dev_cors_origin: str = "http://localhost:5173"

    database_url: str = "postgresql+asyncpg://english:english@localhost:55432/english"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: SecretStr = SecretStr("")
    jwt_issuer: str = "english-assistant"
    jwt_audience: str = "english-assistant-web"
    access_token_ttl_min: int = Field(default=15, ge=1, le=60)
    refresh_ttl_days_student: int = Field(default=30, ge=1, le=365)
    refresh_ttl_days_teacher: int = Field(default=14, ge=1, le=365)

    telegram_bot_token: SecretStr = SecretStr("")
    telegram_bot_username: str = ""
    telegram_webhook_secret: SecretStr = SecretStr("")
    bot_mode: Literal["polling", "webhook"] = "polling"
    initdata_max_age_sec: int = Field(default=86400, ge=60)
    otp_ttl_sec: int = Field(default=180, ge=30, le=900)

    teacher_phone: str = ""
    teacher_full_name: str = ""
    teacher_public_phone: str = ""

    # Web Push (VAPID): base64url raw 32-byte P-256 private key; empty disables push.
    vapid_private_key: SecretStr = SecretStr("")

    log_level: str = "INFO"
    task_queue_name: str = "english:tasks"

    @field_validator("telegram_bot_username")
    @classmethod
    def _strip_at(cls, value: str) -> str:
        # "@my_bot" and "my_bot" both work; links need the bare username (t.me/my_bot).
        return value.strip().removeprefix("@")

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def secure_cookies(self) -> bool:
        return self.is_production

    @property
    def jwt_secret_bytes(self) -> bytes:
        secret = self.jwt_secret.get_secret_value()
        if not secret and not self.is_production:
            # Development/test fallback only; production refuses to start without a secret.
            secret = _DEV_FALLBACK_SECRET
        return secret.encode()

    @property
    def bot_link(self) -> str:
        return f"https://t.me/{self.telegram_bot_username}"

    @model_validator(mode="after")
    def _check_production_secrets(self) -> Self:
        if not self.is_production:
            return self
        problems: list[str] = []
        secret = self.jwt_secret.get_secret_value()
        if len(secret.encode()) < 32 or secret.lower() in _WEAK_SECRETS:
            problems.append("JWT_SECRET must be at least 32 random bytes")
        webhook_secret = self.telegram_webhook_secret.get_secret_value()
        if len(webhook_secret) < 16 or webhook_secret.lower() in _WEAK_SECRETS:
            problems.append("TELEGRAM_WEBHOOK_SECRET is required (16+ chars) in production")
        if not self.telegram_bot_token.get_secret_value():
            problems.append("TELEGRAM_BOT_TOKEN is required in production")
        if not self.telegram_bot_username:
            problems.append("TELEGRAM_BOT_USERNAME is required in production")
        if not self.webapp_url.startswith("https://"):
            problems.append("WEBAPP_URL must be https in production")
        if problems:
            raise ValueError("; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
