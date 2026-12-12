"""Export-Ledger, Lohnart-Mapping und Auftrags-Inbound

Revision ID: f7a1c2e9d4b6
Revises: e1f2a3b4c5d6
Create Date: 2026-12-08

MS 5 (TimeStamps v2) in drei Teilen:

1. export_batches / export_batch_items - Festschreibung exportierter
   Lohnarten-Werte. Append-only: eine Korrektur ist eine neue Zeile mit
   der Differenz, nie ein UPDATE. exported_in_batch_id markiert die
   Festschreibung (nur solche Zeilen sind beim Empfaenger angekommen).
2. lohnart_mappings - mandantenfaehige Zuordnung interne Lohnart ->
   Ziel-Lohnart (DATEV/LODAS) inkl. Kostenstelle und Gueltigkeitsfenster.
3. auftraege.extern_quelle/extern_id - idempotenter Auftrags-Inbound
   (REST/Webhook und CSV-/Excel-Import). Der eindeutige Index laesst
   beliebig viele manuelle Auftraege (NULL) zu, verhindert aber doppelte
   externe Kennungen je Quelle.

Idempotent: CREATE TABLE/INDEX IF NOT EXISTS, ADD COLUMN IF NOT EXISTS,
Constraints nur wenn sie fehlen.
"""
from typing import List, Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f7a1c2e9d4b6"
down_revision: Union[str, None] = "b9a4f2c8d1e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_UPGRADE_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS export_batches (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        batch_nummer INTEGER NOT NULL,
        profil_code VARCHAR(40) NOT NULL,
        format_code VARCHAR(40) NOT NULL,
        zeitraum_von DATE NOT NULL,
        zeitraum_bis DATE NOT NULL,
        lauf_typ VARCHAR(20) NOT NULL DEFAULT 'ERSTLAUF',
        status VARCHAR(20) NOT NULL DEFAULT 'FESTGESCHRIEBEN',
        positionen_anzahl INTEGER NOT NULL DEFAULT 0,
        summe_wert NUMERIC(14,2) NOT NULL DEFAULT 0,
        datei_name TEXT,
        datei_pfad TEXT,
        pruefsumme_sha256 VARCHAR(64),
        basis_batch_id UUID REFERENCES export_batches(id) ON DELETE SET NULL,
        erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        erstellt_am TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        notiz TEXT,
        CONSTRAINT unique_tenant_batch_nummer UNIQUE (tenant_id, batch_nummer),
        CONSTRAINT check_export_batch_lauf_typ
            CHECK (lauf_typ IN ('ERSTLAUF', 'DELTA', 'NACHBERECHNUNG')),
        CONSTRAINT check_export_batch_status
            CHECK (status IN ('FESTGESCHRIEBEN', 'STORNIERT')),
        CONSTRAINT check_export_batch_zeitraum CHECK (zeitraum_bis >= zeitraum_von)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_export_batches_tenant_zeitraum "
    "ON export_batches (tenant_id, zeitraum_von, zeitraum_bis)",
    "CREATE INDEX IF NOT EXISTS idx_export_batches_tenant_status "
    "ON export_batches (tenant_id, status)",
    """
    CREATE TABLE IF NOT EXISTS export_batch_items (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        batch_id UUID NOT NULL REFERENCES export_batches(id) ON DELETE CASCADE,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        mitarbeiter_id UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        personalnummer VARCHAR(50) NOT NULL,
        mitarbeiter_name TEXT,
        lohnart VARCHAR(50) NOT NULL,
        bezeichnung VARCHAR(120) NOT NULL,
        kostenstelle VARCHAR(50),
        einheit VARCHAR(10) NOT NULL DEFAULT 'STD',
        zeitraum_von DATE NOT NULL,
        zeitraum_bis DATE NOT NULL,
        wert NUMERIC(14,2) NOT NULL,
        voll_wert NUMERIC(14,2) NOT NULL,
        korrektur_typ VARCHAR(20) NOT NULL,
        vorgaenger_item_id UUID REFERENCES export_batch_items(id) ON DELETE SET NULL,
        quell_hash VARCHAR(64) NOT NULL,
        exported_in_batch_id UUID REFERENCES export_batches(id) ON DELETE CASCADE,
        erstellt_am TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT check_export_batch_item_korrektur
            CHECK (korrektur_typ IN ('NEU', 'KORREKTUR', 'STORNO')),
        CONSTRAINT check_export_batch_item_zeitraum CHECK (zeitraum_bis >= zeitraum_von)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_export_batch_items_schluessel "
    "ON export_batch_items "
    "(tenant_id, mitarbeiter_id, lohnart, zeitraum_von, zeitraum_bis)",
    "CREATE INDEX IF NOT EXISTS idx_export_batch_items_festschreibung "
    "ON export_batch_items (exported_in_batch_id)",
    """
    CREATE TABLE IF NOT EXISTS lohnart_mappings (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        quelle VARCHAR(30) NOT NULL,
        ziel_schluessel VARCHAR(20) NOT NULL,
        ziel_bezeichnung VARCHAR(120) NOT NULL,
        kostenstelle VARCHAR(50),
        gueltig_ab DATE,
        gueltig_bis DATE,
        aktiv BOOLEAN NOT NULL DEFAULT TRUE,
        erstellt_am TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT check_lohnart_mapping_quelle CHECK (quelle IN (
            'normalstunden', 'ueberstunden', 'nachtstunden', 'sonntagsstunden',
            'feiertagsstunden', 'urlaub', 'krank'
        )),
        CONSTRAINT check_lohnart_mapping_fenster
            CHECK (gueltig_bis IS NULL OR gueltig_ab IS NULL OR gueltig_bis >= gueltig_ab)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_lohnart_mappings_tenant_quelle "
    "ON lohnart_mappings (tenant_id, quelle)",
    "ALTER TABLE auftraege ADD COLUMN IF NOT EXISTS extern_quelle VARCHAR(50)",
    "ALTER TABLE auftraege ADD COLUMN IF NOT EXISTS extern_id VARCHAR(120)",
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint WHERE conname = 'unique_tenant_auftrag_extern'
        ) THEN
            ALTER TABLE auftraege
                ADD CONSTRAINT unique_tenant_auftrag_extern
                UNIQUE (tenant_id, extern_quelle, extern_id);
        END IF;
    END
    $$;
    """,
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE auftraege DROP CONSTRAINT IF EXISTS unique_tenant_auftrag_extern",
    "ALTER TABLE auftraege DROP COLUMN IF EXISTS extern_id",
    "ALTER TABLE auftraege DROP COLUMN IF EXISTS extern_quelle",
    "DROP TABLE IF EXISTS export_batch_items",
    "DROP TABLE IF EXISTS export_batches",
    "DROP TABLE IF EXISTS lohnart_mappings",
]


def _execute(statement: str) -> None:
    # exec_driver_sql: op.execute koerziert Strings nach text() und parst
    # ':name' als Bind-Param (siehe e1f2a3b4c5d6).
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _UPGRADE_STATEMENTS:
        _execute(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE_STATEMENTS:
        _execute(statement)
