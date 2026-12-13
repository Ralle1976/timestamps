"""MS 2 Zwei-Schichten-Zeitmodell: Schicht B (Auftrags-/Leistungsbuchung)

Revision ID: f6a5b4c3d2e1
Revises: h1a2b3c4d5e6
Create Date: 2026-12-08

Zwei-Schichten-Zeitmodell (TimeStamps v2 MS 2):
- Schicht A (Anwesenheit, `zeiteintrag`) bleibt unveraendert und funktioniert
  immer - auch ohne Auftrag/Kolonne.
- Schicht B: erweitert `auftrag_leistungen` (bereits durch MS 6 GAEB angelegt)
  idempotent um die Katalog-Spalten und erzeugt `zeiteintrag_leistungen`
  (Zeitbuchung fuer Nachkalkulation/Faktura).
- `auftraege.typ` ('kunde'|'intern'): interner Gemeinkosten-Sammelauftrag
  fuer Zeiten ohne Kundenauftrag (Werkstatt, Lager, Ruestzeit, Buero).
  Pro Tenant wird einer geseedet, wenn keiner existiert.
- `tenant_settings.buchungsmodus` ('einzelbuchung'|'kolonne'|'multikolonne').

Additive migration - DDL wird aus dem ORM gerendert (Pattern f1a2b3c4d5e6/
f4a3b2c1d0e5). IF NOT EXISTS haelt das Upgrade idempotent gegen die per-Hand-
gebootstrappete Server-DB.
"""
from typing import Sequence, Union

from alembic import op

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable, CreateIndex

from app.models.zeitbuchung import Zeitbuchung

# revision identifiers, used by Alembic.
revision: str = "f6a5b4c3d2e1"
down_revision: Union[str, None] = "h1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DIALECT = postgresql.dialect()

_BUCHUNG_TABLE = Zeitbuchung.__table__


def upgrade() -> None:
    # 1) auftraege.typ ('kunde' | 'intern')
    op.execute(
        "ALTER TABLE auftraege ADD COLUMN IF NOT EXISTS typ TEXT NOT NULL "
        "DEFAULT 'kunde'"
    )
    op.execute(
        "ALTER TABLE auftraege DROP CONSTRAINT IF EXISTS check_auftrag_typ_values"
    )
    op.execute(
        "ALTER TABLE auftraege ADD CONSTRAINT check_auftrag_typ_values "
        "CHECK (typ IN ('kunde', 'intern'))"
    )

    # 2) Interner Gemeinkosten-Sammelauftrag je Tenant (idempotent)
    op.execute(
        "INSERT INTO auftraege (id, tenant_id, name, nummer, typ, status, is_active, "
        "created_at, updated_at) "
        "SELECT uuid_generate_v4(), t.id, 'Interne Zeiten (Gemeinkosten)', NULL, "
        "'intern', 'aktiv', true, NOW(), NOW() "
        "FROM tenants t "
        "WHERE NOT EXISTS ("
        "  SELECT 1 FROM auftraege a WHERE a.tenant_id = t.id AND a.typ = 'intern'"
        ")"
    )

    # 3) tenant_settings.buchungsmodus
    op.execute(
        "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS buchungsmodus TEXT "
        "NOT NULL DEFAULT 'einzelbuchung'"
    )
    op.execute(
        "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS "
        "check_tenant_settings_buchungsmodus"
    )
    op.execute(
        "ALTER TABLE tenant_settings ADD CONSTRAINT "
        "check_tenant_settings_buchungsmodus CHECK (buchungsmodus IN "
        "('einzelbuchung', 'kolonne', 'multikolonne'))"
    )

    # 4) auftrag_leistungen um MS 2 Katalog-Spalten erweitern (idempotent)
    op.execute(
        "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS name TEXT"
    )
    op.execute(
        "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS code TEXT"
    )
    op.execute(
        "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS beschreibung TEXT"
    )
    op.execute(
        "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS stundensatz NUMERIC(10, 2)"
    )
    op.execute(
        "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS ist_standard BOOLEAN "
        "NOT NULL DEFAULT false"
    )
    op.execute(
        "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS is_active BOOLEAN "
        "NOT NULL DEFAULT true"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_auftrag_leistung_name "
        "ON auftrag_leistungen (auftrag_id, name) WHERE name IS NOT NULL"
    )

    # 5) zeiteintrag_leistungen (DDL aus dem ORM gerendert)
    create_table = str(
        CreateTable(_BUCHUNG_TABLE, if_not_exists=True).compile(dialect=_DIALECT)
    )
    op.execute(create_table)
    for index in _BUCHUNG_TABLE.indexes:
        op.execute(
            str(
                CreateIndex(index, if_not_exists=True).compile(
                    dialect=_DIALECT
                )
            )
        )


def downgrade() -> None:
    for index in reversed(list(_BUCHUNG_TABLE.indexes)):
        op.execute(f"DROP INDEX IF EXISTS {index.name}")
    op.execute(f"DROP TABLE IF EXISTS {_BUCHUNG_TABLE.name}")

    op.execute("DROP INDEX IF EXISTS uq_auftrag_leistung_name")
    for col in ("is_active", "ist_standard", "stundensatz", "beschreibung", "code", "name"):
        op.execute(f"ALTER TABLE auftrag_leistungen DROP COLUMN IF EXISTS {col}")

    op.execute(
        "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS "
        "check_tenant_settings_buchungsmodus"
    )
    op.execute(
        "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS buchungsmodus"
    )
    op.execute(
        "ALTER TABLE auftraege DROP CONSTRAINT IF EXISTS check_auftrag_typ_values"
    )
    # Buchungen/Nachkaolulation-Bezug: beim Downgrade gehen interne Auftraege
    # verloren - nur loeschen, wenn keine Schicht-B-Buchungen mehr existieren.
    op.execute("DELETE FROM auftraege WHERE typ = 'intern'")
    op.execute("ALTER TABLE auftraege DROP COLUMN IF EXISTS typ")
