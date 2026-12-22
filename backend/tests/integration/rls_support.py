"""Helpers of the RLS tests (#282): the NOBYPASSRLS role, two tenants, the request stub.

`timestamps_test_rls` mirrors the app role without BYPASSRLS
(scripts/testdb/roles.py), so the installed policies apply to everything these
helpers run. Nothing here replaces get_db: the tests exercise the real one.
"""
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import psycopg2
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.requests import Request as StarletteRequest

from app.core.config import settings
from app.db import database
from app.db.database import get_db
from scripts.testdb.roles import app_role_url, rls_role_url
from tests.integration.db_support import (
    ADMIN_ID,
    OTHER_TENANT_ID,
    OTHER_USER_ID,
    TENANT_ID,
    USER_ID,
    connect,
    database_url,
)
from tests.integration.stempel_support import einfuegen
from tests.integration.wave11_support import run

FOREIGN_USER_ID = uuid.UUID("22222222-2222-2222-2222-000000000001")
FOREIGN_EMAIL = "test@fremdbetrieb.de"
# what the binding sets for "no tenant": the audit policies cast the setting to uuid
NIL_UUID = "00000000-0000-0000-0000-000000000000"

SETTINGS = text(
    "SELECT current_setting('app.current_tenant_id', true), "
    "current_setting('app.current_user_id', true), "
    "current_setting('request.jwt.claims', true)"
)


def async_url(url: str) -> str:
    return url.replace("postgresql://", "postgresql+asyncpg://", 1)


class Request(StarletteRequest):
    """The real request class, reduced to what the binding reads: request.state."""

    def __init__(self, tenant_id=None, user_id=None, role=None):
        super().__init__({"type": "http", "state": {"tenant_id": tenant_id, "user_id": user_id, "role": role}})


def user_request(user_id=USER_ID, role="mitarbeiter") -> Request:
    return Request(TENANT_ID, user_id, role)


def admin_request() -> Request:
    return Request(TENANT_ID, ADMIN_ID, "admin")


def foreign_request() -> Request:
    return Request(OTHER_TENANT_ID, FOREIGN_USER_ID, "mitarbeiter")


def rows_as(url: str, sql: str, args=()) -> list:
    """Raw rows of a role outside the request path: the app role or the owner."""
    conn = psycopg2.connect(url)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()
    finally:
        conn.close()


def app_role_rows(sql: str, args=()) -> list:
    """What today's role (BYPASSRLS) sees - the contrast to every isolation test."""
    return rows_as(app_role_url(database_url()), sql, args)


def owner_rows(sql: str, args=()) -> list:
    """What the table owner sees; also the way to read what a test wrote."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()
    finally:
        conn.close()


@pytest.fixture
def two_tenants() -> dict:
    """Entries of tenant A (user, colleague, admin) and of tenant B; ids by name."""
    run(
        "INSERT INTO mitarbeiter (id, tenant_id, auth_user_id, email, name, rolle, "
        "erfasst_eigene_zeit, is_active) VALUES (%s, %s, %s, %s, 'Fremdperson', 'mitarbeiter', true, true)",
        [(str(FOREIGN_USER_ID), str(OTHER_TENANT_ID), str(FOREIGN_USER_ID), FOREIGN_EMAIL)],
    )
    now = datetime.now(timezone.utc)

    def entry(user_id, tenant_id=TENANT_ID, age_days=0) -> uuid.UUID:
        stamp = now - timedelta(days=age_days)
        return uuid.UUID(einfuegen(user_id=user_id, tenant_id=tenant_id, timestamp=stamp))

    return {
        "own": entry(USER_ID),
        "own2": entry(USER_ID),
        "old": entry(USER_ID, age_days=30),
        "colleague": entry(OTHER_USER_ID),
        "admin": entry(ADMIN_ID),
        "foreign": entry(FOREIGN_USER_ID, tenant_id=OTHER_TENANT_ID),
    }


@pytest.fixture
async def rls_pool(rls_role, monkeypatch):
    """The real get_db, on one pooled connection of the NOBYPASSRLS role, binding on.

    Only the session factory of the request path is re-pointed: the health check and
    the shutdown keep the engine of the app role (database._engine).
    """
    engine = create_async_engine(async_url(rls_role_url(database_url())), pool_size=1, max_overflow=0)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(database, "_async_session_factory", factory)
    monkeypatch.setattr(settings, "DB_RLS_TENANT_BINDING", True)
    try:
        yield engine
    finally:
        await engine.dispose()


@asynccontextmanager
async def get_db_session(request: Request):
    """The session the real get_db yields for this request; closed on exit."""
    generator = get_db(request)
    try:
        yield await anext(generator)
    finally:
        await generator.aclose()


async def bound_settings(session) -> tuple:
    """The three session settings inside the session's current transaction."""
    return tuple((await session.execute(SETTINGS)).one())
