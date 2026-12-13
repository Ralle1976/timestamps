"""MS 15 Arbeitsunfall-Dokumentation (SGB VII §193)

Revision ID: n1a2b3c4d5e6
Revises: m1a2b3c4d5e6 (MS 11)
Create Date: 2026-12-09

Rechtspflichtiges Modul (immer aktiv, kein Feature-Flag):

- ``arbeitsunfaelle``: Unfall-Dokumentation mit fortlaufender Nummer
  (AU-YYYY-NNN je Tenant + Jahr), Meldepflicht- und Meldefrist-Feldern,
  Erste-Hilfe-/Zeugen-Daten und BG-Meldungs-Feldern. Storno statt
  Loeschung (GoBD): stornierte Eintraege bleiben mit Grund erhalten.
- Das serverseitig erzeugte Melde-PDF wird als GoBD-Beleg (bytea +
  SHA-256-Hash) je Unfall hinterlegt.

Additive, idempotente Migration (Pattern k1a2b3c4d5e6): DDL wird aus dem
ORM gerendert (CREATE TABLE IF NOT EXISTS), damit das Upgrade auch gegen
die per-Hand-gebootstrappete Server-DB stabil bleibt.
"""
from typing import Sequence, Union

from alembic import op

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable, CreateIndex

from app.models.arbeitsunfall import Arbeitsunfall

# revision identifiers, used by Alembic
revision: str = "n1a2b3c4d5e6"
down_revision: Union[str, None] = "m1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DIALECT = postgresql.dialect()

_TABLES = (Arbeitsunfall.__table__,)


def _erzeuge_tabelle(tbl) -> None:
    op.execute(
        str(CreateTable(tbl, if_not_exists=True).compile(dialect=_DIALECT))
    )
    for index in tbl.indexes:
        op.execute(
            str(CreateIndex(index, if_not_exists=True).compile(dialect=_DIALECT))
        )


def upgrade() -> None:
    _erzeuge_tabelle(_TABLES[0])


def downgrade() -> None:
    for tbl in _TABLES:
        for index in reversed(list(tbl.indexes)):
            op.execute(f"DROP INDEX IF EXISTS {index.name}")
        op.execute(f"DROP TABLE IF EXISTS {tbl.name}")
