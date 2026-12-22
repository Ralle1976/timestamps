"""The #232 migration swaps the table-wide UNIQUE constraint of the shift
assignments for a partial unique index over the active rows only. The model
names the same index, so a fresh install (the ms8 migration renders its DDL
from the models) and an upgraded database end up alike. The real run against
PostgreSQL is in tests/integration/test_schichtplan_ersetzung.py."""
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex

from app.models.schichtplan import SchichtZuordnung

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
ALT = "unique_schicht_zuordnung_tenant_user_tag_def"
NEU = "unique_schicht_zuordnung_aktiv_tenant_user_tag_def"
SPALTEN = "tenant_id, user_id, datum, schicht_definition_id"
INDEX = (
    f"CREATE UNIQUE INDEX IF NOT EXISTS {NEU} ON schicht_zuordnungen ({SPALTEN})"
    " WHERE is_storniert = false"
)


@pytest.fixture(scope="module")
def migration():
    treffer = sorted(VERSIONS.glob("f2a3b4c5d6e7_*.py"))
    assert treffer, "the migration of #232 is missing"
    spec = importlib.util.spec_from_file_location("schichtplan_ersetzung_migration", treffer[0])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Op:
    """Takes the place of alembic.op and notes what the migration executes."""

    def __init__(self, zwillinge=0):
        self.ausgefuehrt = []
        self.zwillinge = zwillinge

    def execute(self, anweisung):
        self.ausgefuehrt.append(str(anweisung))
        return self

    def scalar(self):
        return self.zwillinge

    def get_bind(self):
        return self


def test_upgrade_legt_partiellen_index_an(migration, monkeypatch):
    op = _Op()
    monkeypatch.setattr(migration, "op", op)

    migration.upgrade()
    migration.upgrade()  # idempotent against a second run

    assert op.ausgefuehrt == [
        f"ALTER TABLE schicht_zuordnungen DROP CONSTRAINT IF EXISTS {ALT}",
        INDEX,
        f"ALTER TABLE schicht_zuordnungen DROP CONSTRAINT IF EXISTS {ALT}",
        INDEX,
    ]


def test_downgrade_holt_constraint_zurueck(migration, monkeypatch):
    op = _Op()
    monkeypatch.setattr(migration, "op", op)

    migration.downgrade()

    assert op.ausgefuehrt[1:] == [
        f"DROP INDEX IF EXISTS {NEU}",
        f"ALTER TABLE schicht_zuordnungen ADD CONSTRAINT {ALT} UNIQUE ({SPALTEN})",
    ]
    assert "schicht_zuordnungen" in op.ausgefuehrt[0]


def test_downgrade_mit_ersetzter_zuordnung_bricht_ab(migration, monkeypatch):
    # Storniert rows stay (GoBD), so the old constraint cannot return where a
    # replaced assignment exists; the index must survive that attempt.
    op = _Op(zwillinge=2)
    monkeypatch.setattr(migration, "op", op)

    with pytest.raises(RuntimeError, match=NEU):
        migration.downgrade()

    assert len(op.ausgefuehrt) == 1


def test_frische_installation_rendert_denselben_index():
    index = next(i for i in SchichtZuordnung.__table__.indexes if i.name == NEU)

    assert str(CreateIndex(index).compile(dialect=postgresql.dialect())) == INDEX.replace(
        " IF NOT EXISTS", ""
    )
    assert ALT not in {c.name for c in SchichtZuordnung.__table__.constraints}
