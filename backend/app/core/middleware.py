"""
TimeStamps Backend - Secure Middleware (UPDATED)
Replaces middleware.py with full security implementation

IMPORTANT: Rename this file to middleware.py or update imports in main.py
"""
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import structlog
import time
import uuid

from app.core.config import settings
from app.core.cors import apply_cors_headers
from app.core.public_paths import PUBLIC_PATHS
from app.core.auth import AuthService, AuthError, TokenPayload

logger = structlog.get_logger()


def _safe_detached_attr(obj: object, attr: str) -> object | None:
    """Read an attribute without triggering SQLAlchemy lazy refresh on detached instances."""
    if obj is None:
        return None
    obj_dict = getattr(obj, "__dict__", None)
    if isinstance(obj_dict, dict) and "_sa_instance_state" in obj_dict:
        return obj_dict.get(attr)
    return getattr(obj, attr, None)


def request_context_extras(request: Request) -> dict[str, str]:
    """Extract non-PII tenant/user/role identifiers from request.state."""
    state = getattr(request, "state", None)
    if state is None:
        return {}
    extras: dict[str, str] = {}
    tenant_id = getattr(state, "tenant_id", None)
    user_id = getattr(state, "user_id", None)
    state_user = getattr(state, "user", None)
    role = getattr(state, "role", None)
    if role is None and state_user is not None:
        mitarbeiter = getattr(state_user, "mitarbeiter", None)
        role = _safe_detached_attr(mitarbeiter, "rolle") or getattr(state_user, "role", None)
    if tenant_id is not None:
        extras["tenant_id"] = str(tenant_id)
    if user_id is not None:
        extras["user_id"] = str(user_id)
    if role is not None:
        extras["role"] = str(role)
    return extras


async def log_requests_middleware(request: Request, call_next):
    """
    Request Logging Middleware
    Logs all requests with timing information and maintains request_id context.
    """
    request_id = str(uuid.uuid4())
    start_time = time.time()

    if hasattr(request, "state"):
        request.state.request_id = request_id

    # Add request ID to context for the entire request lifecycle
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)

    # Sanitize path (remove sensitive query params)
    sanitized_path = sanitize_log_path(request.url.path)

    # Log Request
    logger.info(
        "request_started",
        method=request.method,
        path=sanitized_path,
        client=request.client.host if request.client else None,
    )

    try:
        response = await call_next(request)
    except Exception:
        duration = time.time() - start_time
        logger.error(
            "request_failed",
            method=request.method,
            path=sanitized_path,
            duration_ms=round(duration * 1000, 2),
            exc_info=True,
            **request_context_extras(request),
        )
        raise
    else:
        # Calculate Duration
        duration = time.time() - start_time

        # Log Response (include state-resolved tenant_id/user_id/role across BaseHTTPMiddleware task boundary)
        logger.info(
            "request_completed",
            method=request.method,
            path=sanitized_path,
            status_code=response.status_code,
            duration_ms=round(duration * 1000, 2),
            **request_context_extras(request),
        )

        # Add Request ID to Response Headers
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        structlog.contextvars.clear_contextvars()


def sanitize_log_path(path: str) -> str:
    """
    Remove sensitive data from log paths
    Prevents logging passwords, tokens, etc.
    """
    import re

    # Remove query parameters that might contain sensitive data
    path = re.sub(r'([?&])(token|password|secret|key)=[^&]+', r'\1\2=***', path)

    return path


async def add_security_headers(request: Request, call_next):
    """
    Security Headers Middleware
    Adds OWASP-recommended security headers
    """
    response = await call_next(request)

    # Basic Security Headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = (
        "max-age=31536000; includeSubDomains; preload"
    )
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    # Permissions Policy (Feature Policy)
    response.headers["Permissions-Policy"] = (
        "geolocation=(self), "  # Allow geolocation only for own domain
        "camera=(), "  # Block camera access
        "microphone=(), "  # Block microphone access
        "payment=()"  # Block payment API
    )

    # Content Security Policy (adjust for your frontend)
    if settings.ENVIRONMENT == "production":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )

    # Cross-Origin Policies
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"

    return response


