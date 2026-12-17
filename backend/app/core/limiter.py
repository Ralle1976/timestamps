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
import ipaddress
import os
import time

from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import settings


def _default_trusted_proxy_nets() -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Standard RFC 1918/4193/loopback proxy CIDRs (overridable via TRUSTED_PROXY_CIDRS)."""
    raw = (os.getenv("TRUSTED_PROXY_CIDRS") or "").strip()
    if raw:
        return tuple(
            ipaddress.ip_network(part.strip(), strict=False)
            for part in raw.split(",")
            if part.strip()
        )
    return (
        ipaddress.ip_network("127.0.0.0/8"),
        ipaddress.IPv4Network(((10 << 24), 8)),
        ipaddress.IPv4Network(((172 << 24) | (16 << 16), 12)),
        ipaddress.IPv4Network(((192 << 24) | (168 << 16), 16)),
        ipaddress.ip_network("::1/128"),
        ipaddress.ip_network("fc00::/7"),
    )


_TRUSTED_PROXY_NETS = _default_trusted_proxy_nets()


def client_ip_key(request: Request) -> str:
    """Resolve client IP, trusting X-Forwarded-For/X-Real-IP only from local/private proxies or TRUSTED_PROXY_CIDRS."""
    peer_ip = get_remote_address(request) or "127.0.0.1"
    try:
        ip_obj = ipaddress.ip_address(peer_ip)
        is_trusted_proxy = ip_obj.is_loopback or ip_obj.is_private or any(
            ip_obj in net for net in _trusted_proxy_nets()
        )
    except ValueError:
        is_trusted_proxy = False

    if is_trusted_proxy:
        xff = request.headers.get("x-forwarded-for") or ""
        if xff.strip():
            candidate = xff.split(",", 1)[0].strip()
            if candidate:
                return candidate
        x_real = (request.headers.get("x-real-ip") or "").strip()
        if x_real:
            return x_real
    return peer_ip


def build_limiter() -> Limiter:
    """Limiter mit Redis-Storage falls konfiguriert, sonst In-Memory."""
    return Limiter(
        key_func=client_ip_key,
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
