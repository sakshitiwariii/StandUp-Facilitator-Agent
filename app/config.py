from functools import lru_cache
from typing import Any, Literal

from pydantic import Field, PostgresDsn, RedisDsn, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Standup Agent API"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    secret_key: str = Field(..., min_length=32, description="JWT signing secret")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    database_url: PostgresDsn = Field(
        ...,
        description="Async driver URL, e.g. postgresql+asyncpg://user:pass@host:5432/db",
    )
    sync_database_url: PostgresDsn | None = Field(
        default=None,
        description="Sync URL for Celery; defaults to postgresql+psycopg2://...",
    )

    redis_url: RedisDsn = Field(default="redis://localhost:6379/0")

    celery_broker_url: str | None = Field(default=None)
    celery_result_backend: str | None = Field(default=None)

    ai_provider: Literal["openai", "gemini"] = "openai"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-1.5-flash"

    whatsapp_phone_number_id: str | None = None
    whatsapp_access_token: str | None = None
    whatsapp_api_version: str = "v21.0"
    # WhatsApp provider: "facebook" (WhatsApp Cloud API) or "twilio" (Twilio WhatsApp sandbox)
    whatsapp_provider: Literal["facebook", "twilio"] = "facebook"

    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_whatsapp_from: str | None = None

    github_webhook_secret: str | None = None
    slack_signing_secret: str | None = None

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8501", "http://127.0.0.1:8501"])

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        if v is None:
            return ["http://localhost:8501", "http://127.0.0.1:8501"]
        if isinstance(v, list):
            return [str(x) for x in v]
        if isinstance(v, str):
            import json

            s = v.strip()
            if s.startswith("["):
                return [str(x) for x in json.loads(s)]
            return [part.strip() for part in s.split(",") if part.strip()]
        return ["http://localhost:8501", "http://127.0.0.1:8501"]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolved_celery_broker(self) -> str:
        return self.celery_broker_url or str(self.redis_url)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolved_celery_backend(self) -> str:
        return self.celery_result_backend or str(self.redis_url)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolved_sync_database_url(self) -> str:
        if self.sync_database_url:
            return str(self.sync_database_url)
        u = str(self.database_url)
        if "+asyncpg" in u:
            return u.replace("+asyncpg", "+psycopg2", 1)
        return u


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
