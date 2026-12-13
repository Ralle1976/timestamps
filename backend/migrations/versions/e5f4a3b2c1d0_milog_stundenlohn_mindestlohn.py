"""MiLoG: mitarbeiter.stundenlohn_eur + tenant_settings.mindestlohn_eur

Revision ID: e5f4a3b2c1d0
Revises: d6e5f4a3b2c1
Create Date: 2026-11-23

MiLoG (Mindestlohngesetz) — für Kolonnen-Betriebe (Bau) Zoll-relevant
(BP-014 Mindestlohnnachweis, BP-015 automatisierte Unterschreitungs-Prüfung):

- mitarbeiter.stundenlohn_eur: effektiver Stundenlohn je Mitarbeiter
  (NULL = nicht gepflegt, §2-Prüfung dann nicht möglich).
- tenant_settings.mindestlohn_eur: Prüfschwelle des Mandanten (NULL = globaler
  Default DEFAULT_MINDESTLOHN_EUR). Der gesetzliche Mindestlohn ist bewusst
  NICHT als Wahrheit hardkodiert — er ändert sich regelmäßig (2026: 13,90 EUR,
  2027: 14,60 EUR) und wird als konfigurierbarer Default gepflegt.

Additive migration — DDL wird aus den ORM-Modellen gerendert (CreateColumn),
Pattern wie d6e5f4a3b2c1. ADD COLUMN IF NOT EXISTS hält das Upgrade idempotent
gegen die per-Hand-gebootstrappete Server-DB.
"""
from typing import Sequence, Union

from alembic import op

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateColumn

from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import TenantSettings

# revision identifiers, used by Alembic.
revision: str = "e5f4a3b2c1d0"
down_revision: Union[str, None] = "d6e5f4a3b2c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (Tabelle, Spalte) laut ORM — Revisions-ID wurde vorab mit dem
# Parallel-Worker (ArbZG) abgestimmt, down_revision ist der Storno-Kopf.
_SPALTEN = (
    ("mitarbeiter", Mitarbeiter, "stundenlohn_eur"),
    ("tenant_settings", TenantSettings, "mindestlohn_eur"),
)


def _add_column_sql(tabelle: str, model, spalte: str) -> str:
    """ALTER TABLE ... ADD COLUMN IF NOT EXISTS aus der ORM-Spalte rendern."""
    col = model.__table__.c[spalte]
    ddl = str(CreateColumn(col).compile(dialect=postgresql.dialect()))
    return f"ALTER TABLE {tabelle} ADD COLUMN IF NOT EXISTS {ddl};"


_STATEMENTS = [_add_column_sql(*eintrag) for eintrag in _SPALTEN]


def upgrade() -> None:
    for stmt in _STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for tabelle, _, spalte in reversed(_SPALTEN):
        op.execute(f"ALTER TABLE {tabelle} DROP COLUMN IF EXISTS {spalte};")
