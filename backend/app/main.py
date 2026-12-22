"""
TimeStamps Backend - FastAPI Application
Haupteinstiegspunkt für die API
"""
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
import structlog
import asyncio
import time
from datetime import datetime, timezone

from app.core.client_ip import ForwardedClientIpMiddleware
from app.core.config import settings
from app.core.cors import (
    CORS_ALLOW_CREDENTIALS,
    CORS_ALLOW_HEADERS,
    CORS_ALLOW_METHODS,
    CORS_EXPOSE_HEADERS,
    apply_cors_headers,
)
from app.core.logging import configure_logging
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import (
    log_requests_middleware,
    add_security_headers,
    request_context_extras,
    sanitize_log_path,
    tenant_context_middleware
)
from app.db import init_db, close_db, check_db_connection
from app.models import *  # noqa: F403 — Import all models to register them with SQLAlchemy

configure_logging()

try:
    from app.api.v1.api import api_router
except ImportError as _api_import_err:
    # Fail loudly: a missing dependency must never silently kill the API.
    # The error is not swallowed: without the router the app would answer
    # health checks only and every real request would end as a 502.
    import logging
    import sys
    logging.getLogger(__name__).critical(
        "API router import FAILED — serving without API routes! Error: %s", _api_import_err
    )
    print(f"FATAL: API router import failed: {_api_import_err}", file=sys.stderr, flush=True)
    raise

# Structured Logging
logger = structlog.get_logger()

# FastAPI Application
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Multi-Tenant Zeiterfassungssystem mit PWA",
    version=settings.VERSION,
    docs_url=f"{settings.API_V1_PREFIX}/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url=f"{settings.API_V1_PREFIX}/redoc" if settings.ENVIRONMENT != "production" else None,
    # The schema lists every route and payload shape; keep it off the
    # public internet together with docs/redoc.
    openapi_url=(
        f"{settings.API_V1_PREFIX}/openapi.json"
        if settings.ENVIRONMENT != "production"
        else None
    ),
)

# State (for rate limiter; shared instance from app.core.limiter)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# =============================================================================
# MIDDLEWARE CONFIGURATION
# =============================================================================

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=CORS_ALLOW_CREDENTIALS,
    allow_methods=CORS_ALLOW_METHODS,
    allow_headers=CORS_ALLOW_HEADERS,
    expose_headers=CORS_EXPOSE_HEADERS,
)

# GZip Compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Custom Middleware (LIFO: last registered runs outermost!)
# Execution order on incoming request:
# ForwardedClientIpMiddleware -> log_requests_middleware -> tenant_context_middleware -> add_security_headers -> GZip -> CORS
# Early JSONResponse returns from tenant_context_middleware and global_exception_handler
# call app.core.cors.apply_cors_headers() so allowlisted origins always see the real status.
app.middleware("http")(add_security_headers)
app.middleware("http")(tenant_context_middleware)
app.middleware("http")(log_requests_middleware)

# Registered last, so it is the outermost: the address has to be corrected
# before the middlewares above log it (rate limits and audit log depend on it)
app.add_middleware(ForwardedClientIpMiddleware)

# =============================================================================
# ROUTES
# =============================================================================

# API V1 Routes
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# =============================================================================
# HEALTH CHECK & ROOT
# =============================================================================

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint - API Info"""
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "operational",
        "docs": f"{settings.API_V1_PREFIX}/docs"
    }

@app.get("/health", tags=["Health"])
async def health_check():
    """Health Check für Load Balancer / Monitoring"""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "environment": settings.ENVIRONMENT
    }

@app.get("/ready", tags=["Health"])
async def readiness_check():
    """Readiness Check - prüft DB-Verbindung"""
    db_healthy = await check_db_connection()

    if not db_healthy:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not_ready",
                "reason": "database_connection_failed"
            }
        )

    return {
        "status": "ready",
        "database": "connected"
    }

@app.get("/api/health", tags=["Health"])
async def api_health():
    """API Health Check"""
    return {
        "status": "ok",
        "version": settings.VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    }

# =============================================================================
# ERROR HANDLERS
# =============================================================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global Exception Handler"""
    state = getattr(request, "state", None)
    request_id = (
        getattr(state, "request_id", None)
        or structlog.contextvars.get_contextvars().get("request_id")
    )
    logger.error(
        "unhandled_exception",
        path=sanitize_log_path(request.url.path),
        method=request.method,
        error=str(exc),
        request_id=request_id,
        exc_info=True,
        **request_context_extras(request),
    )
    headers = {"X-Request-ID": str(request_id)} if request_id else None
    response = JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal Server Error",
            "error": str(exc) if settings.ENVIRONMENT == "development" else None,
            "request_id": request_id,
        },
        headers=headers,
    )
    # global_exception_handler runs in Starlette's ServerErrorMiddleware, outside CORSMiddleware.
    return apply_cors_headers(request, response)

# =============================================================================
# STARTUP & SHUTDOWN EVENTS
# =============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialisierung beim Start"""
    configure_logging()
    logger.info(
        "timestamps_starting",
        environment=settings.ENVIRONMENT,
        version=settings.VERSION,
        log_level=settings.LOG_LEVEL,
    )

    # Ohne passenden Schluessel nimmt die API kein SMTP-Passwort an und liest
    # gespeicherte als fehlend - beim Start sagen, nicht erst beim Speichern.
    from app.core.settings_crypto import key_state
    schluessel = key_state()
    if schluessel != "ok":
        logger.warning(
            "settings_encryption_key_unusable",
            state=schluessel,
            hint="SMTP-Passworts auf der Einstellungen-Seite koennen nicht gespeichert werden",
        )

    # Initialize Database Connection Pool
    try:
        await init_db()
        logger.info("database_connection_pool_initialized")
    except Exception as e:
        logger.error("database_initialization_failed", error=str(e))
        raise

    if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
        from app.db.database import get_session_factory
        from app.services.demo_sandbox_service import run_expired_sandbox_cleanup_once

        async def _demo_sandbox_cleanup_loop() -> None:
            while True:
                try:
                    await run_expired_sandbox_cleanup_once(get_session_factory(), limit=25)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning("demo_sandbox_cleanup_loop_error", error=str(exc))
                await asyncio.sleep(300)

        app.state.demo_sandbox_cleanup_task = asyncio.create_task(_demo_sandbox_cleanup_loop())
        logger.info("demo_sandbox_cleanup_scheduler_started", interval_seconds=300)

    # TODO: Initialisiere Redis Connection
    # TODO: Warmup Caches

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup beim Shutdown"""
    logger.info("timestamps_shutting_down")

    cleanup_task = getattr(app.state, "demo_sandbox_cleanup_task", None)
    if cleanup_task is not None:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        app.state.demo_sandbox_cleanup_task = None

    # Close Database Connections
    try:
        await close_db()
        logger.info("database_connections_closed")
    except Exception as e:
        logger.error("database_shutdown_error", error=str(e))

    # TODO: Close Redis Connections

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENVIRONMENT == "development",
        log_level=settings.LOG_LEVEL.lower(),
    )
