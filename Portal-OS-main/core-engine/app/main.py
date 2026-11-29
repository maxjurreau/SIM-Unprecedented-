"""Portal-OS FastAPI application with audit middleware."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.config import settings
from app.middleware.audit import AuditMiddleware
from app.services.readiness import check_database, check_redis, check_schema_version

settings.configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown logging."""
    logger.info("Portal-OS API starting up...")
    logger.info("Environment: %s", settings.api_env)
    logger.info("Database: %s:%s/%s", settings.db_host, settings.db_port, settings.db_name)
    logger.info("Redis: %s:%s", settings.redis_host, settings.redis_port)
    yield
    logger.info("Portal-OS API shutting down...")


app = FastAPI(
    title=settings.api_title,
    description=settings.api_description,
    version=settings.api_version,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.add_middleware(AuditMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
async def health() -> dict:
    """Return application liveness only."""
    return {
        "status": "ok",
        "environment": settings.api_env,
        "version": settings.api_version,
    }


@app.get("/ready", tags=["Health"])
async def ready() -> JSONResponse:
    """Check database, schema migration, and Redis readiness."""
    checks = {
        "database": check_database(),
        "schema": check_schema_version(),
        "redis": check_redis(),
    }
    is_ready = all(result["status"] == "healthy" for result in checks.values())
    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={"ready": is_ready, "checks": checks},
    )


@app.get("/", tags=["Root"])
async def root() -> dict:
    """Return API metadata."""
    return {
        "name": "Portal-OS",
        "version": settings.api_version,
        "description": settings.api_description,
        "docs_url": "/docs",
        "redoc_url": "/redoc",
    }


@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    """Return a generic response for unhandled exceptions."""
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred",
            "detail": str(exc) if settings.debug else None,
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )
