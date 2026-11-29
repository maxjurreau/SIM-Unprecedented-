"""Authentication API integration tests and security helper coverage."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import get_current_user
from app.database import Base, get_db
from app.main import app
from app.middleware.audit import AuditMiddleware
from app.models.user import AuthSession, User
from app.security import create_access_token, decode_access_token, hash_password, verify_password


@pytest.fixture
def auth_client():
    """Run API requests against isolated SQLite tables rather than external services."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = testing_sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with (
        patch("app.middleware.audit.SessionLocal", testing_sessions),
        TestClient(app) as client,
    ):
        yield client, testing_sessions
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.mark.unit
def test_password_hash_uses_bcrypt_and_verifies():
    password = "correct horse battery staple"
    password_hash = hash_password(password)

    assert bcrypt.checkpw(password.encode(), password_hash.encode())
    assert verify_password(password, password_hash)
    assert not verify_password("incorrect password", password_hash)


@pytest.mark.unit
def test_access_token_has_access_purpose_and_rejects_malformed_token():
    token, expires_in = create_access_token("user-123")

    assert decode_access_token(token) == "user-123"
    assert expires_in > 0
    assert decode_access_token("not-a-jwt") is None


@pytest.mark.integration
def test_registration_login_verify_and_password_is_not_persisted(auth_client):
    client, sessions = auth_client
    response = client.post(
        "/auth/register",
        json={"email": "  Person@Example.com ", "password": "a sufficiently long password"},
    )

    assert response.status_code == 201
    registration = response.json()
    assert registration["user"]["email"] == "person@example.com"
    assert "password" not in registration["user"]
    assert registration["access_token"]
    assert registration["refresh_token"]

    with sessions() as db:
        user = db.scalar(select(User).where(User.email == "person@example.com"))
        auth_session = db.scalar(select(AuthSession).where(AuthSession.user_id == user.id))
        assert user.password_hash != "a sufficiently long password"
        assert bcrypt.checkpw(
            b"a sufficiently long password", user.password_hash.encode("ascii")
        )
        assert auth_session.token_hash != registration["refresh_token"]

    verified = client.get(
        "/auth/verify", headers={"Authorization": f"Bearer {registration['access_token']}"}
    )
    assert verified.status_code == 200
    assert verified.json()["id"] == registration["user"]["id"]

    login = client.post(
        "/auth/login",
        json={"email": "PERSON@example.com", "password": "a sufficiently long password"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == registration["user"]["id"]


@pytest.mark.integration
def test_duplicate_registration_and_invalid_login_are_rejected(auth_client):
    client, _ = auth_client
    body = {"email": "person@example.com", "password": "a sufficiently long password"}
    assert client.post("/auth/register", json=body).status_code == 201
    assert client.post("/auth/register", json=body).status_code == 409
    assert client.post(
        "/auth/login", json={"email": body["email"], "password": "incorrect password"}
    ).status_code == 401


@pytest.mark.integration
def test_refresh_rotates_and_rejects_the_previous_token(auth_client):
    client, _ = auth_client
    registration = client.post(
        "/auth/register",
        json={"email": "rotate@example.com", "password": "a sufficiently long password"},
    ).json()

    rotated = client.post("/auth/refresh", json={"refresh_token": registration["refresh_token"]})
    assert rotated.status_code == 200
    assert rotated.json()["refresh_token"] != registration["refresh_token"]
    assert client.post(
        "/auth/refresh", json={"refresh_token": registration["refresh_token"]}
    ).status_code == 401


@pytest.mark.integration
def test_logout_revokes_refresh_sessions(auth_client):
    client, sessions = auth_client
    registration = client.post(
        "/auth/register",
        json={"email": "logout@example.com", "password": "a sufficiently long password"},
    ).json()
    response = client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {registration['access_token']}"},
        json={"refresh_token": registration["refresh_token"]},
    )

    assert response.status_code == 204
    assert client.post(
        "/auth/refresh", json={"refresh_token": registration["refresh_token"]}
    ).status_code == 401
    with sessions() as db:
        saved = db.scalar(select(AuthSession))
        assert saved.revoked_at is not None


@pytest.mark.integration
def test_refresh_rejects_expired_session(auth_client):
    client, sessions = auth_client
    registration = client.post(
        "/auth/register",
        json={"email": "expired@example.com", "password": "a sufficiently long password"},
    ).json()
    with sessions() as db:
        saved = db.scalar(select(AuthSession))
        saved.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()

    response = client.post("/auth/refresh", json={"refresh_token": registration["refresh_token"]})
    assert response.status_code == 401


@pytest.mark.unit
def test_current_user_rejects_missing_authorization():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        get_current_user(credentials=None, db=None)
    assert error.value.status_code == 401
