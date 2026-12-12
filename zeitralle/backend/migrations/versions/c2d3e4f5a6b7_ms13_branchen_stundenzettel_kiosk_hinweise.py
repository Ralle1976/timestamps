"""MS 13: Branchen-Presets, Projekt-Stundenzettel, Kiosk-Terminal, Mahnwesen

Revision ID: c2d3e4f5a6b7
Revises: k1a2b3c4d5e6
Create Date: 2026-12-08

Sechs tenant-scoped Tabellen (Stundenzettel, StundenzettelPos, KioskZugang,
KioskLoginSperre, MitarbeiterZertifikat, HinweisQuittung) und sieben Spalten
auf tenant_settings: Branchen-Preset und Modul-Flags, Selbstfreigabe der
Stundenzettel, Platzierung und Uhrzeit der Pausenautomatik, Hinweisregeln.

Additive und wiederholbar: Das DDL wird aus den ORM-Modellen gerendert, mit
IF NOT EXISTS (Muster wie a1b2c3d4e5h0). Die zwei Check-Constraints werden
vor dem Anlegen explizit entfernt, damit ein zweiter Lauf sie nicht
doppelt anlegt (Muster wie d4e5f6a7b8c9).
"""
from typing import List, Sequence, Union

from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateColumn, CreateIndex, CreateTable

from app.models.hinweis import HinweisQuittung, MitarbeiterZertifikat
from app.models.kiosk_zugang import KioskLoginSperre, KioskZugang
from app.models.stundenzettel import Stundenzettel, StundenzettelPos
from app.models.tenant import TenantSettings

# revision identifiers, used by Alembic.
revision: str = "c2d3e4f5a6b7"
down_revision: Union[str, None] = "k1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Children after their parents: stundenzettel_pos references stundenzettel.
_TABLES = (
    Stundenzettel, StundenzettelPos, KioskZugang, KioskLoginSperre,
    MitarbeiterZertifikat, HinweisQuittung,
)
SETTINGS = "tenant_settings"
_SPALTEN = (
    "branche_preset", "module_flags", "preset_gewaehlt_am",
    "stundenzettel_selbstfreigabe", "pause_automatik_platzierung",
    "pause_automatik_uhrzeit", "hinweis_regeln",
)
_CONSTRAINTS = (
    ("check_branche_preset",
     "branche_preset IN ('buero_agentur', 'einzelbetrieb', 'bau_handwerk', "
     "'industrie_schicht', 'gastro_pflege')"),
    ("check_pause_automatik_platzierung",
     "pause_automatik_platzierung IN ('mitte', 'fest')"),
)
_DIALEKT = postgresql.dialect()


def _index_ddl(index) -> str:
    ddl = str(CreateIndex(index).compile(dialect=_DIALEKT)).strip()
    return ddl.replace("CREATE INDEX ", "CREATE INDEX IF NOT EXISTS ").replace(
        "CREATE UNIQUE INDEX ", "CREATE UNIQUE INDEX IF NOT EXISTS "
    )


def _tabellen_statements() -> List[str]:
    statements = []
    for model in _TABLES:
        table = model.__table__
        statements.append(str(CreateTable(table, if_not_exists=True).compile(dialect=_DIALEKT)).strip())
        # table.indexes holds the Index() objects of __table_args__ as well as
        # the implicit ones of index=True columns; CreateTable emits neither.
        for index in sorted(table.indexes, key=lambda i: i.name):
            statements.append(_index_ddl(index))
    return statements


def _spalten_statements() -> List[str]:
    return [
        f"ALTER TABLE {SETTINGS} ADD COLUMN IF NOT EXISTS "
        f"{CreateColumn(TenantSettings.__table__.c[name]).compile(dialect=_DIALEKT)}"
        for name in _SPALTEN
    ]


def _constraint_statements() -> List[str]:
    statements = []
    for name, bedingung in _CONSTRAINTS:
        # DROP before ADD keeps the upgrade repeatable when the constraint exists
        statements.append(f"ALTER TABLE {SETTINGS} DROP CONSTRAINT IF EXISTS {name}")
        statements.append(f"ALTER TABLE {SETTINGS} ADD CONSTRAINT {name} CHECK ({bedingung})")
    return statements


def upgrade_statements() -> List[str]:
    return _tabellen_statements() + _spalten_statements() + _constraint_statements()


def downgrade_statements() -> List[str]:
    statements = [f"ALTER TABLE {SETTINGS} DROP CONSTRAINT IF EXISTS {name}" for name, _ in reversed(_CONSTRAINTS)]
    statements += [f"ALTER TABLE {SETTINGS} DROP COLUMN IF EXISTS {name}" for name in reversed(_SPALTEN)]
    # CASCADE drops the indexes with their table
    statements += [f"DROP TABLE IF EXISTS {model.__tablename__} CASCADE" for model in reversed(_TABLES)]
    return statements


def upgrade() -> None:
    for statement in upgrade_statements():
        op.execute(statement)


def downgrade() -> None:
    for statement in downgrade_statements():
        op.execute(statement)
