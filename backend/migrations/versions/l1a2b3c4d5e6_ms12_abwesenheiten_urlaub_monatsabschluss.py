"""MS 12: abwesenheitsarten, betriebsferien, urlaubskonten, monatsabschluesse + feiertag.halber_tag + antrag typ-check

Revision ID: l1a2b3c4d5e6
Revises: c2d3e4f5a6b7
Create Date: 2026-12-08

MS 12 (Urlaubskonto-Engine, Abwesenheitskatalog, Betriebsferien,
3-Stufen-Monatsabschluss): Vier tenant-scoped Tabellen. Ausserdem
feiertag.halber_tag (24.12./31.12. zaehlen als halber Arbeitstag) und
der erweiterte antrag typ-Check (13 Katalog-Codes, stabile Codes des
Abwesenheitskatalogs).

Additive Migration — DDL aus dem ORM gerendert (CreateTable +
CreateIndex), IF NOT EXISTS haelt das Upgrade idempotent gegen die
per-Hand-gebootstrappete Server-DB (Pattern wie a1b2c3d4e5h0).
"""

from typing import Sequence, Union

from alembic import op

from sqlalchemy import text, Index
from sqlalchemy.schema import CreateTable, CreateIndex

from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.urlaubskonto import Urlaubskonto
from app.models.monatsabschluss import Monatsabschluss

# revision identifiers, used by Alembic.
revision: str = "l1a2b3c4d5e6"
down_revision: Union[str, None] = "c2d3e4f5a6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = (Abwesenheitsart, Betriebsferien, Urlaubskonto, Monatsabschluss)

_ANTRAG_TYP_CHECK = (
    "typ IN ('urlaub', 'krank', 'gleitzeit', 'sonderurlaub', 'unbezahlt', "
    "'kind_krank', 'berufsschule', 'fortbildung', 'mutterschutz', "
    "'elternzeit', 'fza', 'kurzarbeit', 'saison_kug')"
)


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

    # Halbe Feiertage (24.12./31.12.) fuer Bestands-DBs
    op.execute(text(
        "ALTER TABLE feiertag "
        "ADD COLUMN IF NOT EXISTS halber_tag boolean NOT NULL DEFAULT false"
    ))

    # Antrag-Typen: 13 Katalog-Codes (Constraint nur ersetzen, wenn anders)
    op.execute(text(
        "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_typ_values"
    ))
    op.execute(text(
        "DO $$ BEGIN "
        "ALTER TABLE antrag ADD CONSTRAINT check_typ_values "
        f"CHECK ({_ANTRAG_TYP_CHECK}); "
        "EXCEPTION WHEN duplicate_object THEN NULL; END $$;"
    ))


def downgrade() -> None:
    op.execute(text(
        "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_typ_values"
    ))
    op.execute(text(
        "DO $$ BEGIN "
        "ALTER TABLE antrag ADD CONSTRAINT check_typ_values "
        "CHECK (typ IN ('urlaub', 'krank', 'gleitzeit', 'sonderurlaub', 'unbezahlt')); "
        "EXCEPTION WHEN duplicate_object THEN NULL; END $$;"
    ))
    op.execute(text(
        "ALTER TABLE feiertag DROP COLUMN IF EXISTS halber_tag"
    ))
    op.execute(text("DROP TABLE IF EXISTS monatsabschluesse CASCADE"))
    op.execute(text("DROP TABLE IF EXISTS urlaubskonten CASCADE"))
    op.execute(text("DROP TABLE IF EXISTS betriebsferien CASCADE"))
    op.execute(text("DROP TABLE IF EXISTS abwesenheitsarten CASCADE"))
