"""Fehlzeiten-Typ krank_ohne_lfz (> 6 Wochen / Krankengeld) in antrag.check_typ_values.

Revision ID: q1a2b3c4d5e6
Revises: p1a2b3c4d5e6
Create Date: 2026-12-11

Erweitert den CHECK-Constraint check_typ_values auf Tabelle antrag um
'krank_ohne_lfz' (Krank ohne Lohnfortzahlung > 6 Wochen / Krankengeld §44 SGB V).
Idempotent ueber DROP CONSTRAINT IF EXISTS / ADD CONSTRAINT.
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "q1a2b3c4d5e6"
down_revision: Union[str, None] = "p1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS antrag_typ_check",
    "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_typ_values",
    (
        "ALTER TABLE antrag ADD CONSTRAINT check_typ_values CHECK ("
        "typ IN ('urlaub', 'krank', 'krank_ohne_lfz', 'gleitzeit', 'sonderurlaub', "
        "'unbezahlt', 'kind_krank', 'berufsschule', 'fortbildung', 'mutterschutz', "
        "'elternzeit', 'fza', 'kurzarbeit', 'saison_kug')"
        ")"
    ),
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_typ_values",
    (
        "ALTER TABLE antrag ADD CONSTRAINT check_typ_values CHECK ("
        "typ IN ('urlaub', 'krank', 'gleitzeit', 'sonderurlaub', "
        "'unbezahlt', 'kind_krank', 'berufsschule', 'fortbildung', 'mutterschutz', "
        "'elternzeit', 'fza', 'kurzarbeit', 'saison_kug')"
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
