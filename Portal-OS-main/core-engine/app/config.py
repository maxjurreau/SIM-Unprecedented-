"""Environment-driven application settings with required secret validation."""

import logging
from typing import Annotated
from urllib.parse import quote

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Application settings sourced from the process environment or local .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    api_env: str = "development"
    debug: bool = False
    log_level: str = "info"

    db_host: Annotated[str, Field(min_length=1)]
    db_port: Annotated[int, Field(gt=0, le=65535)]
    db_name: Annotated[str, Field(min_length=1)]
    db_user: Annotated[str, Field(min_length=1)]
    db_password: Annotated[SecretStr, Field(min_length=1)]

    redis_host: Annotated[str, Field(min_length=1)]
    redis_port: Annotated[int, Field(gt=0, le=65535)]
    redis_db: Annotated[int, Field(ge=0)]
    redis_password: Annotated[SecretStr, Field(min_length=1)]

    jwt_secret: Annotated[SecretStr, Field(min_length=32)]
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: Annotated[int, Field(gt=0)] = 24
    jwt_refresh_expiration_days: Annotated[int, Field(gt=0)] = 30

    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    api_title: str = "Portal-OS API"
    api_version: str = "0.1.0"
    api_description: str = (
        "Enterprise platform with core engine, identity physics, and governance"
    )

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Require strong, distinct production secrets and disable debug mode."""
        if self.api_env.lower() != "production":
            return self

        if self.debug:
            raise ValueError("DEBUG must be false when API_ENV=production")

        secrets = {
            "DB_PASSWORD": self.db_password.get_secret_value(),
            "REDIS_PASSWORD": self.redis_password.get_secret_value(),
            "JWT_SECRET": self.jwt_secret.get_secret_value(),
        }
        forbidden_markers = ("example", "change-me", "change_this", "replace-me")
        for name, value in secrets.items():
            if len(value) < 32:
                raise ValueError(f"{name} must be at least 32 characters in production")
            if any(marker in value.lower() for marker in forbidden_markers):
                raise ValueError(f"{name} must not contain a placeholder value")

        if len(set(secrets.values())) != len(secrets):
            raise ValueError("DB_PASSWORD, REDIS_PASSWORD, and JWT_SECRET must be distinct")

        return self

    @property
    def database_url(self) -> URL:
        """Build a safely escaped PostgreSQL SQLAlchemy URL."""
        return URL.create(
            drivername="postgresql+psycopg2",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    @property
    def redis_url(self) -> str:
        """Build a Redis URL with a percent-encoded password."""
        password = quote(self.redis_password.get_secret_value(), safe="")
        return f"redis://:{password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"

    def configure_logging(self) -> None:
        """Configure application logging without emitting settings or secrets."""
        logging.basicConfig(
            level=getattr(logging, self.log_level.upper(), logging.INFO),
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )


# Settings() validates required secrets during import, so the app fails closed.
settings = Settings()
