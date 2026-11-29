"""Configuration validation tests for required and production secrets."""

import pytest
from pydantic import ValidationError

from app.config import Settings


BASE_SETTINGS = {
    "db_host": "db.internal",
    "db_port": 5432,
    "db_name": "portal",
    "db_user": "portal_app",
    "db_password": "database-password-for-tests",
    "redis_host": "redis.internal",
    "redis_port": 6379,
    "redis_db": 0,
    "redis_password": "redis-password-for-tests",
    "jwt_secret": "a-test-jwt-signing-secret-that-is-long-enough",
}


def test_required_secret_missing_fails_validation():
    settings = {**BASE_SETTINGS}
    settings.pop("redis_password")

    with pytest.raises(ValidationError):
        Settings(_env_file=None, **settings)


def test_production_rejects_debug_mode():
    with pytest.raises(ValidationError, match="DEBUG must be false"):
        Settings(
            _env_file=None,
            **BASE_SETTINGS,
            api_env="production",
            debug=True,
            db_password="db-secret-" + "d" * 32,
            redis_password="redis-secret-" + "r" * 32,
            jwt_secret="jwt-secret-" + "j" * 32,
        )


def test_production_rejects_shared_secret_values():
    with pytest.raises(ValidationError, match="must be distinct"):
        Settings(
            _env_file=None,
            **BASE_SETTINGS,
            api_env="production",
            debug=False,
            db_password="same-production-secret-value-123456",
            redis_password="same-production-secret-value-123456",
            jwt_secret="jwt-production-secret-value-1234567890",
        )


def test_redis_url_percent_encodes_password():
    settings = Settings(
        _env_file=None,
        **{**BASE_SETTINGS, "redis_password": "redis:p@ss/word"},
    )

    assert settings.redis_url == "redis://:redis%3Ap%40ss%2Fword@redis.internal:6379/0"
