"""Bauakte Ordnerstruktur & GoBD Storno-Felder auf auftrag_dokumente.

Revision ID: z1a2b3c4d5e6
Revises: y1a2b3c4d5e6
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op

revision: str = "z1a2b3c4d5e6"
down_revision: Union[str, None] = "y1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    "ALTER TABLE auftrag_dokumente ADD COLUMN IF NOT EXISTS ordner TEXT NOT NULL DEFAULT 'Allgemein'",
    "ALTER TABLE auftrag_dokumente ADD COLUMN IF NOT EXISTS storniert_am TIMESTAMPTZ NULL",
    "ALTER TABLE auftrag_dokumente ADD COLUMN IF NOT EXISTS storniert_von UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL",
    "ALTER TABLE auftrag_dokumente ADD COLUMN IF NOT EXISTS storno_grund TEXT NULL",
    "ALTER TABLE auftrag_dokumente DROP CONSTRAINT IF EXISTS check_auftrag_dok_ordner_len",
    (
        "ALTER TABLE auftrag_dokumente ADD CONSTRAINT check_auftrag_dok_ordner_len "
        "CHECK (char_length(btrim(ordner)) BETWEEN 1 AND 80)"
    ),
    (
        "CREATE INDEX IF NOT EXISTS ix_auftrag_dok_ordner "
        "ON auftrag_dokumente (tenant_id, auftrag_id, ordner, is_storniert)"
    ),
    """
    DO $$
    BEGIN
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'timestamps_app') THEN
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE auftrag_dokumente TO timestamps_app;
        END IF;
    END$$;
    """,
]

_DOWNGRADE_STATEMENTS = [
    "DROP INDEX IF EXISTS ix_auftrag_dok_ordner",
    "ALTER TABLE auftrag_dokumente DROP CONSTRAINT IF EXISTS check_auftrag_dok_ordner_len",
    "ALTER TABLE auftrag_dokumente DROP COLUMN IF EXISTS storno_grund",
    "ALTER TABLE auftrag_dokumente DROP COLUMN IF EXISTS storniert_von",
    "ALTER TABLE auftrag_dokumente DROP COLUMN IF EXISTS storniert_am",
    "ALTER TABLE auftrag_dokumente DROP COLUMN IF EXISTS ordner",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
