"""The MS 13 migration creates its six tables with every model index, adds
exactly seven settings columns plus two constraints, and takes only those back.
Every upgrade statement must survive a second run on a partly migrated copy."""
import importlib.util
from pathlib import Path

import pytest

from app.models.hinweis import HinweisQuittung, MitarbeiterZertifikat
from app.models.kiosk_zugang import KioskLoginSperre, KioskZugang
from app.models.stundenzettel import Stundenzettel, StundenzettelPos

MIGRATION = next((Path(__file__).resolve().parents[2] / "migrations" / "versions").glob("c2d3e4f5a6b7_*.py"))
MODELS = (Stundenzettel, StundenzettelPos, KioskZugang, KioskLoginSperre, MitarbeiterZertifikat, HinweisQuittung)
TABLES = ["stundenzettel", "stundenzettel_pos", "kiosk_zugang", "kiosk_login_sperre", "mitarbeiter_zertifikate", "hinweis_quittung"]
COLUMNS = [
    "branche_preset", "module_flags", "preset_gewaehlt_am", "stundenzettel_selbstfreigabe",
    "pause_automatik_platzierung", "pause_automatik_uhrzeit", "hinweis_regeln",
]
CHECKS = ["check_branche_preset", "check_pause_automatik_platzierung"]


@pytest.fixture(scope="module")
def migration():
    spec = importlib.util.spec_from_file_location("ms13_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _column(statement: str) -> str:
    return statement.split("ADD COLUMN IF NOT EXISTS ")[1].split(" ")[0]


def test_upgrade_creates_tables_and_indexes(migration):
    statements = migration.upgrade_statements()
    created = [s for s in statements if s.startswith("CREATE TABLE IF NOT EXISTS")]

    assert [s.split()[5] for s in created] == TABLES
    # the parent comes first: stundenzettel_pos has a foreign key to stundenzettel
    assert statements.index(created[0]) < statements.index(created[1])

    indexes = [s for s in statements if s.lstrip().startswith(("CREATE INDEX", "CREATE UNIQUE INDEX"))]
    expected = sorted(index.name for model in MODELS for index in model.__table__.indexes)
    assert sorted(s.split(" IF NOT EXISTS ")[1].split()[0] for s in indexes) == expected
    assert all("IF NOT EXISTS" in s for s in indexes)


def test_table_ddl_is_single_statement(migration):
    # asyncpg cannot run several statements in one execute()
    tables = [s for s in migration.upgrade_statements() if s.startswith("CREATE TABLE")]

    assert all("COMMENT ON" not in s and s.count(";") <= 1 for s in tables)


def test_upgrade_adds_the_seven_columns(migration):
    statements = migration.upgrade_statements()
    columns = [s for s in statements if "ADD COLUMN IF NOT EXISTS" in s]

    assert [_column(s) for s in columns] == COLUMNS
    assert all(s.startswith("ALTER TABLE tenant_settings ") for s in columns)
    assert "DEFAULT 'bau_handwerk'" in columns[0]
    assert "module_flags JSONB" in columns[1] and "NOT NULL" not in columns[1]
    assert "hinweis_regeln JSONB" in columns[6] and "NOT NULL" not in columns[6]
    assert "DEFAULT '12:30:00'" in columns[5]


def test_string_defaults_are_single_quoted(migration):
    # server_default="'x'" is stored with its quotes; the existing DDL guard
    # only covers function defaults
    statements = " ".join(migration.upgrade_statements())

    assert "'''" not in statements
    assert "status TEXT DEFAULT 'entwurf' NOT NULL" in statements
    assert "branche_preset TEXT DEFAULT 'bau_handwerk' NOT NULL" in statements


def test_upgrade_sets_both_constraints(migration):
    statements = " ".join(migration.upgrade_statements())

    assert "DROP CONSTRAINT IF EXISTS check_branche_preset" in statements
    assert "ADD CONSTRAINT check_branche_preset CHECK (branche_preset IN (" in statements
    assert "DROP CONSTRAINT IF EXISTS check_pause_automatik_platzierung" in statements
    assert "ADD CONSTRAINT check_pause_automatik_platzierung CHECK (pause_automatik_platzierung IN ('mitte', 'fest'))" in statements


def test_second_run_is_harmless(migration):
    # the rehearsal applies the migration to a copy that may already carry parts of it
    statements = migration.upgrade_statements()

    assert all(
        "IF NOT EXISTS" in s or "IF EXISTS" in s or s.startswith("ALTER TABLE tenant_settings ADD CONSTRAINT")
        for s in statements
    )


def test_downgrade_takes_only_that_back(migration, monkeypatch):
    executed = []
    monkeypatch.setattr(migration.op, "execute", executed.append)

    migration.downgrade()

    assert [s.split()[-1] for s in executed[:2]] == CHECKS[::-1]
    assert [s.split()[-1] for s in executed[2:9]] == COLUMNS[::-1]
    assert [s.split()[4] for s in executed[9:]] == TABLES[::-1]
