"""Archivtabellen an das aktuelle Schema angleichen

Revision ID: e1f2a3b4c5d6
Revises: d4e5f6a7b8c9
Create Date: 2026-11-26

Die Archivfunktionen (backend/migrations/base_sql/20250119_007_archive_schema.sql)
sind gegen das Schema geschrieben, das es 2025 gab. Die Quelltabellen sind
seitdem weitergewandert - die Archivfunktion lief deshalb ins Leere:

  - zeiteintrag: GPS steht jetzt in gps_lat/gps_lng statt in koordinaten,
    foto_url/erstellt_von/geaendert_von/geaendert_am gibt es nicht mehr
  - antrag: anzahl_tage und kommentar gibt es nicht mehr, dafuer
    dauer_stunden und ablehnungsgrund
  - die Typen und Status-Werte der Quelltabellen sind gewachsen

Die Archivtabellen selbst bekommen ihre Spalten nicht neu (in der
Produktion liegen schon Archive drin): die Funktion mappt auf die
bestehenden Spalten, NULL fuer die entfallenen. Nur die CHECK-Constraints
und die zwei neuen Spalten kommen dazu.

Idempotent: IF NOT EXISTS / DROP CONSTRAINT IF EXISTS.
"""
from typing import List, Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_UPGRADE_STATEMENTS: List[str] = [
    # Die Spalten der Archivtabelle bleiben unveraendert (in der
    # Produktion liegen schon Archive darin). Die Quelltabelle hat
    # sich aber weiterentwickelt: GPS steht jetzt in gps_lat/gps_lng
    # statt in koordinaten, Foto und Bearbeitungsspalten gibt es
    # nicht mehr. Die fehlenden Werte werden als NULL archiviert.
    "ALTER TABLE antrag_archive ADD COLUMN IF NOT EXISTS dauer_stunden NUMERIC(10,2)",
    "ALTER TABLE antrag_archive ADD COLUMN IF NOT EXISTS ablehnungsgrund TEXT",
    # Die CHECK-Constraints der Archivtabellen an die aktuellen Werte der
    # Quelltabellen angleichen - sonst schlaegt das Archivieren fehl.
    "ALTER TABLE zeiteintrag_archive DROP CONSTRAINT IF EXISTS zeiteintrag_archive_typ_check",
    (
        "ALTER TABLE zeiteintrag_archive ADD CONSTRAINT zeiteintrag_archive_typ_check "
        "CHECK (typ IN ('kommen', 'gehen', 'pause_start', 'pause_ende', 'dienstgang'))"
    ),
    "ALTER TABLE antrag_archive DROP CONSTRAINT IF EXISTS antrag_archive_typ_check",
    (
        "ALTER TABLE antrag_archive ADD CONSTRAINT antrag_archive_typ_check "
        "CHECK (typ IN ('urlaub', 'krank', 'gleitzeit', 'sonderurlaub', 'unbezahlt'))"
    ),
    "ALTER TABLE antrag_archive DROP CONSTRAINT IF EXISTS antrag_archive_status_check",
    (
        "ALTER TABLE antrag_archive ADD CONSTRAINT antrag_archive_status_check "
        "CHECK (status IN ('offen', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'angezeigt'))"
    ),
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE antrag_archive DROP CONSTRAINT IF EXISTS antrag_archive_status_check",
    (
        "ALTER TABLE antrag_archive ADD CONSTRAINT antrag_archive_status_check "
        "CHECK (status IN ('ausstehend', 'genehmigt', 'abgelehnt'))"
    ),
    "ALTER TABLE antrag_archive DROP CONSTRAINT IF EXISTS antrag_archive_typ_check",
    (
        "ALTER TABLE antrag_archive ADD CONSTRAINT antrag_archive_typ_check "
        "CHECK (typ IN ('urlaub', 'krank', 'sonderurlaub', 'überstunden_abbau'))"
    ),
    "ALTER TABLE zeiteintrag_archive DROP CONSTRAINT IF EXISTS zeiteintrag_archive_typ_check",
    (
        "ALTER TABLE zeiteintrag_archive ADD CONSTRAINT zeiteintrag_archive_typ_check "
        "CHECK (typ IN ('kommen', 'gehen', 'pause_start', 'pause_ende'))"
    ),
    "ALTER TABLE antrag_archive DROP COLUMN IF EXISTS ablehnungsgrund",
    "ALTER TABLE antrag_archive DROP COLUMN IF EXISTS dauer_stunden",
]


def _execute(statement: str) -> None:
    # exec_driver_sql statt op.execute: op.execute koerziert Strings nach
    # text() und parst ':name' als Bind-Param. exec_driver_sql reicht das
    # Statement roh an den Treiber durch.
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _UPGRADE_STATEMENTS:
        _execute(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE_STATEMENTS:
        _execute(statement)
