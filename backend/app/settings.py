import secrets
from functools import lru_cache
from typing import Literal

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
    jwt_expire_minutes: int = Field(default=720, gt=0)
    cors_origins: str = "http://localhost:3000"
    demo_mode: bool = False
    seed_demo_data: bool = False
    upload_dir: str = "./private_uploads"
    attachment_storage: Literal["filesystem", "database"] = "filesystem"
    max_upload_mb: int = Field(default=10, ge=1, le=50)
    escalation_token: SecretStr | None = None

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
            if self.database_url.startswith("sqlite"):
                raise ValueError("Production requires a PostgreSQL database")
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
    def demo_enabled(self) -> bool:
        return self.env != "production" and (self.demo_mode or self.seed_demo_data)


@lru_cache
def settings() -> Settings:
    return Settings()
