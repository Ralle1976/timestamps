"""Regression tests for GitHub #137 (and #161 middleware CORS responses).

Unhandled 500 responses execute inside Starlette's ServerErrorMiddleware,
outside CORSMiddleware. They must still carry Access-Control-* headers for
allowlisted origins (without widening origins), plus X-Request-ID and the
JSON request_id correlation field. Early 401 responses from
tenant_context_middleware must also preserve CORS headers.
"""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import APIRouter
from fastapi.testclient import TestClient
import jwt
import pytest

from app.core.config import settings
from app.main import app


def _valid_access_token() -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(uuid4()),
            "tenant_id": str(uuid4()),
            "email": "cors-test@example.invalid",
            "role": "authenticated",
            "aud": "authenticated",
            "type": "access",
            "iss": settings.JWT_ISSUER,
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


@pytest.fixture()
def crash_route():
    router = APIRouter(prefix="/api/v1/_test_gh137")

    @router.get("/boom")
    async def _boom():
        raise RuntimeError("boom for cors test")

    prev_len = len(app.router.routes)
    app.include_router(router)
    try:
        yield "/api/v1/_test_gh137/boom"
    finally:
        del app.router.routes[prev_len:]


def test_unhandled_500_includes_cors_headers_for_allowed_origin(crash_route):
    origin = settings.BACKEND_CORS_ORIGINS[0]
    token = _valid_access_token()
    client = TestClient(app, raise_server_exceptions=False)

    resp = client.get(
        crash_route,
        headers={"Origin": origin, "Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 500
    assert resp.headers.get("access-control-allow-origin") == origin
    assert resp.headers.get("access-control-allow-credentials") == "true"
    expose = (resp.headers.get("access-control-expose-headers") or "").lower()
    assert "x-request-id" in expose
    assert "origin" in (resp.headers.get("vary") or "").lower()
    req_id = resp.headers.get("X-Request-ID")
    assert req_id
    body = resp.json()
    assert body["detail"] == "Internal Server Error"
    assert body["request_id"] == req_id


def test_unhandled_500_omits_cors_for_disallowed_or_missing_origin(crash_route):
    token = _valid_access_token()
    client = TestClient(app, raise_server_exceptions=False)

    r_evil = client.get(
        crash_route,
        headers={"Origin": "https://evil.example.invalid", "Authorization": f"Bearer {token}"},
    )
    assert r_evil.status_code == 500
    assert "access-control-allow-origin" not in r_evil.headers
    assert r_evil.headers.get("X-Request-ID")

    r_none = client.get(crash_route, headers={"Authorization": f"Bearer {token}"})
    assert r_none.status_code == 500
    assert "access-control-allow-origin" not in r_none.headers
    assert r_none.headers.get("X-Request-ID")


def test_middleware_401_preserves_cors_for_allowed_origin_only():
    origin = settings.BACKEND_CORS_ORIGINS[0]
    client = TestClient(app, raise_server_exceptions=False)

    r_allowed = client.get("/api/v1/zeiterfassung/history", headers={"Origin": origin})
    assert r_allowed.status_code == 401
    assert r_allowed.headers.get("access-control-allow-origin") == origin
    assert r_allowed.headers.get("access-control-allow-credentials") == "true"
    assert "origin" in (r_allowed.headers.get("vary") or "").lower()
    assert "X-Request-ID" in r_allowed.headers

    r_expired = client.get(
        "/api/v1/zeiterfassung/history",
        headers={"Origin": origin, "Authorization": "Bearer not-a-valid-jwt"},
    )
    assert r_expired.status_code == 401
    assert r_expired.headers.get("access-control-allow-origin") == origin
    assert r_expired.headers.get("access-control-allow-credentials") == "true"

    r_evil = client.get(
        "/api/v1/zeiterfassung/history",
        headers={"Origin": "https://evil.example.invalid"},
    )
    assert r_evil.status_code == 401
    assert "access-control-allow-origin" not in r_evil.headers


def test_middleware_expired_jwt_401_and_refresh_cors_for_issue_161():
    origin = settings.BACKEND_CORS_ORIGINS[0]
    now = datetime.now(timezone.utc)
    expired_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "tenant_id": str(uuid4()),
            "email": "expired-test@example.invalid",
            "role": "authenticated",
            "aud": "authenticated",
            "type": "access",
            "iss": settings.JWT_ISSUER,
            "exp": int((now - timedelta(minutes=5)).timestamp()),
            "iat": int((now - timedelta(minutes=10)).timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    client = TestClient(app, raise_server_exceptions=False)

    for path in ("/api/v1/zeiterfassung/history", "/api/v1/hinweise/zaehler"):
        r_ok = client.get(
            path,
            headers={"Origin": origin, "Authorization": f"Bearer {expired_token}"},
        )
        assert r_ok.status_code == 401
        assert r_ok.headers.get("access-control-allow-origin") == origin
        assert r_ok.headers.get("access-control-allow-credentials") == "true"
        assert "origin" in (r_ok.headers.get("vary") or "").lower()
        assert "x-request-id" in (r_ok.headers.get("access-control-expose-headers") or "").lower()
        assert r_ok.headers.get("www-authenticate") == "Bearer"
        assert r_ok.headers.get("X-Request-ID")

        r_evil = client.get(
            path,
            headers={
                "Origin": "https://evil.example.invalid",
                "Authorization": f"Bearer {expired_token}",
            },
        )
        assert r_evil.status_code == 401
        assert "access-control-allow-origin" not in r_evil.headers

    # POST /auth/refresh ist in PUBLIC_PATHS und laeuft durch CORSMiddleware
    from unittest.mock import AsyncMock
    from app.db.database import get_db

    async def _fake_get_db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = _fake_get_db
    try:
        r_refresh = client.post(
            "/api/v1/auth/refresh",
            json={},
            headers={"Origin": origin},
        )
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert r_refresh.status_code in (400, 401, 422)
    assert r_refresh.headers.get("access-control-allow-origin") == origin
    assert r_refresh.headers.get("access-control-allow-credentials") == "true"


def test_middleware_unexpected_auth_500_preserves_cors(monkeypatch):
    from app.core.auth import AuthService

    def _boom(_token: str):
        raise RuntimeError("unexpected decode failure")

    monkeypatch.setattr(AuthService, "decode_token", staticmethod(_boom))
    origin = settings.BACKEND_CORS_ORIGINS[0]
    client = TestClient(app, raise_server_exceptions=False)

    r_ok = client.get(
        "/api/v1/zeiterfassung/history",
        headers={"Origin": origin, "Authorization": "Bearer any-token"},
    )
    assert r_ok.status_code == 500
    assert r_ok.headers.get("access-control-allow-origin") == origin
    assert r_ok.headers.get("access-control-allow-credentials") == "true"

    r_evil = client.get(
        "/api/v1/zeiterfassung/history",
        headers={"Origin": "https://evil.example.invalid", "Authorization": "Bearer any-token"},
    )
    assert r_evil.status_code == 500
    assert "access-control-allow-origin" not in r_evil.headers
