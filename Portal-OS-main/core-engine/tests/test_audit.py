"""Tests for audit middleware metadata capture and append-only storage."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.middleware.audit import AuditMiddleware, _entity_from_request, _user_id_from_state
from app.models.audit_log import AuditLog


@pytest.mark.unit
@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_audit_middleware_records_mutating_requests(method):
    session = Mock()
    captured = {}

    app = FastAPI()
    app.add_middleware(AuditMiddleware)

    @app.middleware("http")
    async def set_identity(request: Request, call_next):
        request.state.user_id = "u-123"
        response = await call_next(request)
        return response

    async def endpoint(request: Request):
        request.state.audit_entity_type = "widgets"
        request.state.audit_entity_id = "w-456"
        return {"ok": True}

    app.add_api_route("/api/widgets/w-456", endpoint, methods=[method])

    def capture_add(record):
        captured["record"] = record

    session.add.side_effect = capture_add
    with (
        patch("app.middleware.audit.SessionLocal", return_value=session),
        TestClient(app) as client,
    ):
        response = client.request(method, "/api/widgets/w-456")

    assert response.status_code == 200
    record = captured["record"]
    assert record.user_id == "u-123"
    assert record.method == method
    assert record.path == "/api/widgets/w-456"
    assert record.entity_type == "widgets"
    assert record.entity_id == "w-456"
    assert record.status_code == 200
    assert record.ip_address == "testclient"
    session.commit.assert_called_once()
    session.close.assert_called_once()


@pytest.mark.unit
def test_audit_middleware_does_not_log_get_requests():
    session = Mock()
    app = FastAPI()
    app.add_middleware(AuditMiddleware)
    app.add_api_route("/widgets", lambda: {"ok": True}, methods=["GET"])

    with patch("app.middleware.audit.SessionLocal", return_value=session), TestClient(app) as client:
        response = client.get("/widgets")

    assert response.status_code == 200
    session.add.assert_not_called()
    session.commit.assert_not_called()


@pytest.mark.unit
def test_entity_metadata_falls_back_to_path_and_location():
    request = SimpleNamespace(
        state=SimpleNamespace(),
        url=SimpleNamespace(path="/api/v1/projects/p-9"),
    )
    response = SimpleNamespace(headers={"location": "/api/v1/projects/new-id"})

    assert _entity_from_request(request, response) == ("projects", "new-id")


@pytest.mark.unit
def test_user_id_is_only_taken_from_request_state():
    request = SimpleNamespace(state=SimpleNamespace(user_id=99))
    assert _user_id_from_state(request) == "99"


@pytest.mark.integration
def test_audit_logs_table_rejects_update_and_delete(tmp_path):
    """SQLite migration triggers verify append-only behavior outside PostgreSQL."""
    engine = create_engine(f"sqlite:///{tmp_path / 'audit.sqlite'}")
    from alembic import command
    from alembic.config import Config
    from pathlib import Path

    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.set_main_option("sqlalchemy.url", engine.url.render_as_string(hide_password=False))
    try:
        command.upgrade(config, "head")
        with engine.begin() as connection:
            connection.execute(
                text(
                    """INSERT INTO audit_logs
                    (user_id, ip_address, method, path, status_code, entity_type, entity_id)
                    VALUES ('u1', '127.0.0.1', 'POST', '/widgets', 201, 'widgets', '1')"""
                )
            )

        with pytest.raises(DBAPIError, match="append-only"):
            with engine.begin() as connection:
                connection.execute(text("UPDATE audit_logs SET entity_id='2' WHERE id=1"))

        with pytest.raises(DBAPIError, match="append-only"):
            with engine.begin() as connection:
                connection.execute(text("DELETE FROM audit_logs WHERE id=1"))
    finally:
        engine.dispose()
