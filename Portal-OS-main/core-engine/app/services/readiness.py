"""Dependency checks used by the readiness endpoint."""

from time import perf_counter
from typing import Any

from sqlalchemy import text

from app.database import SessionLocal
from app.redis_client import redis_client


def check_database() -> dict[str, Any]:
    """Check database connectivity and report query latency in milliseconds."""
    started_at = perf_counter()
    db = None
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        latency_ms = round((perf_counter() - started_at) * 1000, 2)
        return {"status": "healthy", "latency_ms": latency_ms}
    except Exception as exc:
        return {"status": "unhealthy", "error": str(exc)}
    finally:
        if db is not None:
            db.close()


def check_redis() -> dict[str, Any]:
    """Check Redis connectivity."""
    try:
        redis_client.ping()
        return {"status": "healthy"}
    except Exception as exc:
        return {"status": "unhealthy", "error": str(exc)}
