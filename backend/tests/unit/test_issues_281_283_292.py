"""Regression tests for GitHub issues #281, #283, and #292."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, Response
from starlette.requests import Request

from app.core.config import settings
from app.core.security import hash_password, verify_password, verify_token
from app.models.auth_schemas import RefreshRequest
from app.models.tenant import Tenant
from app.routers import auth as auth_router
from app.services import auth_service
from app.services import demo_sandbox_bulk as bulk
from app.services import demo_sandbox_service as dss


class _RowResult:
    def __init__(self, row=None):
        self._row = row

    def first(self):
        return self._row


class _FakeDb:
    def __init__(self, rows=None):
        self._rows = list(rows or ())
        self.executed: list[tuple[str, dict]] = []
        self.committed = False
        self.rolled_back = False

    async def execute(self, stmt, params=None):
        self.executed.append((str(stmt), dict(params or {})))
        row = self._rows.pop(0) if self._rows else None
        return _RowResult(row)

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True


def _req(path: str = "/api/v1/auth/demo-sandbox") -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [],
            "client": ("127.0.0.1", 12345),
        }
    )


def _mitarbeiter(tenant_id: UUID, *, token_version: int = 1):
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=tenant_id,
        email="sandbox-admin@demo.timestamps.local",
        vorname="Sabine",
        nachname="Mustermann",
        rolle="admin",
        kolonne_id=None,
        kolonne_mitgliedschaften=[],
        erfasst_eigene_zeit=False,
        erfassungsmodus="kommen_gehen",
        preferred_locale="de",
        is_active=True,
        token_version=token_version,
    )


# ---------------------------------------------------------------------------
# #281: UUID vs text-typed bind parameters in clone_sandbox_bulk_postgres
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_bulk_clone_uses_str_params_for_text_typed_placeholders():
    from sqlalchemy.ext.asyncio import AsyncSession

    class _FakeNested:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class _RecSession(AsyncSession):
        def __init__(self):
            self.calls: list[tuple[str, dict]] = []

        @property
        def bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def get_bind(self):
            return self.bind

        def begin_nested(self):
            return _FakeNested()

        def add(self, obj):
            return None

        async def flush(self):
            return None

        async def execute(self, stmt, params=None):
            self.calls.append((str(stmt), dict(params or {})))
            return SimpleNamespace(all=lambda: [], scalar=lambda: None, scalar_one_or_none=lambda: None)

    tpl_id = uuid4()
    new_tid = uuid4()
    tpl = Tenant(
        id=tpl_id,
        name="Mustermann Bau GmbH",
        slug="mustermann-bau",
        is_active=True,
        max_users=50,
        subscription_tier="enterprise",
        is_demo_sandbox=False,
    )
    now = datetime.now(timezone.utc)
    db = _RecSession()
    await bulk.clone_sandbox_bulk_postgres(
        db,
        template=tpl,
        new_tid=new_tid,
        slug="sandbox-281",
        name="Mustermann Bau GmbH (Sandbox)",
        now=now,
        expires_at=now + timedelta(hours=1),
    )

    inserts = [(s, p) for s, p in db.calls if s.startswith("INSERT INTO ")]
    assert inserts
    for sql, params in inserts:
        assert "CAST(:new_tid AS text)" not in sql
        assert "CAST(:tpl_id AS text)" not in sql
        if ":new_tid_text" in sql:
            assert type(params["new_tid_text"]) is str
            assert params["new_tid_text"] == str(new_tid)
        if ":tpl_id_text" in sql:
            assert type(params["tpl_id_text"]) is str
            assert params["tpl_id_text"] == str(tpl_id)
        if ":new_tid" in sql:
            assert isinstance(params["new_tid"], UUID)
        if ":tpl_id" in sql:
            assert isinstance(params["tpl_id"], UUID)


# ---------------------------------------------------------------------------
# #283: Demo-Sandbox expiry enforcement & token lifetime capping
# ---------------------------------------------------------------------------


def test_attach_sandbox_cookie_caps_max_age_to_remaining_ttl():
    resp = Response()
    tid = uuid4()
    exp = datetime.now(timezone.utc) + timedelta(minutes=10)
    dss.attach_sandbox_cookie(resp, _req(), tid, exp)
    set_cookie = resp.headers["set-cookie"]
    assert "Max-Age=" in set_cookie
    max_age_val = int(set_cookie.split("Max-Age=")[1].split(";")[0])
    assert 500 <= max_age_val <= 605


@pytest.mark.asyncio
async def test_ensure_sandbox_not_expired_enforces_db_deadline():
    tid = uuid4()
    # Non-sandbox tenant passes through without deadline cap
    db_regular = _FakeDb([(False, True, None)])
    assert await dss.ensure_sandbox_not_expired(db_regular, tid) is None

    # Active sandbox returns UTC deadline
    future = datetime.now(timezone.utc) + timedelta(minutes=25)
    db_active = _FakeDb([(True, True, future)])
    assert await dss.ensure_sandbox_not_expired(db_active, tid) == future

    # Expired sandbox is rejected even when no cookie was sent
    past = datetime.now(timezone.utc) - timedelta(seconds=5)
    db_expired = _FakeDb([(True, True, past)])
    with pytest.raises(HTTPException) as exc:
        await dss.ensure_sandbox_not_expired(db_expired, tid)
    assert exc.value.status_code == 401
    assert "abgelaufen" in exc.value.detail

    # Deactivated sandbox or missing expiry timestamp is also rejected
    for row in ((True, False, future), (True, True, None)):
        with pytest.raises(HTTPException) as exc_bad:
            await dss.ensure_sandbox_not_expired(_FakeDb([row]), tid)
        assert exc_bad.value.status_code == 401


def test_build_token_pair_caps_access_and_refresh_to_sandbox_deadline():
    m = _mitarbeiter(uuid4())
    deadline = datetime.now(timezone.utc) + timedelta(minutes=5)
    pair = auth_service.build_token_pair(m, max_expires_at=deadline)
    access_payload = verify_token(pair["access_token"], expected_type="access")
    refresh_payload = verify_token(pair["refresh_token"], expected_type="refresh")
    assert access_payload is not None
    assert refresh_payload is not None
    assert access_payload["exp"] <= int(deadline.timestamp()) + 1
    assert refresh_payload["exp"] <= int(deadline.timestamp()) + 1

    with pytest.raises(ValueError):
        auth_service.build_token_pair(m, max_expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))


@pytest.mark.asyncio
async def test_refresh_tokens_rejects_expired_sandbox_and_caps_active_sandbox(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    auth_router.limiter.reset()
    tid = uuid4()
    m = _mitarbeiter(tid, token_version=2)
    old_refresh = auth_service.build_token_pair(m)["refresh_token"]
    monkeypatch.setattr(auth_service, "load_by_sub", AsyncMock(return_value=m))

    # Expired sandbox -> 401 (no cookie required)
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    with pytest.raises(HTTPException) as exc:
        await auth_router.refresh_tokens(
            request=_req("/api/v1/auth/refresh"),
            data=RefreshRequest(refresh_token=old_refresh),
            db=_FakeDb([(True, True, past)]),
        )
    assert exc.value.status_code == 401
    assert "abgelaufen" in exc.value.detail

    # Active sandbox with 10 min left -> rotated tokens capped to 10 min (not 7d)
    soon = datetime.now(timezone.utc) + timedelta(minutes=10)
    resp = await auth_router.refresh_tokens(
        request=_req("/api/v1/auth/refresh"),
        data=RefreshRequest(refresh_token=old_refresh),
        db=_FakeDb([(True, True, soon)]),
    )
    new_refresh = verify_token(resp.refresh_token, expected_type="refresh")
    assert new_refresh is not None
    assert new_refresh["exp"] <= int(soon.timestamp()) + 1


@pytest.mark.asyncio
async def test_run_expired_sandbox_cleanup_once_commits(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    db = _FakeDb()

    class _Ctx:
        async def __aenter__(self):
            return db

        async def __aexit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(dss, "cleanup_expired_sandboxes", AsyncMock(return_value=2))
    removed = await dss.run_expired_sandbox_cleanup_once(lambda: _Ctx(), limit=15)
    assert removed == 2
    assert db.committed is True
    assert db.rolled_back is False


# ---------------------------------------------------------------------------
# #292: No passlib/bcrypt __about__ traceback warning on first hash per process
# ---------------------------------------------------------------------------


def test_first_password_hash_in_fresh_process_logs_no_bcrypt_version_traceback():
    backend_dir = Path(__file__).resolve().parents[2]
    script = (
        "import logging, sys; "
        "logging.basicConfig(level=logging.WARNING, stream=sys.stderr); "
        "from app.core.security import pwd_context; "
        "h = pwd_context.hash('UnitTestSecret!1'); "
        "assert pwd_context.verify('UnitTestSecret!1', h); "
        "assert not pwd_context.verify('WrongPass!2', h)"
    )
    child_env = {
        **os.environ,
        "JWT_SECRET": "unit-test-only-placeholder-not-a-secret-0123456789",
        "DATABASE_URL": "postgresql+asyncpg://unit:unit@127.0.0.1:5432/unit",
        "ENVIRONMENT": "test",
    }
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(backend_dir),
        capture_output=True,
        text=True,
        check=True,
        env=child_env,
    )
    combined = proc.stdout + proc.stderr
    assert "error reading bcrypt version" not in combined
    assert "__about__" not in combined
    assert "Traceback" not in combined

    # In-process roundtrip stays compatible with standard $2b$ bcrypt hashes
    hashed = hash_password("LegacyCompat!42")
    assert hashed.startswith("$2b$")
    assert verify_password("LegacyCompat!42", hashed) is True
    assert verify_password("Wrong!42", hashed) is False
