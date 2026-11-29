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
    with (
        patch("app.main.check_database", side_effect=AssertionError("must not run")),
        patch("app.main.check_schema_version", side_effect=AssertionError("must not run")),
        patch("app.main.check_redis", side_effect=AssertionError("must not run")),
    ):
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.unit
def test_ready_endpoint_healthy_checks_return_200(client):
    checks = {
        "database": {"status": "healthy", "latency_ms": 1.25},
        "schema": {
            "status": "healthy",
            "latency_ms": 0.9,
            "current_versions": ["0001_baseline"],
            "expected_versions": ["0001_baseline"],
        },
        "redis": {"status": "healthy", "latency_ms": 0.42},
    }
    with (
        patch("app.main.check_database", return_value=checks["database"]),
        patch("app.main.check_schema_version", return_value=checks["schema"]),
        patch("app.main.check_redis", return_value=checks["redis"]),
    ):
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"ready": True, "checks": checks}


@pytest.mark.unit
@pytest.mark.parametrize("failed_check", ["database", "schema", "redis"])
def test_ready_returns_503_if_any_check_fails(client, failed_check):
    values = {
        "database": {"status": "healthy", "latency_ms": 1.0},
        "schema": {"status": "healthy", "latency_ms": 1.0},
        "redis": {"status": "healthy", "latency_ms": 1.0},
    }
    values[failed_check] = {
        "status": "unhealthy",
        "latency_ms": 2.0,
        "error": f"{failed_check} failed",
    }
    with (
        patch("app.main.check_database", return_value=values["database"]),
        patch("app.main.check_schema_version", return_value=values["schema"]),
        patch("app.main.check_redis", return_value=values["redis"]),
    ):
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["ready"] is False
    assert response.json()["checks"][failed_check]["error"] == f"{failed_check} failed"


@pytest.mark.unit
def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "Portal-OS"


@pytest.mark.unit
def test_docs_endpoint(client):
    response = client.get("/docs")
    assert response.status_code == 200


@pytest.mark.unit
def test_openapi_schema(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Portal-OS API"
