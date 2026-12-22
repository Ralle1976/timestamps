"""Regression tests for GitHub #58: auto-create missing tenant_settings instead of 500."""
from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, get_current_user, require_tenant_admin
from app.core.limiter import limiter
from app.db.database import get_db
from app.main import app
from app.models.tenant import Tenant, TenantSettings
from app.routers import mfa as mfa_router
from app.services.auth_service import build_token_pair


class _InMemorySettingsSession:
    """AsyncSession test double supporting TenantSettingsRepo.get_or_create."""

    def __init__(self, initial_settings: TenantSettings | None = None):
        self.rows: list[TenantSettings] = [initial_settings] if initial_settings else []
        self.added: list[object] = []
        self.committed = False

    @asynccontextmanager
    async def begin_nested(self):
        yield

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        for obj in self.added:
            if isinstance(obj, TenantSettings) and obj not in self.rows:
                self.rows.append(obj)

    async def commit(self):
        self.committed = True

    async def rollback(self):
        pass

    async def execute(self, stmt):
        existing = self.rows[0] if self.rows else None
        return SimpleNamespace(
            scalar_one_or_none=lambda: existing,
            scalars=lambda: SimpleNamespace(
                first=lambda: existing,
                all=lambda: list(self.rows),
            ),
            first=lambda: (
                (existing.clock_drift_warn_sec, existing.clock_drift_block_sec)
                if existing
                else None
            ),
        )


def _admin_client(monkeypatch, session):
    limiter.reset()
    tid = uuid4()
    uid = uuid4()
    admin = SimpleNamespace(
        user_id=uid,
        tenant_id=tid,
        email="admin@demo.local",
        role="admin",
        mitarbeiter=SimpleNamespace(
            id=uid,
            tenant_id=tid,
            email="admin@demo.local",
            rolle="admin",
            is_active=True,
        ),
    )
    app.dependency_overrides[get_current_user] = lambda: admin
    app.dependency_overrides[require_tenant_admin] = lambda: admin
    app.dependency_overrides[get_current_tenant_id] = lambda: tid

    async def _db():
        yield session

    app.dependency_overrides[get_db] = _db
    token = build_token_pair(
        SimpleNamespace(
            id=uid,
            tenant_id=tid,
            email="admin@demo.local",
            rolle="admin",
            token_version=0,
        )
    )["access_token"]
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    return client, tid


@pytest.mark.asyncio
async def test_mfa_settings_laden_autocreated_when_missing():
    tid = uuid4()
    session = _InMemorySettingsSession(initial_settings=None)

    row = await mfa_router._settings_laden(session, tid)
    assert isinstance(row, TenantSettings)
    assert row.tenant_id == tid
    assert row.mfa_pflicht_aktiv is False


@pytest.mark.asyncio
async def test_mfa_login_herausforderung_and_status_succeed_without_settings_row(monkeypatch):
    tid = uuid4()
    uid = uuid4()
    session = _InMemorySettingsSession(initial_settings=None)
    mitarbeiter = SimpleNamespace(id=uid, tenant_id=tid, rolle="admin", email="a@demo.local")

    monkeypatch.setattr(mfa_router.mfa_service, "lade_totp", AsyncMock(return_value=None))
    monkeypatch.setattr(mfa_router.passkey_service, "zaehle_fuer_mitarbeiter", AsyncMock(return_value=0))

    challenge = await mfa_router.login_herausforderung(session, mitarbeiter)
    assert challenge is None
    assert len(session.rows) == 1

    status_resp = await mfa_router.mfa_status(
        db=session,
        current_user=SimpleNamespace(mitarbeiter=mitarbeiter),
    )
    assert status_resp.pflicht is False
    assert status_resp.enabled is False


def test_settings_endpoints_autocreate_missing_tenant_settings(monkeypatch):
    session = _InMemorySettingsSession(initial_settings=None)
    client, _tid = _admin_client(monkeypatch, session)
    try:
        # GET endpoints must auto-create defaults instead of 500 "tenant settings missing"
        r_mfa = client.get("/api/v1/settings/mfa-policy")
        assert r_mfa.status_code == 200, r_mfa.text
        assert r_mfa.json()["mfa_pflicht_aktiv"] is False

        r_arbzg = client.get("/api/v1/settings/arbzg")
        assert r_arbzg.status_code == 200, r_arbzg.text
        assert r_arbzg.json()["arbzg_zeitzone"] == "Europe/Berlin"

        r_drift = client.get("/api/v1/settings/clock-drift")
        assert r_drift.status_code == 200, r_drift.text
        assert r_drift.json() == {"clock_drift_warn_sec": 120, "clock_drift_block_sec": 600}

        r_zeit = client.get("/api/v1/settings/zeitquelle")
        assert r_zeit.status_code == 200, r_zeit.text
        assert r_zeit.json()["zeitquelle_modus"] == "system_ntp"
    finally:
        app.dependency_overrides.clear()
        limiter.reset()


