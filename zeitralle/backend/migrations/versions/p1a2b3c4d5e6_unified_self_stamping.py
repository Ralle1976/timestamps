"""Strikte Admin-Trennung & Rollen-Matrix: check_admin_readonly_kein_stempel

Revision ID: p1a2b3c4d5e6
Revises: o1a2b3c4d5e6
Create Date: 2026-12-11

Setzt die konsistente Rollen-Matrix auf DB-Ebene durch:
- Entfernt den alten DB-CHECK check_backoffice_kein_stempel (und etwaigen
  check_readonly_kein_stempel).
- Erzwingt check_admin_readonly_kein_stempel: weder admin noch pruefer_readonly
  duerfen im Verwaltungs-/Prueferkonto selbst stempeln (erfasst_eigene_zeit = false).
- Aktive Mitarbeiter/Kolonnenfuehrer/Nicht-Admin-Konten behalten/erhalten
  erfasst_eigene_zeit = true.

Idempotent: IF EXISTS / IS DISTINCT FROM.
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "p1a2b3c4d5e6"
down_revision: Union[str, None] = "o1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_UPGRADE_STATEMENTS: List[str] = [
    # 1) Alte Constraints idempotent entfernen.
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_backoffice_kein_stempel",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_readonly_kein_stempel",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_admin_readonly_kein_stempel",
    # 2) Admin- und Read-only-Konten sicher auf false stellen, bevor der CHECK greift.
    (
        "UPDATE mitarbeiter SET erfasst_eigene_zeit = false "
        "WHERE rolle IN ('admin', 'pruefer_readonly') "
        "AND erfasst_eigene_zeit IS DISTINCT FROM false"
    ),
    # 3) Strikter CHECK: admin und pruefer_readonly stempeln nie im eigenen Konto.
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_admin_readonly_kein_stempel "
        "CHECK (NOT (erfasst_eigene_zeit AND rolle IN ('admin', 'pruefer_readonly')))"
    ),
    # 4) Aktive Nicht-Admin-/Nicht-Readonly-Konten (Mitarbeiter, Kolonnenfuehrer etc.)
    #    behalten/erhalten ihr Selbst-Stempeln.
    (
        "UPDATE mitarbeiter SET erfasst_eigene_zeit = true "
        "WHERE is_active IS TRUE "
        "AND (rolle IS NULL OR rolle NOT IN ('admin', 'pruefer_readonly')) "
        "AND erfasst_eigene_zeit IS DISTINCT FROM true"
    ),
]


_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_admin_readonly_kein_stempel",
]


def _execute(statement: str) -> None:
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _UPGRADE_STATEMENTS:
        _execute(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE_STATEMENTS:
        _execute(statement)
