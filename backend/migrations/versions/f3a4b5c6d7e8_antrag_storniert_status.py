"""Antrag: Status 'storniert' with storno fields (#115 GoBD).

Revision ID: f3a4b5c6d7e8
Revises: f2a3b4c5d6e7
Create Date: 2026-12-19
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "f3a4b5c6d7e8"
down_revision: Union[str, None] = "f2a3b4c5d6e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS storniert_von UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL",
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS storniert_am TIMESTAMPTZ NULL",
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS storno_grund TEXT NULL",
    "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_status_values",
    (
        "ALTER TABLE antrag ADD CONSTRAINT check_status_values "
        "CHECK (status IN ('offen', 'gegenvorschlag', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'storniert', 'angezeigt'))"
    ),
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "UPDATE antrag SET status = 'zurückgezogen' WHERE status = 'storniert'",
    "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_status_values",
    (
        "ALTER TABLE antrag ADD CONSTRAINT check_status_values "
        "CHECK (status IN ('offen', 'gegenvorschlag', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'angezeigt'))"
    ),
    "ALTER TABLE antrag DROP COLUMN IF EXISTS storno_grund",
    "ALTER TABLE antrag DROP COLUMN IF EXISTS storniert_am",
    "ALTER TABLE antrag DROP COLUMN IF EXISTS storniert_von",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