def test_put_settings_endpoints_autocreate_when_missing(monkeypatch):
    from app.routers import settings as settings_router
    from app.routers import settings_arbzg as arbzg_router

    session = _InMemorySettingsSession(initial_settings=None)
    monkeypatch.setattr(settings_router, "AuditRepo", lambda _db: SimpleNamespace(log=AsyncMock()))
    monkeypatch.setattr(arbzg_router, "AuditRepo", lambda _db: SimpleNamespace(log=AsyncMock()))

    client, _tid = _admin_client(monkeypatch, session)
    try:
        r_mfa = client.put(
            "/api/v1/settings/mfa-policy",
            json={"mfa_pflicht_aktiv": True, "mfa_pflicht_alle_rollen": False, "mfa_pflicht_rollen": ["admin"]},
        )
        assert r_mfa.status_code == 200, r_mfa.text
        assert r_mfa.json()["mfa_pflicht_aktiv"] is True

        r_arbzg = client.put("/api/v1/settings/arbzg", json={"arbzg_zeitzone": "Europe/London"})
        assert r_arbzg.status_code == 200, r_arbzg.text
        assert r_arbzg.json()["arbzg_zeitzone"] == "Europe/London"

        r_drift = client.put(
            "/api/v1/settings/clock-drift",
            json={"clock_drift_warn_sec": 180, "clock_drift_block_sec": 900},
        )
        assert r_drift.status_code == 200, r_drift.text
        assert r_drift.json() == {"clock_drift_warn_sec": 180, "clock_drift_block_sec": 900}

        r_zeit = client.put(
            "/api/v1/settings/zeitquelle",
            json={"zeitquelle_modus": "system_ntp", "zeitserver_hosts": "ptbtime1.ptb.de"},
        )
        assert r_zeit.status_code == 200, r_zeit.text
        assert r_zeit.json()["zeitserver_hosts"] == "ptbtime1.ptb.de"
    finally:
        app.dependency_overrides.clear()
        limiter.reset()


@pytest.mark.asyncio
async def test_seed_admin_and_e2e_user_ensure_tenant_settings(monkeypatch):
    from app.models.mitarbeiter import Mitarbeiter
    from scripts import e2e_user, seed_admin

    tenant = Tenant(id=uuid4(), name="Demo-Betrieb", slug="demo")

    class _ScriptSession:
        def __init__(self):
            self.added = []
            self.committed = False
            self.settings_created = False

        @asynccontextmanager
        async def begin_nested(self):
            yield

        def add(self, obj):
            self.added.append(obj)
            if isinstance(obj, TenantSettings):
                self.settings_created = True

        async def flush(self):
            # like Postgres: a new row gets its id with the INSERT
            for obj in self.added:
                if isinstance(obj, Mitarbeiter) and obj.id is None:
                    obj.id = uuid4()

        async def commit(self):
            self.committed = True

        async def execute(self, stmt):
            sql_text = str(stmt)
            if "FROM tenants" in sql_text:
                return SimpleNamespace(scalars=lambda: SimpleNamespace(first=lambda: tenant))
            if "FROM tenant_settings" in sql_text:
                found = next((o for o in self.added if isinstance(o, TenantSettings)), None)
                return SimpleNamespace(scalar_one_or_none=lambda: found)
            return SimpleNamespace(
                scalars=lambda: SimpleNamespace(first=lambda: None),
                scalar_one_or_none=lambda: None,
            )

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    seed_sess = _ScriptSession()
    monkeypatch.setattr("app.db.database.init_db", AsyncMock())
    monkeypatch.setattr("app.db.database.close_db", AsyncMock())
    monkeypatch.setattr("app.db.database.get_session_factory", lambda: (lambda: seed_sess))

    await seed_admin.seed("StrongTestPass123!")
    assert seed_sess.settings_created is True
    assert seed_sess.committed is True

    e2e_sess = _ScriptSession()
    monkeypatch.setattr(e2e_user, "_session", AsyncMock(return_value=lambda: e2e_sess))
    await e2e_user.create("StrongTestPass123!")
    assert e2e_sess.settings_created is True
    assert e2e_sess.committed is True
