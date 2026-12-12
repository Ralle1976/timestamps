"""
TimeStamps Backend - Zentraler Rate Limiter (S6)

EIN Limiter für die gesamte App. Vorher hatte jeder Router eine eigene
Limiter-Instanz mit eigenem In-Memory-Speicher: Limits waren pro Worker
isoliert und Mehrfach-Requests über Router hinweg wurden nie zusammen
gezählt.

Storage:
- REDIS_URL gesetzt -> RedisStorage (worker-übergreifend)
- REDIS_URL leer    -> MemoryStorage (Fallback, lokal/Tests ohne Redis)

Der 429-Handler injiziert Rate-Limit-Header (X-RateLimit-*, Retry-After)
NUR auf die eigene JSONResponse. slowapis globales header_injection
bleibt aus, weil _inject_headers bei Dict-Responses der Endpoints
sonst einen 500 wirft (verlangt eine starlette.Response).
"""
import time

from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import settings


def build_limiter() -> Limiter:
    """Limiter mit Redis-Storage falls konfiguriert, sonst In-Memory."""
    return Limiter(
        key_func=get_remote_address,
        storage_uri=settings.REDIS_URL,
    )


limiter = build_limiter()


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """429-Antwort mit Rate-Limit-Headern (Limit/Remaining/Reset/Retry-After)."""
    response = JSONResponse(
        {"error": f"Rate limit exceeded: {exc.detail}"},
        status_code=429,
    )
    current_limit = getattr(request.state, "view_rate_limit", None)
    if current_limit:
        # slowapi-Limiter (limits-Strategy) kennt Restfenster der getretenen Limits
        window_stats = limiter.limiter.get_window_stats(
            current_limit[0], *current_limit[1]
        )
        reset_in = 1 + window_stats[0]
        response.headers["X-RateLimit-Limit"] = str(current_limit[0].amount)
        response.headers["X-RateLimit-Remaining"] = str(window_stats[1])
        response.headers["X-RateLimit-Reset"] = str(reset_in)
        response.headers["Retry-After"] = str(max(0, int(reset_in - time.time())))
    return response
