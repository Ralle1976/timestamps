"""Guard: the sandbox clone must not fail on model tables that no migration creates."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.models.tenant import Tenant
from app.services import demo_sandbox_bulk as bulk
from tests.unit.test_demo_sandbox_bulk_and_730d import _RecordingPostgresSession

# Model tables without a migration (they sit on UnmigratedBase): absent on
# every DB the Alembic chain and create_all on Base build
UNMIGRATED_TABLES = ("mutterschutz_profil", "beschaeftigungsverbot", "gefaehrdungsbeurteilung", "stillzeit")


@pytest.mark.asyncio
async def test_unmigrated_tables_are_skipped():
    # both halves would pass without a fix if the lists no longer named these tables
    assert set(UNMIGRATED_TABLES) <= bulk._CLONED_TABLE_NAMES
    assert {"beschaeftigungsverbot", "gefaehrdungsbeurteilung"} <= set(bulk._DELETE_TABLES)

    tpl_id, new_tid = uuid4(), uuid4()
    tpl = Tenant(id=tpl_id, name="Klon-Vorlage", slug="klon-vorlage", is_active=True, is_demo_sandbox=False)
    db = _RecordingPostgresSession(fehlende_tabellen=UNMIGRATED_TABLES)
    now = datetime.now(timezone.utc)

    sandbox = await bulk.clone_sandbox_bulk_postgres(
        db,
        template=tpl,
        new_tid=new_tid,
        slug="sandbox-ohne-muschg",
        name="Sandbox ohne MuSchG",
        now=now,
        expires_at=now,
    )

    assert sandbox.id == new_tid
    sql_list = [s for s, _ in db.executed]
    for tabelle in UNMIGRATED_TABLES:
        assert not any(f"INTO {tabelle} " in s for s in sql_list)
    assert any(s.startswith("INSERT INTO jugendschutz_verstoss ") for s in sql_list)

    db_del = _RecordingPostgresSession(fehlende_tabellen=UNMIGRATED_TABLES)
    await bulk.delete_sandbox_bulk_dependencies(db_del, new_tid)
    del_sql = [s for s, _ in db_del.executed]
    for tabelle in UNMIGRATED_TABLES:
        assert not any(f"DELETE FROM {tabelle} " in s for s in del_sql)
    assert any("DELETE FROM zeiteintrag " in s for s in del_sql)
