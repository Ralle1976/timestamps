"""Wave 5: Mitarbeiter-Stammdaten/Historie, Konten-Ledger (+/-), Merkmale & API-Tokens, 4-Quadrant Leistungen.

Revision ID: z4d5e6f7a8b9
Revises: z3c4d5e6f7a8
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op

revision: str = "z4d5e6f7a8b9"
down_revision: Union[str, None] = "z3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS namenskuerzel TEXT;",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS stammabteilung TEXT;",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS email_privat TEXT;",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS telefon_privat TEXT;",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS eintrittsdatum DATE;",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS austrittsdatum DATE;",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS berechtigungen_json JSONB;",
    "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS ist_produktiv BOOLEAN NOT NULL DEFAULT true;",
    "ALTER TABLE auftrag_leistungen ADD COLUMN IF NOT EXISTS ist_bezahlt BOOLEAN NOT NULL DEFAULT true;",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS ist_bezahlt BOOLEAN NOT NULL DEFAULT true;",
    """CREATE TABLE IF NOT EXISTS mitarbeiter_historie (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        mitarbeiter_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        kategorie TEXT NOT NULL CHECK (kategorie IN ('beschaeftigung', 'qualifikation', 'abteilung', 'stammabteilung', 'rolle', 'erfassungsmodus')),
        aktion TEXT NOT NULL CHECK (aktion IN ('eintritt', 'austritt', 'wiedereintritt', 'wechsel')),
        alter_wert TEXT,
        neuer_wert TEXT,
        gueltig_ab DATE,
        gueltig_bis DATE,
        grund TEXT,
        actor_user_id UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );""",
    "CREATE INDEX IF NOT EXISTS idx_ma_historie_lookup ON mitarbeiter_historie (tenant_id, mitarbeiter_id, created_at);",
    """CREATE TABLE IF NOT EXISTS konto_bewegungen (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        konto_typ TEXT NOT NULL CHECK (konto_typ IN ('ueberstunden', 'urlaub')),
        vorgangsart TEXT NOT NULL CHECK (vorgangsart IN ('auszahlung', 'korrektur', 'uebertrag', 'verfall', 'storno')),
        betrag NUMERIC(10, 2) NOT NULL CHECK (betrag <> 0),
        periode_jahr INTEGER NOT NULL,
        periode_monat INTEGER,
        gueltig_am DATE NOT NULL,
        grund TEXT NOT NULL,
        storniert_bewegung_id UUID REFERENCES konto_bewegungen(id) ON DELETE SET NULL,
        lohn_export_batch_id UUID,
        actor_user_id UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );""",
    "CREATE INDEX IF NOT EXISTS idx_konto_bewegungen_user_typ ON konto_bewegungen (tenant_id, user_id, konto_typ, periode_jahr);",
    """CREATE TABLE IF NOT EXISTS merkmal_definitionen (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        ziel_typ TEXT NOT NULL CHECK (ziel_typ IN ('mitarbeiter', 'auftrag')),
        schluessel TEXT NOT NULL,
        bezeichnung TEXT NOT NULL,
        datentyp TEXT NOT NULL DEFAULT 'text' CHECK (datentyp IN ('text', 'boolean', 'select')),
        optionen_json JSONB,
        ist_filterrelevant BOOLEAN NOT NULL DEFAULT true,
        vorne_anzeigen BOOLEAN NOT NULL DEFAULT false,
        sichtbarkeit TEXT NOT NULL DEFAULT 'backoffice' CHECK (sichtbarkeit IN ('team', 'backoffice', 'admin_lohn')),
        dsgvo_relevant BOOLEAN NOT NULL DEFAULT false,
        sortierung INTEGER NOT NULL DEFAULT 0,
        is_active BOOLEAN NOT NULL DEFAULT true,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_merkmal_tenant_ziel_key UNIQUE (tenant_id, ziel_typ, schluessel)
    );""",
    """CREATE TABLE IF NOT EXISTS merkmal_werte (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        definition_id UUID NOT NULL REFERENCES merkmal_definitionen(id) ON DELETE CASCADE,
        entitaet_typ TEXT NOT NULL CHECK (entitaet_typ IN ('mitarbeiter', 'auftrag')),
        entitaet_id UUID NOT NULL,
        wert_text TEXT,
        wert_bool BOOLEAN,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_merkmal_wert_entity UNIQUE (tenant_id, definition_id, entitaet_id)
    );""",
    "CREATE INDEX IF NOT EXISTS idx_merkmal_werte_lookup ON merkmal_werte (tenant_id, entitaet_typ, entitaet_id);",
    """CREATE TABLE IF NOT EXISTS api_tokens (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        prefix TEXT NOT NULL,
        token_hash TEXT NOT NULL UNIQUE,
        scope TEXT NOT NULL DEFAULT 'read' CHECK (scope IN ('read', 'read_write', 'admin')),
        erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        letzte_nutzung_am TIMESTAMPTZ,
        gueltig_bis TIMESTAMPTZ,
        is_active BOOLEAN NOT NULL DEFAULT true,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );""",
    "CREATE INDEX IF NOT EXISTS idx_api_tokens_tenant_active ON api_tokens (tenant_id, is_active);",
]

_DOWNGRADE_STATEMENTS = [
    "DROP INDEX IF EXISTS idx_api_tokens_tenant_active;",
    "DROP TABLE IF EXISTS api_tokens;",
    "DROP INDEX IF EXISTS idx_merkmal_werte_lookup;",
    "DROP TABLE IF EXISTS merkmal_werte;",
    "DROP TABLE IF EXISTS merkmal_definitionen;",
    "DROP INDEX IF EXISTS idx_konto_bewegungen_user_typ;",
    "DROP TABLE IF EXISTS konto_bewegungen;",
    "DROP INDEX IF EXISTS idx_ma_historie_lookup;",
    "DROP TABLE IF EXISTS mitarbeiter_historie;",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS ist_bezahlt;",
    "ALTER TABLE auftrag_leistungen DROP COLUMN IF EXISTS ist_bezahlt;",
    "ALTER TABLE auftrag_leistungen DROP COLUMN IF EXISTS ist_produktiv;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS berechtigungen_json;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS austrittsdatum;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS eintrittsdatum;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS telefon_privat;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS email_privat;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS stammabteilung;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS namenskuerzel;",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
