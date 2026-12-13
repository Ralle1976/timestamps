"""Performance-Indizes auf FK-Spalten rund um zeiteintrag (gegen O(N^2) CASCADE-Scans beim Sandbox-Cleanup).

Revision ID: z3c4d5e6f7a8
Revises: z2b3c4d5e6f7
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op

revision: str = "z3c4d5e6f7a8"
down_revision: Union[str, None] = "z2b3c4d5e6f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS idx_zeiteintrag_tenant ON zeiteintrag (tenant_id)",
    "CREATE INDEX IF NOT EXISTS idx_zeiteintrag_geklont_von ON zeiteintrag (geklont_von_zeiteintrag_id) WHERE geklont_von_zeiteintrag_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_zeiteintrag_leistungen_zeiteintrag ON zeiteintrag_leistungen (zeiteintrag_id) WHERE zeiteintrag_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_korrektur_antrag_zeiteintrag ON korrektur_antrag (zeiteintrag_id) WHERE zeiteintrag_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_korrektur_antrag_korrigierter ON korrektur_antrag (korrigierter_eintrag_id) WHERE korrigierter_eintrag_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_nachbearbeitungen_zeiteintrag ON nachbearbeitungen (zeiteintrag_id) WHERE zeiteintrag_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_gps_consent_zeiteintrag ON gps_consent (zeiteintrag_id) WHERE zeiteintrag_id IS NOT NULL",
]

_DOWNGRADE_STATEMENTS = [
    "DROP INDEX IF EXISTS idx_gps_consent_zeiteintrag",
    "DROP INDEX IF EXISTS idx_nachbearbeitungen_zeiteintrag",
    "DROP INDEX IF EXISTS idx_korrektur_antrag_korrigierter",
    "DROP INDEX IF EXISTS idx_korrektur_antrag_zeiteintrag",
    "DROP INDEX IF EXISTS idx_zeiteintrag_leistungen_zeiteintrag",
    "DROP INDEX IF EXISTS idx_zeiteintrag_geklont_von",
    "DROP INDEX IF EXISTS idx_zeiteintrag_tenant",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
