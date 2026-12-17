"""Fahrzeug-Ressourcen & Einsatz-Haupt-Ressource: ressourcen.typ 'fahrzeug',
ressourcen.kategorie und einsaetze.ressource_id statt zwingendem Mitarbeiter.

Downgrade-Datenverlust: Einsaetze ohne mitarbeiter_id (ressourcen-gefuehrt)
werden geloescht, ebenso fahrzeug-Ressourcen — beides existiert in diesem
Schema-Stand nur in dieser Migrationsspur und kann nicht auf Mitarbeiter
zurueckgebucht werden.

Revision ID: a8b9c0d1e2f3
Revises: d9e0f1a2b3c4
Create Date: 2026-12-15
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "a8b9c0d1e2f3"
down_revision: Union[str, None] = "d9e0f1a2b3c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE ressourcen DROP CONSTRAINT IF EXISTS check_ressource_typ",
    """
    ALTER TABLE ressourcen ADD CONSTRAINT check_ressource_typ
    CHECK (typ IN ('mitarbeiter', 'maschine', 'extern', 'fahrzeug'))
    """,
    "ALTER TABLE ressourcen ADD COLUMN IF NOT EXISTS kategorie VARCHAR(100) NULL",
    "COMMENT ON COLUMN ressourcen.typ IS 'mitarbeiter | maschine | extern | fahrzeug'",
    """
    COMMENT ON COLUMN ressourcen.kennzeichen IS
    'Inventory number or licence plate of a machine or vehicle'
    """,
    "COMMENT ON COLUMN ressourcen.kategorie IS 'Vehicle category; only for typ = fahrzeug'",
    "ALTER TABLE ressourcen DROP CONSTRAINT IF EXISTS check_ressource_kategorie",
    """
    ALTER TABLE ressourcen ADD CONSTRAINT check_ressource_kategorie
    CHECK (kategorie IS NULL OR typ = 'fahrzeug')
    """,
    """
    ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS ressource_id UUID NULL
    REFERENCES ressourcen(id) ON DELETE CASCADE
    """,
    "CREATE INDEX IF NOT EXISTS ix_einsaetze_ressource_id ON einsaetze (ressource_id)",
    "COMMENT ON COLUMN einsaetze.ressource_id IS 'Main resource (fahrzeug/maschine) instead of an employee'",
    "ALTER TABLE einsaetze ALTER COLUMN mitarbeiter_id DROP NOT NULL",
    # MS10 legt einsaetze aus dem jeweils aktuellen Modell an: auf einem Neuaufbau
    # ist der Constraint schon da, auf Bestandsdatenbanken noch nicht.
    "ALTER TABLE einsaetze DROP CONSTRAINT IF EXISTS check_einsatz_haupt_ressource",
    """
    ALTER TABLE einsaetze ADD CONSTRAINT check_einsatz_haupt_ressource
    CHECK ((mitarbeiter_id IS NOT NULL) <> (ressource_id IS NOT NULL))
    """,
]

_DOWNGRADE_STATEMENTS: List[str] = [
    # Datenverlust: ressourcen-gefuehrte Einsaetze haben keinen Mitarbeiter,
    # auf den zurueckgebucht werden koennte (siehe Docstring).
    "DELETE FROM einsaetze WHERE mitarbeiter_id IS NULL",
    "ALTER TABLE einsaetze DROP CONSTRAINT IF EXISTS check_einsatz_haupt_ressource",
    "DROP INDEX IF EXISTS ix_einsaetze_ressource_id",
    "ALTER TABLE einsaetze DROP COLUMN IF EXISTS ressource_id",
    "ALTER TABLE einsaetze ALTER COLUMN mitarbeiter_id SET NOT NULL",
    "ALTER TABLE ressourcen DROP CONSTRAINT IF EXISTS check_ressource_kategorie",
    "ALTER TABLE ressourcen DROP COLUMN IF EXISTS kategorie",
    "DELETE FROM ressourcen WHERE typ = 'fahrzeug'",
    "ALTER TABLE ressourcen DROP CONSTRAINT IF EXISTS check_ressource_typ",
    """
    ALTER TABLE ressourcen ADD CONSTRAINT check_ressource_typ
    CHECK (typ IN ('mitarbeiter', 'maschine', 'extern'))
    """,
    "COMMENT ON COLUMN ressourcen.typ IS 'mitarbeiter | maschine | extern'",
    """
    COMMENT ON COLUMN ressourcen.kennzeichen IS
    'Inventory number or licence plate of a machine'
    """,
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
