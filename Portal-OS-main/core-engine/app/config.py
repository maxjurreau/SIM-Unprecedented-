"""Environment-driven application settings.

Database, Redis, and JWT credentials are required at startup; no secret values
are supplied by code defaults. Copy the repository's .env.example to .env for
local Docker Compose development and replace its development-only secrets.
"""

import logging
from typing import Annotated

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    api_env: str = "development"
    debug: bool = False
    log_level: str = "info"

    # Required service connection settings. Intentionally no credential defaults.
    db_host: Annotated[str, Field(min_length=1)]
    db_port: Annotated[int, Field(gt=0, le=65535)]
    db_name: Annotated[str, Field(min_length=1)]
    db_user: Annotated[str, Field(min_length=1)]
    db_password: SecretStr

    redis_host: Annotated[str, Field(min_length=1)]
    redis_port: Annotated[int, Field(gt=0, le=65535)]
    redis_db: Annotated[int, Field(ge=0)]

    # A JWT secret must be supplied by the environment and be at least 32 chars.
    jwt_secret: Annotated[SecretStr, Field(min_length=32)]
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: Annotated[int, Field(gt=0)] = 24
    jwt_refresh_expiration_days: Annotated[int, Field(gt=0)] = 30

    # CORS
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # API
    api_title: str = "Portal-OS API"
    api_version: str = "0.1.0"
    api_description: str = (
        "Enterprise platform with core engine, identity physics, and governance"
    )

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        """Refuse debug mode in production and obvious development JWT secrets."""
        if self.api_env.lower() == "production":
            if self.debug:
                raise ValueError("DEBUG must be false when API_ENV=production")
            if "local-only" in self.jwt_secret.get_secret_value().lower():
                raise ValueError("JWT_SECRET must be replaced for production")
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
        """Construct the Redis connection URL."""
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    def configure_logging(self) -> None:
        """Configure application logging."""
        logging.basicConfig(
            level=getattr(logging, self.log_level.upper(), logging.INFO),
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )


# Instantiation validates all required settings during application import/startup.
settings = Settings()
