"""Real PostgreSQL 16 integration tests for GitHub issues #281, #283, #284, and #297."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import psycopg2
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.rls_poc import build_tenant_rls_statements
from app.core.security import verify_token
from app.db.database import get_db
from app.main import app
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.zeiteintrag import Zeiteintrag
from app.services.demo_sandbox_service import (
    SANDBOX_COOKIE_NAME,
    cleanup_expired_sandboxes,
    delete_sandbox_tenant,
)
from scripts.testdb.roles import RLS_ROLE, rls_role_url

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _async_db_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or os.environ["DATABASE_URL"]
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


def _sync_db_url() -> str:
    return _async_db_url().replace("postgresql+asyncpg://", "postgresql://")


async def _make_session_factory():
    engine = create_async_engine(
        _async_db_url(),
        pool_pre_ping=True,
        connect_args={"server_settings": {"timezone": "UTC"}},
    )
    return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.mark.asyncio
async def test_demo_sandbox_clone_reset_expiry_and_seed_reset_pg16(monkeypatch):
    """Covers #281 (bulk clone 200), #283 (expiry & cleanup), and #297 (seed --reset)."""
    import seed_demo

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "DEMO_DEFAULT_TENANT_SLUG", "mustermann-bau")

    engine, session_factory = await _make_session_factory()
    sandbox_ids: list[UUID] = []

    async def _override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        # 1. Seed fresh demo tenant and reset it once with extra Zeiteintrag stamps (#297)
        await seed_demo._seed_demo_session(session_factory, pw_hash="x" * 60, reset=True)

        async with session_factory() as db:
            demo_tenant = (
                await db.execute(select(Tenant).where(Tenant.slug == "mustermann-bau"))
            ).scalar_one()
            emp = (
                await db.execute(
                    select(Mitarbeiter).where(
                        Mitarbeiter.tenant_id == demo_tenant.id,
                        Mitarbeiter.erfasst_eigene_zeit.is_(True),
                    ).limit(1)
                )
            ).scalar_one()
            now_utc = datetime.now(timezone.utc)
            await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
            db.add(
                Zeiteintrag(
                    tenant_id=demo_tenant.id,
                    user_id=emp.id,
                    typ="kommen",
                    timestamp=now_utc - timedelta(minutes=30),
                    timestamp_gerundet=now_utc - timedelta(minutes=30),
                )
            )
            await db.commit()

        # Re-run seed --reset on used DB with zeiteintrag + audit trigger rows (#297)
        await seed_demo._seed_demo_session(session_factory, pw_hash="x" * 60, reset=True)

        # Verify zeiteintrag and audit_change_history triggers stayed enabled (tgenabled='O')
        conn = psycopg2.connect(_sync_db_url())
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT tgname, tgenabled
                    FROM pg_trigger
                    WHERE tgname IN ('audit_zeiteintrag_changes', 'audit_change_history_append_only_trg')
                    """
                )
                states = dict(cur.fetchall())
                assert states.get("audit_zeiteintrag_changes") == "O"
                assert states.get("audit_change_history_append_only_trg") == "O"
        finally:
            conn.close()

        # 2. Start isolated sandbox via HTTP endpoint (#281)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            start_resp = await client.post("/api/v1/auth/demo-sandbox", json={"rolle": "admin"})
            assert start_resp.status_code == 200, start_resp.text
            body = start_resp.json()
            sid_1 = UUID(body["sandbox_id"])
            sandbox_ids.append(sid_1)
            cookie_val = start_resp.cookies.get(SANDBOX_COOKIE_NAME)
            assert cookie_val
            tokens = body["tokens"]
            assert tokens is not None
            access_token = tokens["access_token"]
            refresh_token = tokens["refresh_token"]
            exp_dt = datetime.fromisoformat(body["sandbox_expires_at"].replace("Z", "+00:00"))

            # Refresh token must be capped to sandbox_expires_at, never 7 days (#283)
            refresh_payload = verify_token(refresh_token, expected_type="refresh")
            assert refresh_payload is not None
            assert refresh_payload["exp"] <= int(exp_dt.timestamp()) + 1

            # Active sandbox works with valid cookie
            me_ok = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {access_token}"},
                cookies={SANDBOX_COOKIE_NAME: cookie_val},
            )
            assert me_ok.status_code == 200

            # Reset sandbox endpoint also runs Bulk-SQL cleanly (#281)
            reset_resp = await client.post(
                "/api/v1/auth/demo-sandbox/reset",
                json={"rolle": "admin"},
                cookies={SANDBOX_COOKIE_NAME: cookie_val},
            )
            assert reset_resp.status_code == 200, reset_resp.text
            reset_body = reset_resp.json()
            sid_2 = UUID(reset_body["sandbox_id"])
            sandbox_ids.append(sid_2)
            assert sid_2 != sid_1
            cookie_2 = reset_resp.cookies.get(SANDBOX_COOKIE_NAME)
            access_2 = reset_body["tokens"]["access_token"]
            refresh_2 = reset_body["tokens"]["refresh_token"]

            # 3. Expire sandbox in DB (#283): BOTH with & without cookie must fail with 401
            past = datetime.now(timezone.utc) - timedelta(minutes=5)
            async with session_factory() as db:
                await db.execute(
                    text("UPDATE tenants SET sandbox_expires_at = :exp WHERE id = :tid"),
                    {"exp": past, "tid": sid_2},
                )
                await db.commit()

            me_with_cookie = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {access_2}"},
                cookies={SANDBOX_COOKIE_NAME: cookie_2},
            )
            assert me_with_cookie.status_code == 401

            client.cookies.clear()
            me_no_cookie = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {access_2}"},
            )
            assert me_no_cookie.status_code == 401

            refresh_expired = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": refresh_2},
            )
            assert refresh_expired.status_code == 401

            # 4. Standalone cleanup removes expired sandbox even without starting a new one (#283)
            async with session_factory() as db:
                removed = await cleanup_expired_sandboxes(db, limit=10)
                await db.commit()
                assert removed >= 1
                still_there = (
                    await db.execute(select(func.count()).select_from(Tenant).where(Tenant.id == sid_2))
                ).scalar()
                assert still_there == 0
    finally:
        app.dependency_overrides.pop(get_db, None)
        async with session_factory() as db:
            for sid in sandbox_ids:
                await delete_sandbox_tenant(db, sid)
            await db.commit()
        await engine.dispose()


def test_documented_rls_predicate_fails_closed_without_42704_or_22p02(rls_role):
    """Covers #284: NULLIF(current_setting('app.current_tenant_id', true), '')::uuid predicate."""
    table_name = f"rls_probe_tbl_{uuid4().hex[:8]}"
    tid_a = str(uuid4())
    tid_b = str(uuid4())

    # the owner builds table and policy, the role without BYPASSRLS of
    # scripts/testdb/roles.py runs the cases (#282) - no CREATEROLE needed
    conn = psycopg2.connect(_sync_db_url())
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE TABLE {table_name} (id int PRIMARY KEY, tenant_id uuid NOT NULL)"
            )
            cur.execute(
                f"INSERT INTO {table_name} (id, tenant_id) VALUES (1, %s), (2, %s)",
                (tid_a, tid_b),
            )
            stmts = build_tenant_rls_statements(
                table_name,
                allowed_tables={table_name},
            )
            for stmt in stmts:
                cur.execute(stmt)
            cur.execute(f"GRANT SELECT, INSERT ON {table_name} TO {RLS_ROLE}")
        conn.commit()

        probe = psycopg2.connect(rls_role_url(_sync_db_url()))
        probe.autocommit = False
        try:
            with probe.cursor() as cur:
                # Case 1: never set -> empty result (no 42704)
                cur.execute(f"SELECT id FROM {table_name} ORDER BY id")
                assert cur.fetchall() == []
            probe.rollback()

            with probe.cursor() as cur:
                # Case 2: valid tenant A context -> only row 1
                cur.execute("SELECT set_config('app.current_tenant_id', %s, true)", (tid_a,))
                cur.execute(f"SELECT id FROM {table_name} ORDER BY id")
                assert cur.fetchall() == [(1,)]
                # Case 3: cross-tenant INSERT rejected by WITH CHECK
                with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                    cur.execute(
                        f"INSERT INTO {table_name} (id, tenant_id) VALUES (3, %s)",
                        (tid_b,),
                    )
            probe.rollback()

            with probe.cursor() as cur:
                # Case 4: empty string (what a transaction leaves behind) -> empty result, no 22P02
                cur.execute("SELECT set_config('app.current_tenant_id', '', true)")
                cur.execute(f"SELECT id FROM {table_name} ORDER BY id")
                assert cur.fetchall() == []
            probe.rollback()
        finally:
            probe.close()
    finally:
        conn.rollback()
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {table_name}")
        conn.commit()
        conn.close()
