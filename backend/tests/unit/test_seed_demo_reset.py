"""seed_demo.py --reset on a database that only the migration chain built.

beschaeftigungsverbot and gefaehrdungsbeurteilung are model tables without a
migration (UnmigratedBase), so no Alembic chain or create_all builds them. The
hourly demo reset (docker-compose.demo.yml) must not fail on them. No
database: the session is faked, every DELETE on a missing table raises like
Postgres would.
"""
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from asyncpg import UndefinedTableError
from sqlalchemy.exc import ProgrammingError

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import seed_demo  # noqa: E402

from app.models.tenant import Tenant  # noqa: E402

# what the chain-only rehearsal database has: the MuSchG tables are missing
FEHLEN = {"beschaeftigungsverbot", "gefaehrdungsbeurteilung"}
VORHANDEN = {"vier_augen_freigaben", "maschinen_zeiteintraege", "einsaetze", "ressourcen",
             "stundenzettel_pos", "schicht_zuordnungen", "schicht_gruppen"}


class _ResetBisZurMandantenLoeschung(Exception):
    """Raised by the fake once the reset reaches the tenant delete."""


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _Session:
    def __init__(self):
        self.geloescht = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def execute(self, statement, params=None):
        sql = " ".join(str(statement).split())
        if sql.startswith("DELETE FROM tenants"):
            raise _ResetBisZurMandantenLoeschung
        if "to_regclass" in sql:
            # fehlende_tabellen answers with the missing names
            return _Result([(name,) for name in params["namen"] if name in FEHLEN])
        if sql.startswith("SELECT tenants"):
            return SimpleNamespace(scalar_one_or_none=lambda: Tenant(id=uuid.uuid4(), slug=seed_demo.DEMO_TENANT_SLUG))
        if sql.startswith("DELETE FROM "):
            tabelle = sql.split()[2]
            if tabelle in FEHLEN:
                raise ProgrammingError(sql, {}, UndefinedTableError(f'relation "{tabelle}" does not exist'))
            self.geloescht.append(tabelle)
        return _Result([])

    async def flush(self):
        return None


@pytest.mark.asyncio
async def test_reset_auf_reiner_migrations_db(monkeypatch):
    # the demo cron: DEMO_MODE on, never production
    monkeypatch.setattr(seed_demo, "settings", SimpleNamespace(DEMO_MODE=True, ENVIRONMENT="demo"))
    session = _Session()

    with pytest.raises(_ResetBisZurMandantenLoeschung):
        await seed_demo._seed_demo_session(lambda: session, pw_hash="x", reset=True)

    assert not (set(session.geloescht) & FEHLEN), session.geloescht
    assert VORHANDEN <= set(session.geloescht), session.geloescht
