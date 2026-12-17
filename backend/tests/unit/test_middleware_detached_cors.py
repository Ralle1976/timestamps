"""Regression tests for GitHub #56: DetachedInstanceError in request logging middleware.

When a route raises HTTPException (403/404/409/422) or validation fails,
get_db rolls back and closes the AsyncSession, which expires and detaches
any SQLAlchemy ORM instance (e.g. state.user.mitarbeiter). Reading
mitarbeiter.rolle afterwards in log_requests_middleware (outside CORSMiddleware)
must never trigger DetachedInstanceError -> 500 without CORS headers.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import jwt
import pytest
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import make_transient_to_detached
from sqlalchemy.orm.attributes import instance_state
from sqlalchemy.orm.exc import DetachedInstanceError

from app.core.auth import TokenPayload, get_current_user
from app.core.config import settings
from app.core.middleware import request_context_extras
from app.db.database import get_db
from app.main import app
from app.models.mitarbeiter import Mitarbeiter


def _expire_and_detach(m: Mitarbeiter) -> None:
    """Simulate SQLAlchemy rollback() + close(): persistent instance becomes expired & detached."""
    if instance_state(m).key is None:
        make_transient_to_detached(m)
    instance_state(m)._expire(m.__dict__, set())


def _make_expired_detached_mitarbeiter(*, rolle: str = "admin") -> Mitarbeiter:
    """Create a real SQLAlchemy Mitarbeiter instance that is expired & detached,
    matching the exact state after get_db() rollback() + close()."""
    uid = uuid4()
    tid = uuid4()
    m = Mitarbeiter(
        id=uid,
        tenant_id=tid,
        auth_user_id=uid,
        email="detached@example.invalid",
        name="Detached User",
        vorname="Detached",
        nachname="User",
        rolle=rolle,
        is_active=True,
        erfasst_eigene_zeit=True,
    )
    _expire_and_detach(m)
    return m


def _auth_token(uid, tid) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(uid),
            "tenant_id": str(tid),
            "email": "detached@example.invalid",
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


def test_request_context_extras_never_raises_on_detached_mitarbeiter():
    detached = _make_expired_detached_mitarbeiter(rolle="admin")
    assert instance_state(detached).detached
    with pytest.raises(DetachedInstanceError):
        _ = detached.rolle

    payload = TokenPayload(
        {
            "sub": str(uuid4()),
            "tenant_id": str(uuid4()),
            "email": "detached@example.invalid",
            "role": "authenticated",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
    )
    payload.mitarbeiter = detached

    req = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/test",
            "headers": [],
        }
    )
    req.state.tenant_id = payload.tenant_id
    req.state.user_id = payload.user_id
    req.state.user = payload

    extras = request_context_extras(req)
    assert extras["tenant_id"] == str(payload.tenant_id)
    assert extras["user_id"] == str(payload.user_id)
    assert "role" in extras


class _DummyBody(BaseModel):
    count: int


@pytest.mark.parametrize(
    "method, path, payload, expected_status",
    [
        ("GET", "/api/v1/_test_gh56/403", None, 403),
        ("GET", "/api/v1/_test_gh56/404", None, 404),
        ("GET", "/api/v1/_test_gh56/409", None, 409),
        ("POST", "/api/v1/_test_gh56/422", {"count": "not-an-int"}, 422),
    ],
)
def test_authenticated_error_responses_preserve_status_and_cors_after_db_rollback(
    monkeypatch, method, path, payload, expected_status
):
    """Simulate real get_current_user + get_db rollback/close on 403/404/409/422
    and verify CORSMiddleware still adds Access-Control-Allow-Origin."""
    origin = "http://localhost:5173"
    uid = uuid4()
    tid = uuid4()

    # Build a fresh SQLAlchemy Mitarbeiter per request and expire+detach on rollback/close
    active_orm_objects: list[Mitarbeiter] = []

    async def _fake_resolve(db, auth_user_id, claim_tenant_id=None):
        m = Mitarbeiter(
            id=uid,
            tenant_id=tid,
            auth_user_id=uid,
            email="detached@example.invalid",
            name="Detached User",
            vorname="Detached",
            nachname="User",
            rolle="admin",
            is_active=True,
            erfasst_eigene_zeit=True,
        )
        active_orm_objects.append(m)
        return m

    async def _fake_get_db():
        fake_db = AsyncMock()
        try:
            yield fake_db
        except Exception:
            for m in active_orm_objects:
                _expire_and_detach(m)
            raise
        finally:
            for m in active_orm_objects:
                _expire_and_detach(m)

    router = APIRouter(prefix="/api/v1/_test_gh56")

    @router.get("/403")
    async def _r403(
        user: TokenPayload = Depends(get_current_user),
        db=Depends(get_db),
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Forbidden")

    @router.get("/404")
    async def _r404(
        user: TokenPayload = Depends(get_current_user),
        db=Depends(get_db),
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    @router.get("/409")
    async def _r409(
        user: TokenPayload = Depends(get_current_user),
        db=Depends(get_db),
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Conflict")

    @router.post("/422")
    async def _r422(
        user: TokenPayload = Depends(get_current_user),
        db=Depends(get_db),
        body: _DummyBody = ...,
    ):
        return {"ok": True}

    monkeypatch.setattr("app.core.auth.resolve_mitarbeiter", _fake_resolve)
    app.dependency_overrides[get_db] = _fake_get_db
    # Mount temporary test routes for this test, then remove them cleanly
    prev_routes_len = len(app.router.routes)
    app.include_router(router)
    try:
        token = _auth_token(uid, tid)
        client = TestClient(app, raise_server_exceptions=False)
        headers = {
            "Authorization": f"Bearer {token}",
            "Origin": origin,
        }
        if method == "GET":
            resp = client.get(path, headers=headers)
        else:
            resp = client.post(path, json=payload, headers=headers)

        assert resp.status_code == expected_status, resp.text
        assert resp.headers.get("access-control-allow-origin") == origin
        assert resp.headers.get("access-control-allow-credentials") == "true"
        assert "X-Request-ID" in resp.headers
    finally:
        del app.router.routes[prev_routes_len:]
        app.dependency_overrides.pop(get_db, None)
