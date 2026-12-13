"""Die Audit-Read-Model-Migration muss die Sicht vorher loeschen.

CREATE OR REPLACE VIEW kann die Spaltenliste nicht aendern: PG verlangt
dafuer ALTER VIEW ... RENAME COLUMN. Die alte 006-Sicht hatte an Position
13 'hash_length', diese Migration 'neuer_wert' - auf einer DB, auf der
das Legacy-Skript lief, bricht der Replace mit InvalidTableDefinitionError
ab und damit die gesamte Migration ('alembic upgrade head' scheitert).
"""
import importlib.util
from pathlib import Path

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
MIGRATION = VERSIONS / "c3d4e5f6a7b8_audit_read_model.py"


def _statements():
    spec = importlib.util.spec_from_file_location("audit_read_model", MIGRATION)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul.upgrade_statements()


def test_sicht_wird_vor_dem_neuanlegen_geloescht():
    statements = _statements()
    drop_index = next(
        (i for i, s in enumerate(statements) if "DROP VIEW" in s.upper()), None
    )
    create_index = next(
        (
            i
            for i, s in enumerate(statements)
            if s.strip().upper().startswith("CREATE VIEW")
        ),
        None,
    )

    assert drop_index is not None, "die Sicht wird nicht geloescht"
    assert create_index is not None, "die Sicht wird nicht neu angelegt"
    assert drop_index < create_index


def test_sicht_ist_neuer_wert_und_kein_hash_length():
    sql = " ".join(_statements())
    assert "neuer_wert" in sql
    assert "hash_length" not in sql


def test_migration_benutzt_create_or_replace_fuer_die_sicht_nicht():
    """CREATE OR REPLACE VIEW kann die Spaltenliste nicht aendern."""
    create = next(
        s for s in _statements() if s.strip().upper().startswith("CREATE VIEW")
    )
    assert "OR REPLACE" not in create.upper()
