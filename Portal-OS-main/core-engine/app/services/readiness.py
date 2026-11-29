"""Dependency checks used by the readiness endpoint."""

import logging
from time import perf_counter
from typing import Any

from sqlalchemy import text

from app.database import SessionLocal
from app.redis_client import redis_client

logger = logging.getLogger(__name__)


def check_database() -> dict[str, Any]:
    """Check PostgreSQL connectivity and return latency or failure reason."""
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
        result = {
            "status": "unhealthy",
            "latency_ms": round((perf_counter() - started_at) * 1000, 2),
            "error": str(exc),
        }
        logger.warning(
            "Dependency readiness check failed",
            extra={
                "event": "dependency_readiness_failure",
                "dependency": "database",
                "failure_reason": str(exc),
                "latency_ms": result["latency_ms"],
            },
        )
        return result
    finally:
        if db is not None:
            db.close()


def check_redis() -> dict[str, Any]:
    """Check Redis connectivity and return latency or failure reason."""
    started_at = perf_counter()
    try:
        redis_client.ping()
        return {
            "status": "healthy",
            "latency_ms": round((perf_counter() - started_at) * 1000, 2),
        }
    except Exception as exc:
        result = {
            "status": "unhealthy",
            "latency_ms": round((perf_counter() - started_at) * 1000, 2),
            "error": str(exc),
        }
        logger.warning(
            "Dependency readiness check failed",
            extra={
                "event": "dependency_readiness_failure",
                "dependency": "redis",
                "failure_reason": str(exc),
                "latency_ms": result["latency_ms"],
            },
        )
        return result
