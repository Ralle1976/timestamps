"""Exklusiver Erfassungsmodus pro Mitarbeiter (kommen_gehen | auftragsbezogen | kolonne | multikolonne).

Revision ID: z2b3c4d5e6f7
Revises: z1a2b3c4d5e6
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op

revision: str = "z2b3c4d5e6f7"
down_revision: Union[str, None] = "z1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS erfassungsmodus TEXT NOT NULL DEFAULT 'kommen_gehen'",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_erfassungsmodus_values",
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_erfassungsmodus_values "
        "CHECK (erfassungsmodus IN ('kommen_gehen', 'auftragsbezogen', 'kolonne', 'multikolonne'))"
    ),
    (
        "UPDATE mitarbeiter SET erfassungsmodus = 'kolonne' "
        "WHERE rolle = 'kolonnenführer' AND erfassungsmodus = 'kommen_gehen'"
    ),
]

_DOWNGRADE_STATEMENTS = [
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_erfassungsmodus_values",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS erfassungsmodus",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
