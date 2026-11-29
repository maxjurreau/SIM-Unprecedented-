"""Append-only audit middleware for mutating HTTP requests."""

import logging
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.database import SessionLocal
from app.models.audit_log import AuditLog

logger = logging.getLogger(__name__)
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _user_id_from_state(request: Request) -> str | None:
    """Read identity only from trusted auth middleware/dependencies on state."""
    user_id: Any = getattr(request.state, "user_id", None)
    if user_id is None:
        user = getattr(request.state, "user", None)
        user_id = getattr(user, "id", None) if user is not None else None
    return str(user_id)[:128] if user_id is not None else None


def _entity_from_request(request: Request, response: Response) -> tuple[str, str | None]:
    """Infer entity metadata from route state, path, and optional Location."""
    parts = [part for part in request.url.path.strip("/").split("/") if part]
    if parts and parts[0] in {"api", "v1", "v2"}:
        parts = parts[1:]

    entity_type = getattr(request.state, "audit_entity_type", None)
    if not entity_type:
        entity_type = parts[0] if parts else "unknown"

    entity_id = getattr(request.state, "audit_entity_id", None)
    if entity_id is None:
        location = response.headers.get("location")
        if location:
            entity_id = location.rstrip("/").rsplit("/", 1)[-1] or None
        elif len(parts) > 1:
            entity_id = parts[-1]

    return str(entity_type)[:128], str(entity_id)[:256] if entity_id is not None else None


class AuditMiddleware(BaseHTTPMiddleware):
    """Persist metadata for mutating requests without recording request bodies.

    For forwarded deployments, configure ASGI TrustedHost/proxy middleware and
    set a trusted client address before relying on request.client for logging.
    X-Forwarded-For is deliberately not trusted here because clients can spoof it.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        response = await call_next(request)
        if request.method.upper() not in _MUTATING_METHODS:
            return response

        entity_type, entity_id = _entity_from_request(request, response)
        client = request.client
        record = AuditLog(
            user_id=_user_id_from_state(request),
            ip_address=client.host if client else None,
            method=request.method.upper(),
            path=request.url.path[:2048],
            status_code=response.status_code,
            entity_type=entity_type,
            entity_id=entity_id,
        )

        session = SessionLocal()
        try:
            session.add(record)
            session.commit()
        except Exception:
            session.rollback()
            logger.exception(
                "Failed to persist API audit event",
                extra={
                    "event": "audit_persistence_failure",
                    "method": request.method.upper(),
                    "path": request.url.path,
                    "status_code": response.status_code,
                },
            )
            # Preserve the already-produced application response; alert on the
            # structured failure so operators can investigate persistence loss.
        finally:
            session.close()

        return response
