"""TimeStamps v2 MS 11: strikte Trennung Admin-Backoffice vs. Stempel-App

Revision ID: m1a2b3c4d5e6
Revises: l1a2b3c4d5e6
Create Date: 2026-12-09

Der MS-1-Backfill hat erfasst_eigene_zeit fuer ALLE Bestandsnutzer auf true
gesetzt ("Admins behalten Meine Zeit"). Das widerspricht der strengen
Trennung, die MS 11 verlangt: eine Verwaltungsrolle arbeitet im Backoffice
und hat keinen Stempelbereich.

Deshalb jetzt auf DB-Ebene:
- Backoffice-Rollen (admin, projektleiter, sachbearbeiter_lohn, pruefer_readonly)
  bekommen erfasst_eigene_zeit = false.
- Ein CHECK-Constraint verhindert, dass diese Kombination erneut entsteht
  (auch nicht per direktem UPDATE oder Seed).

Reihenfolge ist wichtig: erst der UPDATE, dann der CONSTRAINT — sonst
schlaegt ADD CONSTRAINT an den noch vorhandenen Alt-Rows fehl.

Altkonten ohne Rolle (rolle IS NULL) bleiben unberuehrt: CHECK gilt bei
NULL als bestanden, ihr Stempel-Zugang geht nicht verloren.

Idempotent: IF EXISTS / IF NOT EXISTS.
"""
from typing import List, Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "m1a2b3c4d5e6"
down_revision: Union[str, None] = "l1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BACKOFFICE_ROLLEN = "'admin', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'"


_UPGRADE_STATEMENTS: List[str] = [
    # 1) Bestandsdaten korrigieren: Verwaltungsrollen ohne Stempel-Zugang.
    "UPDATE mitarbeiter SET erfasst_eigene_zeit = false "
    f"WHERE rolle IN ({BACKOFFICE_ROLLEN}) AND erfasst_eigene_zeit IS DISTINCT FROM false",
    # 2) Und das dauerhaft absichern.
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_backoffice_kein_stempel",
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_backoffice_kein_stempel "
        "CHECK (NOT (erfasst_eigene_zeit AND rolle IN ("
        "'admin', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly')))"
    ),
]


_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_backoffice_kein_stempel",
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
