"""The token-free routes of the app and the middleware's allow list must not
drift apart. This bug class reached production twice (login 2026-11-19,
password reset 2026-11-24): the route existed, but the auth middleware
answered 401 before the router was reached.
"""
from unittest.mock import Mock

import pytest
from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.middleware import tenant_context_middleware
from app.core.public_paths import PUBLIC_PATHS, PUBLIC_TAG


def _tagged_public_paths():
    # Via the OpenAPI schema: this FastAPI version includes routers lazily
    # (_IncludedRouter has no .routes), so app.routes cannot be walked.
    from app.main import app

    schema = app.openapi()
    return {
        path
        for path, operations in schema["paths"].items()
        if any(
            isinstance(operation, dict) and PUBLIC_TAG in operation.get("tags", [])
            for operation in operations.values()
        )
    }


def test_every_route_tagged_public_is_in_the_middleware_allow_list():
    paths = _tagged_public_paths()
    assert len(paths) >= 4, sorted(paths)
    missing = sorted(path for path in paths if path not in PUBLIC_PATHS)
    assert not missing, f"tagged public but blocked by the middleware: {missing}"


def test_password_reset_routes_are_tagged_public():
    paths = _tagged_public_paths()
    assert "/api/v1/auth/password-reset-request" in paths
    assert "/api/v1/auth/password-reset-confirm" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/admin/login" in paths
    assert "/api/v1/auth/refresh" in paths


def test_protected_auth_routes_are_not_tagged_public():
    paths = _tagged_public_paths()
    for protected in ("/api/v1/auth/me", "/api/v1/auth/logout", "/api/v1/auth/change-password", "/api/v1/auth/admin/reset-password"):
        assert protected not in paths
        assert protected not in PUBLIC_PATHS


def _request(path: str) -> Request:
    request = Mock(spec=Request)
    request.url.path = path
    request.method = "POST"
    request.headers = {}
    request.state = Mock()
    return request


@pytest.mark.asyncio
async def test_middleware_lets_public_routes_pass_without_a_token():
    for path in (
        "/api/v1/auth/login",
        "/api/v1/auth/admin/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/password-reset-request",
        "/api/v1/auth/password-reset-confirm",
    ):
        request = _request(path)
        response = JSONResponse({"ok": True})

        async def call_next(req):
            return response

        result = await tenant_context_middleware(request, call_next)

        assert result is response, f"{path} was not passed through without a token"


@pytest.mark.asyncio
async def test_middleware_still_demands_a_token_for_protected_routes():
    request = _request("/api/v1/auth/me")

    async def call_next(req):  # must not be reached
        raise AssertionError("protected route reached the router without a token")

    result = await tenant_context_middleware(request, call_next)

    assert isinstance(result, JSONResponse)
    assert result.status_code == 401
