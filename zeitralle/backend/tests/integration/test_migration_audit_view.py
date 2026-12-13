"""Integration: die Audit-Read-Model-Migration auf einer Legacy-DB.

Braucht eine echte Postgres-DB (DATABASE_URL aus app.core.config, via
.env.test vorgeladen - siehe Skill zeiterfassung-dev). Ohne DB: pytest.skip
mit ehrlichem Reason. Standard-Laeufe (pytest.ini addopts) ignorieren
tests/integration/ komplett.

Geprueft wird der Originalfehler: auf einer DB, auf der das Legacy-Skript
20250119_006_immutable_audit_log.sql gelaufen ist, existiert die Sicht
audit_log_chain_view mit der Spalte 'hash_length' an Position 13. Die
Migration c3d4e5f6a7b8 legt sie mit 'neuer_wert' an - mit CREATE OR REPLACE
VIEW scheitert das an der geaenderten Spaltenliste.
"""
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.integration

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_MIGRATION_PATH = (
    _BACKEND_ROOT / "migrations" / "versions" / "c3d4e5f6a7b8_audit_read_model.py"
)

# Die Sicht aus dem Legacy-Skript 006: 'hash_length' an Position 13,
# kein 'neuer_wert'. CREATE OR REPLACE funktioniert hier nicht - die
# Spaltenliste der bestehenden Sicht weicht ab, PG verlangt dafuer
# DROP + CREATE.
_LEGACY_VIEW = """
CREATE VIEW audit_log_chain_view AS
SELECT
    a.id,
    a.tenant_id,
    a.sequence_number,
    a.aktion,
    a.entitaet_typ,
    a.entitaet_id,
    a.user_id,
    m.name as user_name,
    a.timestamp,
    a.previous_hash,
    a.current_hash,
    CASE
        WHEN a.previous_hash = 'GENESIS' THEN 'GENESIS_BLOCK'
        ELSE 'CHAINED'
    END as block_type,
    LENGTH(a.current_hash) as hash_length
FROM audit_log a
LEFT JOIN mitarbeiter m ON a.user_id = m.id
"""


def _load_migration():
    spec = importlib.util.spec_from_file_location("audit_read_model", _MIGRATION_PATH)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


@pytest.fixture
async def conn():
    """Transaktion auf einer echten DB, am Ende Rollback (Postgres ist
    transaktional - auch DDL)."""
    from app.db.database import get_database_url

    engine = create_async_engine(get_database_url(), pool_pre_ping=True)
    try:
        async with engine.connect() as probe:
            await probe.execute(text("SELECT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(
            f"Postgres nicht erreichbar ({type(exc).__name__}) - "
            "Integration-Tests brauchen eine echte DB"
        )

    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            has_audit_log = await connection.scalar(
                text("SELECT count(*) FROM information_schema.tables WHERE table_name = 'audit_log'")
            )
            if not has_audit_log:
                pytest.skip("Tabelle audit_log fehlt (Schema nicht gebootstrapped)")
            yield connection
            await transaction.rollback()
    finally:
        await engine.dispose()


async def test_migration_gelingt_auf_legacy_db(conn):
    """Regression: auf der Legacy-DB brach die Migration komplett ab."""
    await conn.exec_driver_sql("DROP VIEW IF EXISTS audit_log_chain_view")
    await conn.exec_driver_sql(_LEGACY_VIEW)

    spalten_vorher = await conn.execute(
        text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'audit_log_chain_view' ORDER BY ordinal_position"
        )
    )
    assert "hash_length" in [row[0] for row in spalten_vorher]

    for statement in _load_migration().upgrade_statements():
        await conn.exec_driver_sql(statement)

    spalten_nachher = await conn.execute(
        text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'audit_log_chain_view' ORDER BY ordinal_position"
        )
    )
    namen = [row[0] for row in spalten_nachher]
    assert "neuer_wert" in namen
    assert "hash_length" not in namen


async def test_migration_ist_idempotent(conn):
    """Zweimal anwenden darf nicht scheitern."""
    for _ in range(2):
        for statement in _load_migration().upgrade_statements():
            await conn.exec_driver_sql(statement)
