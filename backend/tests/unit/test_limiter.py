"""
Unit-Tests für den zentralen Rate Limiter (S6).

Deckt ab: Storage-Auswahl (Redis bei REDIS_URL, Memory-Fallback ohne),
429-Header-Injektion (X-RateLimit-*, Retry-After) über den zentralen
Handler und die Identität zwischen app.state.limiter und dem Router-Limiter.
"""
from types import SimpleNamespace

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from limits.storage import MemoryStorage, RedisStorage
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core import limiter as limiter_mod
from app.core.limiter import (
    _TRUSTED_PROXY_NETS,
    _default_trusted_proxy_nets,
    build_limiter,
    client_ip_key,
    rate_limit_exceeded_handler,
)
from app.core.config import settings


def test_redis_storage_when_redis_url_set(monkeypatch):
    """REDIS_URL konfiguriert -> limiter nutzt RedisStorage (worker-übergreifend)."""
    monkeypatch.setattr(settings, "REDIS_URL", "redis://localhost:6379/0")
    lim = build_limiter()
    assert lim._storage_uri == "redis://localhost:6379/0"
    assert isinstance(lim._storage, RedisStorage)


def test_memory_fallback_without_redis_url(monkeypatch):
    """REDIS_URL leer (Lokal/Tests ohne Redis) -> In-Memory-Fallback."""
    monkeypatch.setattr(settings, "REDIS_URL", None)
    lim = build_limiter()
    assert lim._storage_uri is None
    assert isinstance(lim._storage, MemoryStorage)


def test_app_state_limiter_is_the_shared_instance(monkeypatch):
    """Der Limiter im app.state ist derselbe wie der der Router-Decorators."""
    # app importiert die Router -> Decorators sind an den zentralen Limiter gebunden
    from app.main import app

    assert app.state.limiter is limiter_mod.limiter


def test_429_response_carries_rate_limit_headers(monkeypatch):
    """Bei 429 liefert der zentrale Handler X-RateLimit-* + Retry-After."""
    monkeypatch.setattr(settings, "REDIS_URL", None)
    lim = Limiter(key_func=get_remote_address)

    app = FastAPI()
    app.state.limiter = lim
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

    @app.get("/tight")
    @lim.limit("2/minute")
    async def tight(request: Request):
        return {"ok": True}

    client = TestClient(app)
    assert client.get("/tight").status_code == 200
    assert client.get("/tight").status_code == 200

    blocked = client.get("/tight")
    assert blocked.status_code == 429
    assert blocked.headers["X-RateLimit-Limit"] == "2"
    assert "X-RateLimit-Remaining" in blocked.headers
    assert "X-RateLimit-Reset" in blocked.headers
    retry_after = int(blocked.headers["Retry-After"])
    assert retry_after >= 0
    assert "rate limit" in blocked.json()["error"].lower()


def _dummy_req(peer_ip: str, headers: dict | None = None):
    return SimpleNamespace(
        client=SimpleNamespace(host=peer_ip),
        headers=headers or {},
    )


def test_trusted_proxy_nets_and_client_ip_key(monkeypatch):
    """RFC1918/loopback proxies trust XFF; public peer IPs ignore spoofed XFF; env override works."""
    assert any("10.0.0.0/8" == str(net) for net in _TRUSTED_PROXY_NETS)
    assert any("172.16.0.0/12" == str(net) for net in _TRUSTED_PROXY_NETS)
    assert any("192.168.0.0/16" == str(net) for net in _TRUSTED_PROXY_NETS)

    assert client_ip_key(_dummy_req("10.1.2.3", {"x-forwarded-for": "198.51.100.4, 10.0.0.1"})) == "198.51.100.4"
    assert client_ip_key(_dummy_req("172.16.5.9", {"x-real-ip": "198.51.100.7"})) == "198.51.100.7"
    assert client_ip_key(_dummy_req("192.168.1.10", {"x-forwarded-for": "198.51.100.8"})) == "198.51.100.8"
    assert client_ip_key(_dummy_req("203.0.113.5", {"x-forwarded-for": "198.51.100.9"})) == "203.0.113.5"

    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "203.0.113.0/24")
    custom = _default_trusted_proxy_nets()
    assert [str(n) for n in custom] == ["203.0.113.0/24"]
