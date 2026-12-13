"""MS 14 Aussendienst Pro: Fahrtzeit/Kilometer/VMA/Ausloese + Kunden-Regiebericht

Revision ID: k1a2b3c4d5e6
Revises: j1a2b3c4d5e6
Create Date: 2026-12-08

Optionales Modul, sauber abschaltbar via ``tenant_settings.aussendienst_pro_aktiv``
(Default AUS). Inhalt:

- ``aussendienst_buchungen``: Fahrtzeit (bezahlt/unbezahlt), Kilometer, VMA
  (R 9.11 LStR; Betrag wird beim Schreiben fixiert) und Ausloese 1:1 zur
  Auftragsbuchung (``zeiteintrag_leistungen``).
- ``regieberichte``: mobiler digitaler Kunden-Regiebericht mit PNG-Signatur
  (data-URL), Unterzeichner + serverseitigem Zeitstempel, SHA-256-Nachweis-
  Hash und dem gebrandeten Kunden-PDF (bytea) als GoBD-Beleg.

Additive, idempotente Migration (Pattern f6a5b4c3d2e1): ADD COLUMN IF NOT
EXISTS / CREATE TABLE IF NOT EXISTS haelt das Upgrade idempotent gegen die
per-Hand-gebootstrappete Server-DB. DDL wird aus dem ORM gerendert.
"""
from typing import Sequence, Union

from alembic import op

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable, CreateIndex

from app.models.aussendienst import AussendienstBuchung
from app.models.regiebericht import Regiebericht

# revision identifiers, used by Alembic
revision: str = "k1a2b3c4d5e6"
down_revision: Union[str, None] = "j1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DIALECT = postgresql.dialect()

_TABLES = (AussendienstBuchung.__table__, Regiebericht.__table__)


def _erzeuge_tabelle(tbl) -> None:
    op.execute(
        str(CreateTable(tbl, if_not_exists=True).compile(dialect=_DIALECT))
    )
    for index in tbl.indexes:
        op.execute(
            str(CreateIndex(index, if_not_exists=True).compile(dialect=_DIALECT))
        )


def upgrade() -> None:
    # 1) Feature-Flag (Default AUS)
    op.execute(
        "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS "
        "aussendienst_pro_aktiv BOOLEAN NOT NULL DEFAULT false"
    )

    # 2) Modul-Tabellen (DDL aus dem ORM gerendert, idempotent)
    _erzeuge_tabelle(_TABLES[0])
    _erzeuge_tabelle(_TABLES[1])


def downgrade() -> None:
    for tbl in (_TABLES[1], _TABLES[0]):
        for index in reversed(list(tbl.indexes)):
            op.execute(f"DROP INDEX IF EXISTS {index.name}")
        op.execute(f"DROP TABLE IF EXISTS {tbl.name}")
    op.execute(
        "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS aussendienst_pro_aktiv"
    )
