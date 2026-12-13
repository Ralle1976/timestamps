"""zeiteintrag storno statt DELETE (GoBD)

Revision ID: d6e5f4a3b2c1
Revises: c7d6e5f4a3b2
Create Date: 2026-11-23

GoBD (Buchfuehrung/Aufbewahrung): Zeiteintrags-Datensaetze duerfen nicht
physisch geloescht werden. Der DELETE-Endpoint wird zum Storno: Flags +
Pflichtbegruendung + AuditLog, die Zeile bleibt bestehen.

Additive migration — DDL wird aus app/models/zeiteintrag.py gerendert
(CreateColumn), Pattern wie c7d6e5f4a3b2. ADD COLUMN IF NOT EXISTS haelt
das Upgrade idempotent gegen die per-Hand-gebootstrappete Server-DB.

DSGVO-Abgrenzung: die GDPR-Loeschung (Art. 17, gdpr_deletion.py) bleibt
physisch/pseudonymisierend — das Recht auf Loeschung geht dem GoBD-
Archivprinzip fuer die PERSONENDATEN vor; storniert_von ist via
ondelete SET NULL anonymisierbar.
"""
from typing import Sequence, Union

from alembic import op

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateColumn

from app.models.zeiteintrag import Zeiteintrag

# revision identifiers, used by Alembic.
revision: str = "d6e5f4a3b2c1"
down_revision: Union[str, None] = "c7d6e5f4a3b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Storno-Spalten laut ORM (Reihenfolge = Definition im Modell)
_STORNO_SPALTEN = ("is_storniert", "storniert_am", "storniert_von", "storno_grund")

# FK wie im ORM: storniert_von -> mitarbeiter.id, SET NULL (DSGVO-Anonymisierung)
_FK_NAME = "fk_zeiteintrag_storniert_von_mitarbeiter"


def _add_column_sql(spalte: str) -> str:
    """ALTER TABLE ... ADD COLUMN IF NOT EXISTS aus der ORM-Spalte rendern."""
    col = Zeiteintrag.__table__.c[spalte]
    ddl = str(CreateColumn(col).compile(dialect=postgresql.dialect()))
    return f"ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS {ddl};"


_STATEMENTS = [_add_column_sql(spalte) for spalte in _STORNO_SPALTEN] + [
    # Postgres kennt kein ADD CONSTRAINT IF NOT EXISTS -> pg_constraint-Check
    f"""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint WHERE conname = '{_FK_NAME}'
        ) THEN
            ALTER TABLE zeiteintrag ADD CONSTRAINT {_FK_NAME}
                FOREIGN KEY (storniert_von)
                REFERENCES mitarbeiter(id)
                ON DELETE SET NULL;
        END IF;
    END $$;
    """,
]


def upgrade() -> None:
    for stmt in _STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    op.execute(
        f"ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS {_FK_NAME};"
    )
    for spalte in reversed(_STORNO_SPALTEN):
        op.execute(f"ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS {spalte};")
