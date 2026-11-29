"""Authentication endpoints with bcrypt passwords and rotating refresh sessions."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import AuthSession, User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.security import create_access_token, decode_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


def _token_digest(token: str) -> str:
    """Return a fixed-length digest for lookup without storing the bearer secret."""
    return sha256(token.encode("utf-8")).hexdigest()


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    """Persist a new refresh session and construct the response credentials."""
    access_token, expires_in = create_access_token(user.id)
    refresh_token = secrets.token_urlsafe(48)
    refresh_expires = datetime.now(timezone.utc) + timedelta(
        days=settings.jwt_refresh_expiration_days
    )
    db.add(
        AuthSession(
            id=str(uuid4()),
            user_id=user.id,
            token_hash=_token_digest(refresh_token),
            expires_at=refresh_expires,
        )
    )
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve an active user from a valid access token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return user


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create an account and return its initial access and refresh credentials."""
    user = User(
        id=str(uuid4()),
        email=payload.email,
        password_hash=hash_password(payload.password),
        first_name=payload.first_name.strip() if payload.first_name else None,
        last_name=payload.last_name.strip() if payload.last_name else None,
        is_active=True,
    )
    db.add(user)
    try:
        db.flush()
        return _issue_tokens(db, user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate with a normalized email and password."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Rotate a refresh token exactly once and issue fresh credentials."""
    now = datetime.now(timezone.utc)
    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.token_hash == _token_digest(payload.refresh_token))
        .with_for_update()
    )
    if session is None or session.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    # Revoke the old credential in the same transaction that inserts its replacement.
    session.revoked_at = now
    access_token, expires_in = create_access_token(user.id)
    refresh_token = secrets.token_urlsafe(48)
    db.add(
        AuthSession(
            id=str(uuid4()),
            user_id=user.id,
            token_hash=_token_digest(refresh_token),
            expires_at=now + timedelta(days=settings.jwt_refresh_expiration_days),
        )
    )
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.get("/verify", response_model=UserResponse)
def verify(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the current user's public profile for a valid access token."""
    return UserResponse.model_validate(current_user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: RefreshRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Revoke the supplied refresh session, or all sessions when omitted."""
    now = datetime.now(timezone.utc)
    query = select(AuthSession).where(
        AuthSession.user_id == current_user.id,
        AuthSession.revoked_at.is_(None),
    )
    if payload is not None:
        query = query.where(AuthSession.token_hash == _token_digest(payload.refresh_token))
    for session in db.scalars(query):
        session.revoked_at = now
    db.commit()
