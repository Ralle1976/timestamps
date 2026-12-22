"""Shared CORS configuration and header helper.

Used both by Starlette's CORSMiddleware in app.main and by exception paths
that run in ServerErrorMiddleware outside CORSMiddleware (e.g. unhandled 500
responses), so browsers receive the real HTTP status and correlation ID instead
of masking server errors as CORS or network failures.
"""
from fastapi import Request
from fastapi.responses import Response

from app.core.config import settings

CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_METHODS = ["*"]
CORS_ALLOW_HEADERS = ["*"]
CORS_EXPOSE_HEADERS = ["X-Total-Count", "X-Tenant-ID", "X-Request-ID"]


def is_allowed_origin(origin: str, allow_origins: list[str] | None = None) -> bool:
    """Match an Origin header strictly against the configured CORS allowlist."""
    origins = settings.BACKEND_CORS_ORIGINS if allow_origins is None else allow_origins
    if "*" in origins:
        return True
    return origin in origins


def apply_cors_headers(request: Request, response: Response) -> Response:
    """Attach Access-Control-* headers when the request Origin is allowlisted.

    Never widens configured origins: missing or non-allowlisted Origin headers
    receive no Access-Control-Allow-Origin header.
    """
    origin = request.headers.get("origin")
    if not origin or not is_allowed_origin(origin):
        return response
    response.headers["Access-Control-Allow-Origin"] = origin
    if CORS_ALLOW_CREDENTIALS:
        response.headers["Access-Control-Allow-Credentials"] = "true"
    if CORS_EXPOSE_HEADERS:
        response.headers["Access-Control-Expose-Headers"] = ", ".join(CORS_EXPOSE_HEADERS)
    vary = response.headers.get("Vary")
    if vary:
        parts = {part.strip().lower() for part in vary.split(",")}
        if "origin" not in parts:
            response.headers["Vary"] = f"{vary}, Origin"
    else:
        response.headers["Vary"] = "Origin"
    return response
