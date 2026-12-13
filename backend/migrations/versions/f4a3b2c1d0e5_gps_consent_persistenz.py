"""gps_consent: Persistenz der GPS-Einwilligung (DSGVO Art. 7 Abs. 1)

Revision ID: f4a3b2c1d0e5
Revises: e5f4a3b2c1d0
Create Date: 2026-11-23

GPS-Consent wurde bislang nur im Request validiert (ClockInRequest) und
nicht persistiert — die Einwilligung war nicht nachweisbar, der GDPR-Export
lieferte still eine leere gps_consent-Kategorie. Diese Migration erzeugt
die Protokoll-Tabelle gps_consent (eine Zeile je Einwilligung, Referenz auf
den ausloesenden Stempel, Widerruf ueber widerrufen_am statt Loeschung).

Additive migration — DDL wird aus dem ORM-Modell gerendert (CreateTable),
Pattern wie f1a2b3c4d5e6. IF NOT EXISTS haelt das Upgrade idempotent gegen
die per-Hand-gebootstrappete Server-DB.
"""
from typing import Sequence, Union

from alembic import op

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable, CreateIndex

from app.models.gps_consent import GPSConsent

# revision identifiers, used by Alembic.
revision: str = "f4a3b2c1d0e5"
down_revision: Union[str, None] = "e5f4a3b2c1d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DIALECT = postgresql.dialect()

_TABLE = GPSConsent.__table__


def upgrade() -> None:
    create_table = str(
        CreateTable(_TABLE, if_not_exists=True).compile(dialect=_DIALECT)
    )
    op.execute(create_table)
    for index in _TABLE.indexes:
        op.execute(
            str(
                CreateIndex(index, if_not_exists=True).compile(
                    dialect=_DIALECT
                )
            )
        )


def downgrade() -> None:
    for index in reversed(list(_TABLE.indexes)):
        op.execute(f"DROP INDEX IF EXISTS {index.name}")
    op.execute("DROP TABLE IF EXISTS gps_consent")
