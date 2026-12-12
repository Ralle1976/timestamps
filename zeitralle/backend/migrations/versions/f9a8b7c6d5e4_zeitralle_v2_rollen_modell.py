"""TimeStamps v2 MS 1: Rollen-Modell - erfasst_eigene_zeit + 6 Rollen

Revision ID: f9a8b7c6d5e4
Revises: e1f2a3b4c5d6
Create Date: 2026-12-08

Trennung Backoffice vs. Stempel-App:
- Neue Spalte erfasst_eigene_zeit (BOOLEAN NOT NULL, default false) auf
  mitarbeiter: Stempel-Zugang ("Meine Zeit") ist ein Flag, keine Rolle.
- check_rolle_values erweitert um projektleiter, sachbearbeiter_lohn,
  pruefer_readonly (rolle IS NULL bleibt erlaubt - Spalte nullable).
- Backfill TRUE fuer alle Bestandsnutzer: niemand verliert den Zugang
  (alle koennen heute stempeln; Admins behalten "Meine Zeit"). Neue
  Backoffice-User werden mit server_default false angelegt; Feld-Rollen
  bekommen das Flag ueber die Mitarbeiter-Verwaltung.
- Downgrade: Spalte weg, CHECK-Constraint wird entfernt (der Zustand
  vor dieser Migration ist nicht rekonstruierbar - der CHECK steckt als
  Inline-Definition im Basisschema 001_initial_schema.sql, nicht in
  einer Migration).

Idempotent: IF NOT EXISTS / DROP CONSTRAINT IF EXISTS.
"""
from typing import List, Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f9a8b7c6d5e4"
down_revision: Union[str, None] = "e1f2a3b4c5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_UPGRADE_STATEMENTS: List[str] = [
    # Stempel-Zugang entkoppelt von der Rolle (TimeStamps v2 MS 1). PG11+
    # fuellt NOT NULL DEFAULT ohne Table-Rewrite.
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS erfasst_eigene_zeit "
    "BOOLEAN NOT NULL DEFAULT false",
    # Rollen-Set erweitern; rolle IS NULL bleibt erlaubt (Spalte nullable,
    # z.B. alte Konten ohne Rolle). Das alte CHECK steckt einmal im
    # Basisschema (Auto-Name mitarbeiter_rolle_check) und einmal im
    # ORM-Model (check_rolle_values) - beide Namen muessen weg, sonst
    # lehnt der alte CHECK neue Rollen weiter ab.
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS mitarbeiter_rolle_check",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_rolle_values",
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_rolle_values "
        "CHECK (rolle IS NULL OR rolle IN ('admin', 'kolonnenführer', "
        "'mitarbeiter', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'))"
    ),
    # Backfill: alle Bestandsnutzer behalten ihren heutigen Stempel-Zugang.
    "UPDATE mitarbeiter SET erfasst_eigene_zeit = true "
    "WHERE erfasst_eigene_zeit IS DISTINCT FROM true",
]


_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_rolle_values",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS erfasst_eigene_zeit",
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
