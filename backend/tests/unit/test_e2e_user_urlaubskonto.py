"""Guard: "e2e_user.py create" also gives the journey account its vacation
accounts. Without them the vacation journey (frontend/e2e/antraege.spec.ts)
stays red on a fresh tenant: the backend answers 400 "Kein Urlaubskonto fuer
Jahr ... vorhanden." No database: the session is faked."""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant, TenantSettings
from app.models.urlaubskonto import Urlaubskonto
from scripts import e2e_user


def _dieses_jahr() -> int:
    return datetime.now(ZoneInfo("Europe/Berlin")).year


class _Session:
    """The script's selects on a tenant, its settings, accounts and vacation
    accounts. Rows handed to add() count as written once flushed."""

    def __init__(self) -> None:
        self.tenant = Tenant(id=uuid4(), name="Demo-Betrieb", slug="demo")
        self.vorhanden: list[Mitarbeiter] = []
        self.konten: list[Urlaubskonto] = []
        self.added: list[object] = []
        self.committed = False

    @asynccontextmanager
    async def begin_nested(self):
        yield

    def add(self, obj) -> None:
        self.added.append(obj)

    async def flush(self):
        # like Postgres: a new row gets its id with the INSERT
        for obj in self.added:
            if isinstance(obj, Mitarbeiter) and obj.id is None:
                obj.id = uuid4()

    async def commit(self):
        self.committed = True

    async def execute(self, stmt):
        sql, params = str(stmt), stmt.compile().params

        def zeile():
            if "FROM tenants" in sql:
                return self.tenant
            if "FROM tenant_settings" in sql:
                return next((o for o in self.added if isinstance(o, TenantSettings)), None)
            if "FROM mitarbeiter" in sql:
                return next(
                    (
                        m
                        for m in [*self.vorhanden, *self.added]
                        if isinstance(m, Mitarbeiter) and m.email == params["email_1"]
                    ),
                    None,
                )
            if "FROM urlaubskonten" in sql:
                return next(
                    (
                        k
                        for k in [*self.konten, *self.added]
                        if isinstance(k, Urlaubskonto)
                        and k.tenant_id == params["tenant_id_1"]
                        and k.user_id == params["user_id_1"]
                        and k.jahr == params["jahr_1"]
                    ),
                    None,
                )
            raise AssertionError(f"unexpected select: {sql}")

        return SimpleNamespace(scalar_one_or_none=zeile, scalars=lambda: SimpleNamespace(first=zeile))

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


async def _create(monkeypatch, session):
    monkeypatch.setattr(e2e_user, "_session", AsyncMock(return_value=lambda: session))
    monkeypatch.setattr("app.core.security.hash_password", lambda password: "hash")
    await e2e_user.create("StrongTestPass123!")


def _neue_konten(session):
    return [o for o in session.added if isinstance(o, Urlaubskonto)]


@pytest.mark.asyncio
async def test_new_journey_account_gets_this_and_next_year(monkeypatch):
    session = _Session()

    await _create(monkeypatch, session)

    jahr = _dieses_jahr()
    reise = next(
        m for m in session.added if isinstance(m, Mitarbeiter) and m.email == e2e_user.E2E_EMAIL
    )
    konten = _neue_konten(session)
    assert sorted(k.jahr for k in konten) == [jahr, jahr + 1]
    # the journey account only, not the admin
    assert {k.user_id for k in konten} == {reise.id}
    assert all(k.jahresanspruch_tage == Decimal("30") for k in konten)


@pytest.mark.asyncio
async def test_vacation_account_of_a_year_that_exists_is_kept(monkeypatch):
    session = _Session()
    jahr = _dieses_jahr()
    reise = Mitarbeiter(
        id=uuid4(), tenant_id=session.tenant.id, email=e2e_user.E2E_EMAIL, name="E2E Test", rolle="mitarbeiter"
    )
    alt = Urlaubskonto(tenant_id=session.tenant.id, user_id=reise.id, jahr=jahr, jahresanspruch_tage=Decimal("5"))
    session.vorhanden.append(reise)
    session.konten.append(alt)

    await _create(monkeypatch, session)

    assert [(k.jahr, k.user_id) for k in _neue_konten(session)] == [(jahr + 1, reise.id)]
    assert alt.jahresanspruch_tage == Decimal("5")


@pytest.mark.asyncio
async def test_second_create_adds_no_second_account(monkeypatch):
    # the second run would hit the unique index (tenant, person, year)
    session = _Session()

    await _create(monkeypatch, session)
    await _create(monkeypatch, session)

    assert len(_neue_konten(session)) == 2
