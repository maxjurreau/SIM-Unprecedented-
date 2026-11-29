"""Tests for liveness and dependency-backed readiness endpoints."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    """Create a test client for the application."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.unit
def test_health_endpoint_is_liveness_only(client):
    """Liveness remains successful without consulting external dependencies."""
    with (
        patch("app.main.check_database", side_effect=AssertionError("must not run")),
        patch("app.main.check_redis", side_effect=AssertionError("must not run")),
    ):
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.unit
def test_ready_endpoint_healthy_dependencies_return_200(client):
    database = {"status": "healthy", "latency_ms": 1.25}
    redis = {"status": "healthy", "latency_ms": 0.42}

    with (
        patch("app.main.check_database", return_value=database),
        patch("app.main.check_redis", return_value=redis),
    ):
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "ready": True,
        "checks": {"database": database, "redis": redis},
    }
    assert response.json()["checks"]["database"]["latency_ms"] == 1.25
    assert response.json()["checks"]["redis"]["latency_ms"] == 0.42


@pytest.mark.unit
@pytest.mark.parametrize(
    ("database", "redis", "failed_dependency", "reason"),
    [
        (
            {"status": "unhealthy", "latency_ms": 5.0, "error": "database offline"},
            {"status": "healthy", "latency_ms": 0.5},
            "database",
            "database offline",
        ),
        (
            {"status": "healthy", "latency_ms": 1.0},
            {"status": "unhealthy", "latency_ms": 3.0, "error": "redis offline"},
            "redis",
            "redis offline",
        ),
        (
            {"status": "unhealthy", "latency_ms": 5.0, "error": "database offline"},
            {"status": "unhealthy", "latency_ms": 3.0, "error": "redis offline"},
            "database",
            "database offline",
        ),
    ],
)
def test_ready_endpoint_dependency_failure_returns_503_and_logs(
    client, caplog, database, redis, failed_dependency, reason
):
    with (
        patch("app.main.check_database", return_value=database),
        patch("app.main.check_redis", return_value=redis),
        caplog.at_level("ERROR", logger="app.main"),
    ):
        response = client.get("/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["ready"] is False
    assert body["checks"][failed_dependency]["error"] == reason

    failure_log = next(record for record in caplog.records if record.msg == "Readiness check failed")
    assert failure_log.event == "readiness_failure"
    assert failed_dependency in failure_log.failed_dependencies
    assert failure_log.failure_reasons[failed_dependency] == reason


def test_dependency_check_functions_include_latency_on_failure():
    """Service checks preserve failure reason and elapsed latency."""
    with (
        patch("app.services.readiness.SessionLocal", side_effect=RuntimeError("db down")),
        patch("app.services.readiness.redis_client.ping", side_effect=RuntimeError("cache down")),
    ):
        from app.services.readiness import check_database, check_redis

        database = check_database()
        redis = check_redis()

    assert database["status"] == "unhealthy"
    assert database["error"] == "db down"
    assert database["latency_ms"] >= 0
    assert redis["status"] == "unhealthy"
    assert redis["error"] == "cache down"
    assert redis["latency_ms"] >= 0


@pytest.mark.unit
def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Portal-OS"
    assert "version" in data
    assert "docs_url" in data


@pytest.mark.unit
def test_docs_endpoint(client):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "swagger-ui" in response.text.lower() or "swaggerui" in response.text.lower()


@pytest.mark.unit
def test_openapi_schema(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert "openapi" in data
    assert data["info"]["title"] == "Portal-OS API"