async def tenant_context_middleware(request: Request, call_next):
    """
    Tenant Context Middleware (SECURE VERSION)
    Extracts tenant_id and user_id from JWT and validates access

    Decode-only (no DB lookup): the token is verified and the CLAIM-based
    values are set on request.state. A tenant_id claim is NOT required —
    the authoritative identity/tenant resolution (JWT sub -> mitarbeiter)
    happens exactly once per request in get_current_user, which also
    overwrites request.state with the DB-resolved values.
    """

    structlog.contextvars.unbind_contextvars("tenant_id", "user_id", "role")

    # CORS preflight (OPTIONS) travels without credentials per the fetch
    # spec; the CORSMiddleware answers it downstream. Blocking it here
    # yields a 401 without CORS headers, which browsers report as a CORS
    # failure for every cross-origin client on protected paths.
    if request.method == "OPTIONS" or request.url.path in PUBLIC_PATHS:
        request.state.tenant_id = None
        request.state.user_id = None
        request.state.role = None
        request.state.user = None
        return await call_next(request)

    # Extract Authorization header or X-API-Key
    auth_header = request.headers.get("Authorization")
    api_key_header = request.headers.get("X-API-Key")
    if not auth_header and api_key_header and api_key_header.strip():
        request.state.tenant_id = None
        request.state.user_id = None
        request.state.role = None
        request.state.user = None
        return await call_next(request)

    auth_parts = auth_header.split() if auth_header else []

    if len(auth_parts) != 2 or auth_parts[0] != "Bearer" or not auth_parts[1]:
        logger.warning(
            "missing_auth_header",
            path=request.url.path,
            client=request.client.host if request.client else None,
        )
        return apply_cors_headers(
            request,
            JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Missing Authorization header or X-API-Key"},
                headers={"WWW-Authenticate": "Bearer"},
            ),
        )

    # Extract token
    token = auth_parts[1]

    try:
        # Decode and validate token (tenant_id claim optional)
        token_payload: TokenPayload = AuthService.decode_token(token)

        # Set request state (claim-based hint values; get_current_user
        # replaces them with the DB-resolved identity per request)
        request.state.tenant_id = token_payload.tenant_id
        request.state.user_id = token_payload.user_id
        request.state.role = str(token_payload.role) if token_payload.role else None
        request.state.user = token_payload  # Full token payload

        structlog.contextvars.bind_contextvars(
            tenant_id=str(token_payload.tenant_id) if token_payload.tenant_id else None,
            user_id=str(token_payload.user_id) if token_payload.user_id else None,
            role=str(token_payload.role) if token_payload.role else None,
        )

        logger.info(
            "auth_success",
            user_id=str(token_payload.user_id),
            tenant_id=str(token_payload.tenant_id),
            role=str(token_payload.role) if token_payload.role else None,
            path=sanitize_log_path(request.url.path),
        )

    except AuthError as e:
        logger.warning(
            "auth_failed",
            error=str(e),
            path=request.url.path,
            client=request.client.host if request.client else None,
        )
        return apply_cors_headers(
            request,
            JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": str(e)},
                headers={"WWW-Authenticate": "Bearer"},
            ),
        )

    except Exception as e:
        logger.error(
            "auth_unexpected_error",
            error=str(e),
            path=request.url.path,
        )
        return apply_cors_headers(
            request,
            JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail": "Authentication failed"},
            ),
        )

    # Process request
    response = await call_next(request)

    # Add tenant-id to response headers (for debugging)
    if hasattr(request.state, "tenant_id") and request.state.tenant_id:
        response.headers["X-Tenant-ID"] = str(request.state.tenant_id)

    return response


# =============================================================================
# ADDITIONAL SECURITY MIDDLEWARES
# =============================================================================


async def rate_limit_middleware(request: Request, call_next):
    """
    Simple rate limiting middleware (in-memory)
    For production, use Redis-based slowapi instead
    """
    # This is a placeholder - use slowapi decorators on endpoints instead
    # See Finding #4 in security audit

    response = await call_next(request)
    return response


async def ip_whitelist_middleware(request: Request, call_next):
    """
    IP Whitelist Middleware (optional)
    Only allow access from specific IPs (e.g., for admin endpoints)
    """
    # Only enforce on admin endpoints
    if request.url.path.startswith("/api/v1/admin"):
        client_ip = request.client.host if request.client else None

        # Check whitelist (from settings)
        allowed_ips = getattr(settings, "ADMIN_ALLOWED_IPS", [])

        if allowed_ips and client_ip not in allowed_ips:
            logger.warning(
                "ip_blocked",
                ip=client_ip,
                path=request.url.path,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied from this IP address",
            )

    response = await call_next(request)
    return response


# =============================================================================
# ANOMALY DETECTION MIDDLEWARE
# =============================================================================


class AnomalyDetectionMiddleware(BaseHTTPMiddleware):
    """
    Detect suspicious activity patterns
    - Too many requests from same IP
    - Unusual access patterns
    - Multiple failed auth attempts
    """

    def __init__(self, app, threshold: int = 100):
        super().__init__(app)
        self.threshold = threshold
        self.request_counts = {}  # In-memory (use Redis for production)

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"

        # Count requests per IP
        self.request_counts[client_ip] = self.request_counts.get(client_ip, 0) + 1

        # Check threshold
        if self.request_counts[client_ip] > self.threshold:
            logger.warning(
                "anomaly_detected",
                ip=client_ip,
                count=self.request_counts[client_ip],
                path=request.url.path,
            )
            # TODO: Block IP, send alert, etc.

        response = await call_next(request)

        # Reset counter periodically (simple implementation)
        # For production, use Redis with TTL
        if self.request_counts[client_ip] > self.threshold * 2:
            self.request_counts[client_ip] = 0

        return response
