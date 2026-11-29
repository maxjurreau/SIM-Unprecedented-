"""Dependency checks used by the readiness endpoint."""

import logging
from pathlib import Path
from secrets import token_urlsafe
from time import perf_counter
from typing import Any

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.database import SessionLocal
from app.redis_client import redis_client

logger = logging.getLogger(__name__)
ALEMBIC_CONFIG = Path(__file__).resolve().parents[2] / "alembic.ini"


def check_database() -> dict[str, Any]:
    """Check PostgreSQL connectivity and report latency or failure reason."""
    started_at = perf_counter()
    db = None
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "latency_ms": round((perf_counter() - started_at) * 1000, 2),
        }
    except Exception as exc:
        latency_ms = round((perf_counter() - started_at) * 1000, 2)
        logger.warning(
            "Dependency readiness check failed",
            extra={
                "event": "dependency_readiness_failure",
                "dependency": "database",
                "failure_reason": str(exc),
                "latency_ms": latency_ms,
            },
        )
        return {"status": "unhealthy", "latency_ms": latency_ms, "error": str(exc)}
    finally:
        if db is not None:
            db.close()


def check_schema_version() -> dict[str, Any]:
    """Verify the database is migrated to the current Alembic head revision."""
    started_at = perf_counter()
    db = None
    try:
        config = Config(str(ALEMBIC_CONFIG))
        expected_versions = set(ScriptDirectory.from_config(config).get_heads())
        if not expected_versions:
            raise RuntimeError("No Alembic migration heads are configured")

        db = SessionLocal()
        result = db.execute(text("SELECT version_num FROM alembic_version"))
        current_versions = set(result.scalars().all())
        latency_ms = round((perf_counter() - started_at) * 1000, 2)

        if current_versions != expected_versions:
            return {
                "status": "unhealthy",
                "latency_ms": latency_ms,
                "current_versions": sorted(current_versions),
                "expected_versions": sorted(expected_versions),
                "error": "Database schema version does not match Alembic heads",
            }

        return {
            "status": "healthy",
            "latency_ms": latency_ms,
            "current_versions": sorted(current_versions),
            "expected_versions": sorted(expected_versions),
        }
    except Exception as exc:
        latency_ms = round((perf_counter() - started_at) * 1000, 2)
        logger.warning(
            "Schema version readiness check failed",
            extra={
                "event": "schema_version_readiness_failure",
                "failure_reason": str(exc),
                "latency_ms": latency_ms,
            },
        )
        return {"status": "unhealthy", "latency_ms": latency_ms, "error": str(exc)}
    finally:
        if db is not None:
            db.close()


def check_redis() -> dict[str, Any]:
    """Check Redis with PING and a temporary SET/GET/DELETE round trip."""
    started_at = perf_counter()
    key = f"portal-os:readiness:{token_urlsafe(18)}"
    expected_value = token_urlsafe(18)
    key_created = False
    failure: str | None = None

    try:
        redis_client.ping()
        set_result = redis_client.set(key, expected_value, ex=30)
        if not set_result:
            raise RuntimeError("Redis SET did not confirm the temporary key write")
        key_created = True

        if redis_client.get(key) != expected_value:
            raise RuntimeError("Redis GET returned an unexpected value")
    except Exception as exc:
        failure = str(exc)
    finally:
        if key_created:
            try:
                deleted_count = redis_client.delete(key)
                if deleted_count != 1 and failure is None:
                    failure = "Redis DELETE did not remove the temporary key"
            except Exception as exc:
                if failure is None:
                    failure = f"Redis DELETE failed: {exc}"

    latency_ms = round((perf_counter() - started_at) * 1000, 2)
    if failure is not None:
        logger.warning(
            "Dependency readiness check failed",
            extra={
                "event": "dependency_readiness_failure",
                "dependency": "redis",
                "failure_reason": failure,
                "latency_ms": latency_ms,
            },
        )
        return {"status": "unhealthy", "latency_ms": latency_ms, "error": failure}

    return {"status": "healthy", "latency_ms": latency_ms}
