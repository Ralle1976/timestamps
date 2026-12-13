"""Wave 0: canonical disponent role + GoBD soft-delete columns & partial unique indexes.

Revision ID: r1a2b3c4d5e6
Revises: q1a2b3c4d5e6
Create Date: 2026-12-12

- Extends mitarbeiter.check_rolle_values to allow canonical 'disponent' alongside
  existing 'projektleiter' rows (non-breaking).
- Adds is_active BOOLEAN NOT NULL DEFAULT true to:
  ressource_qualifikationen, ressource_stundensaetze, ressource_sperrzeiten, stundenzettel_pos.
- Converts unique constraints on ressource_qualifikationen, auftrag_leistungen, and
  stundenzettel_pos into partial unique indexes (WHERE is_active = true) so GoBD
  soft-deactivated rows retain history without blocking re-creation or GAEB re-import.
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "r1a2b3c4d5e6"
down_revision: Union[str, None] = "q1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    # 1. Canonical 'disponent' role alongside 'projektleiter'
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS mitarbeiter_rolle_check",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_rolle_values",
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_rolle_values CHECK ("
        "rolle IS NULL OR rolle IN ('admin', 'kolonnenführer', 'mitarbeiter', "
        "'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly')"
        ")"
    ),
    # 2. GoBD soft-delete is_active flags
    (
        "ALTER TABLE ressource_qualifikationen "
        "ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT true"
    ),
    (
        "ALTER TABLE ressource_stundensaetze "
        "ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT true"
    ),
    (
        "ALTER TABLE ressource_sperrzeiten "
        "ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT true"
    ),
    (
        "ALTER TABLE stundenzettel_pos "
        "ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT true"
    ),
    # 3. Partial unique indexes allowing historical deactivated records
    "ALTER TABLE ressource_qualifikationen DROP CONSTRAINT IF EXISTS uq_ressource_qualifikation",
    "DROP INDEX IF EXISTS uq_ressource_qualifikation",
    (
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_ressource_qualifikation "
        "ON ressource_qualifikationen (ressource_id, qualifikation_id) "
        "WHERE is_active = true"
    ),
    "ALTER TABLE auftrag_leistungen DROP CONSTRAINT IF EXISTS uq_leistung_pos_je_auftrag",
    "DROP INDEX IF EXISTS uq_leistung_pos_je_auftrag",
    (
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_leistung_pos_je_auftrag "
        "ON auftrag_leistungen (tenant_id, auftrag_id, pos_nummer) "
        "WHERE is_active = true"
    ),
    "ALTER TABLE stundenzettel_pos DROP CONSTRAINT IF EXISTS uq_stundenzettel_pos_auftrag_tag",
    "DROP INDEX IF EXISTS uq_stundenzettel_pos_auftrag_tag",
    (
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_stundenzettel_pos_auftrag_tag "
        "ON stundenzettel_pos (stundenzettel_id, auftrag_id, wochentag) "
        "WHERE is_active = true"
    ),
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "DROP INDEX IF EXISTS uq_stundenzettel_pos_auftrag_tag",
    (
        "ALTER TABLE stundenzettel_pos ADD CONSTRAINT uq_stundenzettel_pos_auftrag_tag "
        "UNIQUE (stundenzettel_id, auftrag_id, wochentag)"
    ),
    "DROP INDEX IF EXISTS uq_leistung_pos_je_auftrag",
    (
        "ALTER TABLE auftrag_leistungen ADD CONSTRAINT uq_leistung_pos_je_auftrag "
        "UNIQUE (tenant_id, auftrag_id, pos_nummer)"
    ),
    "DROP INDEX IF EXISTS uq_ressource_qualifikation",
    (
        "ALTER TABLE ressource_qualifikationen ADD CONSTRAINT uq_ressource_qualifikation "
        "UNIQUE (ressource_id, qualifikation_id)"
    ),
    "ALTER TABLE stundenzettel_pos DROP COLUMN IF EXISTS is_active",
    "ALTER TABLE ressource_sperrzeiten DROP COLUMN IF EXISTS is_active",
    "ALTER TABLE ressource_stundensaetze DROP COLUMN IF EXISTS is_active",
    "ALTER TABLE ressource_qualifikationen DROP COLUMN IF EXISTS is_active",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_rolle_values",
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_rolle_values CHECK ("
        "rolle IS NULL OR rolle IN ('admin', 'kolonnenführer', 'mitarbeiter', "
        "'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly')"
        ")"
    ),
]


def _execute(statement: str) -> None:
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _UPGRADE_STATEMENTS:
        _execute(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE_STATEMENTS:
        _execute(statement)
