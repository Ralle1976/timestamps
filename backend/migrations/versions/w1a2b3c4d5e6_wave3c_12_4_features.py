"""Wave 3C: §12.4 Gegenvorschläge, Übernachtung/km, Produktiv-Flags.

Revision ID: w1a2b3c4d5e6
Revises: v1a2b3c4d5e6
Create Date: 2026-12-12
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "w1a2b3c4d5e6"
down_revision: Union[str, None] = "v1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    # 1. Korrektur-Gegenvorschlag
    "ALTER TABLE korrektur_antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_wert JSONB NULL",
    "ALTER TABLE korrektur_antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_grund TEXT NULL",
    "ALTER TABLE korrektur_antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_von UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL",
    "ALTER TABLE korrektur_antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_am TIMESTAMPTZ NULL",
    "ALTER TABLE korrektur_antrag DROP CONSTRAINT IF EXISTS check_korrektur_status_values",
    (
        "ALTER TABLE korrektur_antrag ADD CONSTRAINT check_korrektur_status_values "
        "CHECK (status IN ('offen', 'rueckfrage', 'gegenvorschlag', 'freigegeben', 'abgelehnt', 'zurueckgezogen'))"
    ),
    # 2. Antrags-Gegenvorschlag
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_von_datum DATE NULL",
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_bis_datum DATE NULL",
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_typ TEXT NULL",
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_grund TEXT NULL",
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_von UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL",
    "ALTER TABLE antrag ADD COLUMN IF NOT EXISTS gegenvorschlag_am TIMESTAMPTZ NULL",
    "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_status_values",
    (
        "ALTER TABLE antrag ADD CONSTRAINT check_status_values "
        "CHECK (status IN ('offen', 'gegenvorschlag', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'angezeigt'))"
    ),
    # 3. AussendienstBuchung: Uebernachtung
    "ALTER TABLE aussendienst_buchungen ADD COLUMN IF NOT EXISTS uebernachtung BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE aussendienst_buchungen ADD COLUMN IF NOT EXISTS uebernachtung_pauschale_eur NUMERIC(8, 2) NULL",
    "ALTER TABLE aussendienst_buchungen ADD COLUMN IF NOT EXISTS uebernachtung_ort TEXT NULL",
    "ALTER TABLE aussendienst_buchungen DROP CONSTRAINT IF EXISTS check_aussendienst_uebernachtung_pauschale",
    (
        "ALTER TABLE aussendienst_buchungen ADD CONSTRAINT check_aussendienst_uebernachtung_pauschale "
        "CHECK (uebernachtung_pauschale_eur IS NULL OR uebernachtung_pauschale_eur >= 0)"
    ),
    # 4. Zeitbuchung (zeiteintrag_leistungen): Produktiv-Flag
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS ist_produktiv BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS unproduktiv_grund TEXT NULL",
    # 5. Regiebericht: Produktiv-Flag, Uebernachtung, Kilometer
    "ALTER TABLE regieberichte ADD COLUMN IF NOT EXISTS ist_produktiv BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE regieberichte ADD COLUMN IF NOT EXISTS uebernachtung BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE regieberichte ADD COLUMN IF NOT EXISTS kilometer NUMERIC(8, 1) NULL",
    "ALTER TABLE regieberichte DROP CONSTRAINT IF EXISTS check_regiebericht_kilometer",
    (
        "ALTER TABLE regieberichte ADD CONSTRAINT check_regiebericht_kilometer "
        "CHECK (kilometer IS NULL OR kilometer >= 0)"
    ),
]

_DOWNGRADE_STATEMENTS: List[str] = [
    # 5. Regiebericht
    "ALTER TABLE regieberichte DROP CONSTRAINT IF EXISTS check_regiebericht_kilometer",
    "ALTER TABLE regieberichte DROP COLUMN IF EXISTS kilometer",
    "ALTER TABLE regieberichte DROP COLUMN IF EXISTS uebernachtung",
    "ALTER TABLE regieberichte DROP COLUMN IF EXISTS ist_produktiv",
    # 4. Zeitbuchung
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS unproduktiv_grund",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS ist_produktiv",
    # 3. AussendienstBuchung
    "ALTER TABLE aussendienst_buchungen DROP CONSTRAINT IF EXISTS check_aussendienst_uebernachtung_pauschale",
    "ALTER TABLE aussendienst_buchungen DROP COLUMN IF EXISTS uebernachtung_ort",
    "ALTER TABLE aussendienst_buchungen DROP COLUMN IF EXISTS uebernachtung_pauschale_eur",
    "ALTER TABLE aussendienst_buchungen DROP COLUMN IF EXISTS uebernachtung",
    # 2. Antrag
    "ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_status_values",
    (
        "ALTER TABLE antrag ADD CONSTRAINT check_status_values "
        "CHECK (status IN ('offen', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'angezeigt'))"
    ),
    "ALTER TABLE antrag DROP COLUMN IF EXISTS gegenvorschlag_am",
    "ALTER TABLE antrag DROP COLUMN IF EXISTS gegenvorschlag_von",
    "ALTER TABLE antrag DROP COLUMN IF EXISTS gegenvorschlag_grund",
    "ALTER TABLE antrag DROP COLUMN IF EXISTS gegenvorschlag_typ",
    "ALTER TABLE antrag DROP COLUMN IF EXISTS gegenvorschlag_bis_datum",
    "ALTER TABLE antrag DROP COLUMN IF EXISTS gegenvorschlag_von_datum",
    # 1. KorrekturAntrag
    "ALTER TABLE korrektur_antrag DROP CONSTRAINT IF EXISTS check_korrektur_status_values",
    (
        "ALTER TABLE korrektur_antrag ADD CONSTRAINT check_korrektur_status_values "
        "CHECK (status IN ('offen', 'rueckfrage', 'freigegeben', 'abgelehnt', 'zurueckgezogen'))"
    ),
    "ALTER TABLE korrektur_antrag DROP COLUMN IF EXISTS gegenvorschlag_am",
    "ALTER TABLE korrektur_antrag DROP COLUMN IF EXISTS gegenvorschlag_von",
    "ALTER TABLE korrektur_antrag DROP COLUMN IF EXISTS gegenvorschlag_grund",
    "ALTER TABLE korrektur_antrag DROP COLUMN IF EXISTS gegenvorschlag_wert",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
