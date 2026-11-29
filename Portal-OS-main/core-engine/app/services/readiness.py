"""Dependency checks used by the readiness endpoint."""

import logging
from secrets import token_urlsafe
from time import perf_counter
from typing import Any

from sqlalchemy import text

from app.database import SessionLocal
from app.redis_client import redis_client

logger = logging.getLogger(__name__)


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


def check_redis() -> dict[str, Any]:
    """Validate Redis PING and temporary SET/GET/DELETE operations.

    A unique key is used for each probe and has a TTL as a safety net. Cleanup
    is attempted after a successful SET even if GET or value verification fails.
    The returned latency covers the complete probe, including cleanup.
    """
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

        actual_value = redis_client.get(key)
        if actual_value != expected_value:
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
