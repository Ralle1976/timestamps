"""Wave 3A: Bauakte, Foto-Annotation/Schwaerzung, Zwei-Ebenen-Notizen, Retro-Deltas & Festgehalt-Schutz.

Revision ID: u1a2b3c4d5e6
Revises: t1a2b3c4d5e6
Create Date: 2026-12-12
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "u1a2b3c4d5e6"
down_revision: Union[str, None] = "t1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    # Mitarbeiter: Festgehalt-Schutz & Beschaeftigungsart
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS ist_festgehalt BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS employment_type TEXT NOT NULL DEFAULT 'FULL_TIME'",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_mitarbeiter_employment_type",
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_mitarbeiter_employment_type "
        "CHECK (employment_type IN ('FULL_TIME', 'PART_TIME', 'MINIJOB', 'SHORT_TERM', "
        "'WERKSTUDENT', 'APPRENTICE', 'FLEXTIME', 'SHIFT', 'FIXED_SALARY'))"
    ),
    # Zwei-Ebenen-Notizen (§ 5.4): intern_notiz (Default) vs. kunden_leistungsbeschreibung
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS intern_notiz TEXT NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS kunden_leistungsbeschreibung TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS intern_notiz TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS kunden_leistungsbeschreibung TEXT NULL",
    # Fail-safe Backfill: bestehende Alt-Notizen in intern_notiz spiegeln (niemals automatisch Kunden-Notiz!)
    "UPDATE zeiteintrag SET intern_notiz = notiz WHERE notiz IS NOT NULL AND intern_notiz IS NULL",
    "UPDATE zeiteintrag_leistungen SET intern_notiz = notiz WHERE notiz IS NOT NULL AND intern_notiz IS NULL",
    # Regieberichte: separates freigegebenes Kunden-Notizfeld (material_notiz bleibt rein intern)
    "ALTER TABLE regieberichte ADD COLUMN IF NOT EXISTS kunden_notiz TEXT NULL",
    # Nachberechnungs-Deltas (R7 Retro-Adjustments nach GoBD-Festschreibung)
    """
    CREATE TABLE IF NOT EXISTS monats_retro_deltas (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        ziel_jahr INTEGER NOT NULL,
        ziel_monat INTEGER NOT NULL CHECK (ziel_monat >= 1 AND ziel_monat <= 12),
        ursprung_jahr INTEGER NOT NULL,
        ursprung_monat INTEGER NOT NULL CHECK (ursprung_monat >= 1 AND ursprung_monat <= 12),
        datum DATE NOT NULL,
        lohnart TEXT NOT NULL DEFAULT '1001',
        stunden_delta NUMERIC(8, 2) NOT NULL,
        grund TEXT NOT NULL,
        erstellt_von UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_retro_delta_ziel ON monats_retro_deltas (tenant_id, ziel_jahr, ziel_monat)",
    "CREATE INDEX IF NOT EXISTS ix_retro_delta_user ON monats_retro_deltas (tenant_id, user_id, ursprung_jahr, ursprung_monat)",
    # Auftrags-Bauakte Dokumente (3-Schichten-Beweissicherung + DSGVO-Schwaerzung)
    """
    CREATE TABLE IF NOT EXISTS auftrag_dokumente (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        auftrag_id UUID NOT NULL REFERENCES auftraege(id) ON DELETE CASCADE,
        uploaded_by UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        zeitbuchung_id UUID NULL REFERENCES zeiteintrag_leistungen(id) ON DELETE SET NULL,
        regiebericht_id UUID NULL REFERENCES regieberichte(id) ON DELETE SET NULL,
        datei_typ TEXT NOT NULL CHECK (datei_typ IN ('foto', 'pdf')),
        datei_name TEXT NOT NULL,
        mime_type TEXT NOT NULL,
        groesse_bytes INTEGER NOT NULL,
        raw_storage_key TEXT NOT NULL,
        raw_sha256 TEXT NOT NULL,
        preview_storage_key TEXT NULL,
        preview_sha256 TEXT NULL,
        annotation_json JSONB NULL,
        enthaelt_schwaerzung BOOLEAN NOT NULL DEFAULT false,
        sichtbarkeit TEXT NOT NULL DEFAULT 'intern' CHECK (sichtbarkeit IN ('intern', 'kundenrelevant')),
        lesebestaetigungen_json JSONB NOT NULL DEFAULT '[]'::jsonb,
        aufbewahrung_typ TEXT NOT NULL DEFAULT 'bauakte_8y',
        is_storniert BOOLEAN NOT NULL DEFAULT false,
        created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_auftrag_dok_scope ON auftrag_dokumente (tenant_id, auftrag_id, created_at_utc DESC)",
    # Chronologischer Auftrags-Bauakte- & Chat-Stream
    """
    CREATE TABLE IF NOT EXISTS auftrag_akte_eintraege (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        auftrag_id UUID NOT NULL REFERENCES auftraege(id) ON DELETE CASCADE,
        author_user_id UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        typ TEXT NOT NULL CHECK (typ IN ('nachricht', 'foto', 'pdf_dokument', 'zeitnotiz', 'regiebericht')),
        sichtbarkeit TEXT NOT NULL DEFAULT 'intern' CHECK (sichtbarkeit IN ('intern', 'kundenrelevant')),
        titel TEXT NULL,
        inhalt_text TEXT NOT NULL,
        zeitbuchung_id UUID NULL REFERENCES zeiteintrag_leistungen(id) ON DELETE SET NULL,
        regiebericht_id UUID NULL REFERENCES regieberichte(id) ON DELETE SET NULL,
        dokument_id UUID NULL REFERENCES auftrag_dokumente(id) ON DELETE SET NULL,
        is_storniert BOOLEAN NOT NULL DEFAULT false,
        storniert_am TIMESTAMPTZ NULL,
        storniert_von UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        storno_grund TEXT NULL,
        created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_auftrag_akte_stream ON auftrag_akte_eintraege (tenant_id, auftrag_id, created_at_utc DESC)",
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "DROP TABLE IF EXISTS auftrag_akte_eintraege",
    "DROP TABLE IF EXISTS auftrag_dokumente",
    "DROP TABLE IF EXISTS monats_retro_deltas",
    "ALTER TABLE regieberichte DROP COLUMN IF EXISTS kunden_notiz",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS kunden_leistungsbeschreibung",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS intern_notiz",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS kunden_leistungsbeschreibung",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS intern_notiz",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_mitarbeiter_employment_type",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS employment_type",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS ist_festgehalt",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
