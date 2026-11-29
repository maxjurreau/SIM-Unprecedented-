"""Password hashing and JWT access-token helpers."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import bcrypt
import jwt
from jwt import InvalidTokenError

from app.config import settings

# This service signs with a shared secret, so only HMAC algorithms are valid.
if settings.jwt_algorithm not in {"HS256", "HS384", "HS512"}:
    raise RuntimeError("JWT_ALGORITHM must be one of HS256, HS384, or HS512")


def hash_password(password: str) -> str:
    """Hash a UTF-8 password using bcrypt with a deliberately costly work factor."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """Compare a password with its bcrypt digest without leaking comparison timing."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return False


def create_access_token(user_id: str) -> tuple[str, int]:
    """Create a signed access token and return its lifetime in seconds."""
    lifetime = settings.jwt_expiration_hours * 60 * 60
    now = datetime.now(timezone.utc)
    claims = {
        "sub": user_id,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(seconds=lifetime),
        "jti": str(uuid4()),
    }
    token = jwt.encode(
        claims,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    return token, lifetime


def decode_access_token(token: str) -> str | None:
    """Validate token signature, expiry, and access-token purpose."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "type", "iat", "exp", "jti"]},
        )
    except InvalidTokenError:
        return None

    subject = claims.get("sub")
    if claims.get("type") != "access" or not isinstance(subject, str):
        return None
    return subject
