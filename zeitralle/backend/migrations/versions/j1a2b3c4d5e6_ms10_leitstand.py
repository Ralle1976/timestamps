"""MS 10 Leitstand: maschinen, einsaetze, planungs_ansichten, monitor_geraete

Revision ID: j1a2b3c4d5e6
Revises: 9a7c3e1f5b2d
Create Date: 2026-12-08

Planungstafel (Leitstand) fuer TimeStamps v2 Welle 2: Maschinen als
planbare Ressourcen, Einsaetze (Mitarbeiter x Datum x Slot x
Auftrag/Kolonne/Maschine), gespeicherte Nutzer-Ansichten und die
Monitor-Geraete (token-hash, revokierbar) fuer den abkoppelbaren
DSGVO-Zweitmonitor. Ausserdem mitarbeiter.abteilung (freie
organisatorische Gruppierung, Filter der Tafel) und
tenant_settings.monitor_pin_hash (bcrypt-PIN der Monitor-Entsperrung).

Additive Migration — DDL aus dem ORM gerendert (CreateTable +
CreateIndex, IF NOT EXISTS haelt das Upgrade idempotent, Pattern wie
a1b2c3d4e5h0).
"""

from typing import Sequence, Union

from alembic import op
from sqlalchemy import text, Index
from sqlalchemy.schema import CreateTable, CreateIndex

from app.models import (
    Maschine, Einsatz, PlanungsAnsicht, MonitorGeraet,
)

# revision identifiers, used by Alembic.
revision: str = "j1a2b3c4d5e6"
down_revision: Union[str, None] = "9a7c3e1f5b2d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = (Maschine, Einsatz, PlanungsAnsicht, MonitorGeraet)


def upgrade() -> None:
    bind = op.get_bind()

    for model in _TABLES:
        ddl = str(CreateTable(model.__table__).compile(bind)).replace(
            "CREATE TABLE ", "CREATE TABLE IF NOT EXISTS "
        )
        op.execute(text(ddl))
        for idx in sorted(model.__table__.indexes, key=lambda i: i.name or ""):
            ddl_idx = str(CreateIndex(idx).compile(bind)).replace(
                "CREATE INDEX ", "CREATE INDEX IF NOT EXISTS "
            ).replace(
                "CREATE UNIQUE INDEX ", "CREATE UNIQUE INDEX IF NOT EXISTS "
            )
            op.execute(text(ddl_idx))

    # mitarbeiter.abteilung (Filter der Planungstafel)
    op.execute(text(
        "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS abteilung text"
    ))
    # tenant_settings.monitor_pin_hash (bcrypt-PIN der Monitor-Entsperrung)
    op.execute(text(
        "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS monitor_pin_hash text"
    ))


def downgrade() -> None:
    op.execute(text(
        "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS monitor_pin_hash"
    ))
    op.execute(text("ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS abteilung"))
    for name in (
        "monitor_geraete", "planungs_ansichten",
        "einsaetze", "maschinen",
    ):
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
