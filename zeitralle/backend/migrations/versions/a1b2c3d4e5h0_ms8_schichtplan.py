"""MS 8 Schichtplan: schicht_definitionen, schicht_zyklen, schicht_gruppen, schicht_zuordnungen

Revision ID: a1b2c3d4e5h0
Revises: f6a5b4c3d2e1
Create Date: 2026-12-08

Mehrschicht-Engine (TimeStamps v2 Welle 2, MS 8): Vier tenant-scoped
Tabellen fuer Schichtstammdaten, Zyklus-Muster, Besatzungsgruppen und
auditierte Zuordnungs-Overrides. Ausserdem das konfigurierbare
Beginn-Tag-Prinzip fuer Arbeitszeitkonto/Soll als neue Spalte
beginntag_prinzip auf tenant_settings ('schichtbeginn' Default,
'kalendertag' = Ist wird tag-genau um Mitternacht gesplittet).

Additive Migration — DDL aus dem ORM gerendert (CreateTable +
CreateIndex fuer alle Indizes aus __table_args__), IF NOT EXISTS haelt
das Upgrade idempotent gegen die per-Hand-gebootstrappete Server-DB
(Pattern wie f4a3b2c1d0e5).
"""

from typing import Sequence, Union

from alembic import op

from sqlalchemy import text, Index
from sqlalchemy.schema import CreateTable, CreateIndex

from app.models.schichtplan import (
    SchichtDefinition, SchichtZyklus, SchichtGruppe, SchichtZuordnung,
)

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5h0"
down_revision: Union[str, None] = "f6a5b4c3d2e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = (SchichtDefinition, SchichtZyklus, SchichtGruppe, SchichtZuordnung)


def upgrade() -> None:
    bind = op.get_bind()

    for model in _TABLES:
        ddl = str(CreateTable(model.__table__).compile(bind)).replace(
            "CREATE TABLE ", "CREATE TABLE IF NOT EXISTS "
        )
        op.execute(text(ddl))

        # Alle Indizes des Modells (Unique-/Check-Constraints rendert
        # CreateTable mit; Index()-Objekte aus __table_args__ nicht).
        for idx in model.__table_args__:
            if isinstance(idx, Index):
                ddl_idx = str(CreateIndex(idx).compile(bind)).replace(
                    "CREATE INDEX ", "CREATE INDEX IF NOT EXISTS "
                ).replace("CREATE UNIQUE INDEX ", "CREATE UNIQUE INDEX IF NOT EXISTS ")
                op.execute(text(ddl_idx))

    # Konfigurierbares Beginn-Tag-Prinzip fuer Arbeitszeitkonto/Soll
    op.execute(text(
        "ALTER TABLE tenant_settings "
        "ADD COLUMN IF NOT EXISTS beginntag_prinzip text NOT NULL DEFAULT 'schichtbeginn'"
    ))
    op.execute(text(
        "DO $$ BEGIN "
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_beginntag_prinzip "
        "CHECK (beginntag_prinzip IN ('schichtbeginn', 'kalendertag')); "
        "EXCEPTION WHEN duplicate_object THEN NULL; END $$;"
    ))


def downgrade() -> None:
    op.execute(text(
        "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_beginntag_prinzip"
    ))
    op.execute(text(
        "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS beginntag_prinzip"
    ))
    op.execute(text("DROP TABLE IF EXISTS schicht_zuordnungen CASCADE"))
    op.execute(text("DROP TABLE IF EXISTS schicht_gruppen CASCADE"))
    op.execute(text("DROP TABLE IF EXISTS schicht_zyklen CASCADE"))
    op.execute(text("DROP TABLE IF EXISTS schicht_definitionen CASCADE"))
