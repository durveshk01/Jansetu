import os
import secrets
from datetime import date
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_KEY = "dev-only-change-this-secret-before-deployment"


def normalize_database_url(value: str) -> str:
    scheme, separator, rest = value.partition("://")
    if separator and scheme in {"postgres", "postgresql"}:
        return "postgresql+psycopg://" + rest
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)
    env: Literal["development", "test", "demo", "production"] = "development"
    database_url: str = "sqlite:///./jansetu.db"
    secret_key: SecretStr = SecretStr("")
    jwt_expire_minutes: int = Field(default=720, gt=0, le=10080)
    cors_origins: str = "http://localhost:3000"
    demo_mode: bool = False
    seed_demo_data: bool = False
    upload_dir: str = "./private_uploads"
    attachment_storage: Literal["filesystem", "database"] = "filesystem"
    max_upload_mb: int = Field(default=10, ge=1, le=50)
    escalation_token: SecretStr | None = None
    sla_category_hours: dict[str, Annotated[int, Field(ge=1, le=8760)]] = Field(
        default_factory=dict
    )
    sla_department_hours: dict[str, Annotated[int, Field(ge=1, le=8760)]] = Field(
        default_factory=dict
    )
    sla_holidays: set[date] = Field(default_factory=set)
    resend_api_key: SecretStr | None = None
    notification_from: str = ""

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        self.database_url = normalize_database_url(self.database_url)
        if self.env == "production":
            secret = self.secret_key.get_secret_value()
            if len(secret) < 32 or secret in {
                DEV_KEY,
                "replace-with-a-long-random-secret",
                "local-demo-replace-before-deploy",
            }:
                raise ValueError(
                    "Production requires a privately generated SECRET_KEY of at least 32 characters"
                )
            if self.demo_mode or self.seed_demo_data:
                raise ValueError("Demo data is disabled in production")
            if not self.database_url.startswith("postgresql+psycopg://"):
                raise ValueError("Production requires a PostgreSQL database")
            if self.attachment_storage == "filesystem" and (
                os.getenv("VERCEL") or os.getenv("RENDER")
            ):
                raise ValueError("Use database evidence storage on ephemeral hosting")
            if any(
                not origin.strip().startswith("https://") or "*" in origin
                for origin in self.cors_origins.split(",")
            ):
                raise ValueError("Production requires explicit HTTPS CORS origins")
        elif (
            not self.secret_key.get_secret_value()
            or self.secret_key.get_secret_value() == DEV_KEY
        ):
            self.secret_key = SecretStr(
                secrets.token_urlsafe(48)
                if self.env == "demo" or (self.demo_enabled and self.env != "test")
                else DEV_KEY
            )
        return self

    @property
    def upload_limit_mb(self) -> int:
        host_limit = 4 if os.getenv("VERCEL") else self.max_upload_mb
        return min(
            self.max_upload_mb, host_limit, 2 if self.demo_enabled else host_limit
        )

    @property
    def email_enabled(self) -> bool:
        return bool(
            self.resend_api_key and self.notification_from and not self.demo_enabled
        )

    @property
    def demo_enabled(self) -> bool:
        return self.env != "production" and (self.demo_mode or self.seed_demo_data)


@lru_cache
def settings() -> Settings:
    return Settings()
