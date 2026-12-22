"""Schichtplan: gleiche Zuordnung ersetzt die stornierte Zeile (GitHub #232)

Revision ID: f2a3b4c5d6e7
Revises: e2f3a4b5c6d7
Create Date: 2026-12-19

Der Service storniert eine identische aktive Zuordnung und fuegt die neue
Zeile im selben Flush ein. Der tabellenweite UNIQUE-Constraint ueber
(tenant_id, user_id, datum, schicht_definition_id) zaehlte die stornierte
Zeile mit, der Insert scheiterte immer mit UniqueViolation (500) und der
Rollback nahm auch den Storno zurueck. Ein partieller Unique-Index nur ueber
die aktiven Zeilen laesst die Ersetzung durch und haelt den Tausch-Race
(zwei Anforderungen derselben Schicht) als Datenbanksperre.

Die Anweisungen stehen wörtlich hier und werden nicht aus dem ORM gerendert,
damit eine frische Installation (MS 8 rendert sein DDL aus den Modellen) und
eine bestehende Datenbank denselben Index bekommen.
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

# revision identifiers, used by Alembic.
revision: str = "f2a3b4c5d6e7"
down_revision: Union[str, None] = "e2f3a4b5c6d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ALTER = "unique_schicht_zuordnung_tenant_user_tag_def"
NEU = "unique_schicht_zuordnung_aktiv_tenant_user_tag_def"
SPALTEN = "tenant_id, user_id, datum, schicht_definition_id"


def upgrade() -> None:
    op.execute(text(f"ALTER TABLE schicht_zuordnungen DROP CONSTRAINT IF EXISTS {ALTER}"))
    op.execute(text(
        f"CREATE UNIQUE INDEX IF NOT EXISTS {NEU} ON schicht_zuordnungen ({SPALTEN})"
        " WHERE is_storniert = false"
    ))


def downgrade() -> None:
    # Stornierte Zeilen bleiben (GoBD). Wo eine ersetzte Zuordnung steht,
    # liesse sich die alte tabellenweite Eindeutigkeit nur durch Loeschen
    # wiederherstellen - dann bleibt der Index, und der Abbruch sagt warum.
    # Eine Ausnahme ohne Schicht zaehlt nicht als Zwilling: NULL ist hier und
    # fuer den alten Constraint nie gleich.
    zwillinge = op.get_bind().execute(text(
        "SELECT count(*) FROM schicht_zuordnungen a JOIN schicht_zuordnungen b"
        " ON (a.tenant_id, a.user_id, a.datum, a.schicht_definition_id)"
        " = (b.tenant_id, b.user_id, b.datum, b.schicht_definition_id) AND a.id < b.id"
    )).scalar()
    if zwillinge:
        raise RuntimeError(
            f"{zwillinge} ersetzte Zuordnung(en) in schicht_zuordnungen: der alte Constraint"
            f" {ALTER} ist ohne Loeschen stornierter Zeilen nicht wiederherstellbar;"
            f" der Index {NEU} bleibt."
        )
    op.execute(text(f"DROP INDEX IF EXISTS {NEU}"))
    op.execute(text(f"ALTER TABLE schicht_zuordnungen ADD CONSTRAINT {ALTER} UNIQUE ({SPALTEN})"))
