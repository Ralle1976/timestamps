"""auftrag_leistungen (MS 6: GAEB-Import in Auftraege)

Revision ID: g1a2b3c4d5e6
Revises: e1f2a3b4c5d6
Create Date: 2026-12-08

Zeilen eines Leistungsverzeichnisses je Auftrag (Bau/Handwerk):
Import aus GAEB-Dateien (DA81 LV / DA83 Angebot / DA86) oder manuelle
Pflege. Rechenunterlage fuer Auftrags-Nachkalkulation und Teilleistungen.

Additive only: CREATE TABLE IF NOT EXISTS haelt das Upgrade idempotent,
uuid_generate_v4() braucht die uuid-ossp-Extension (im PostgreSQL-Bootstrap aktiv).
Merge-Hinweis: falls der MS-2-Parallel-Branch dieselbe Tabelle anlegt,
bleibt diese Migration trotzdem unbraeuchig-sicher (IF NOT EXISTS) —
Reconciliation im HANDOVER-Dokument.
"""
from alembic import op

revision = "g1a2b3c4d5e6"
down_revision = "f7a1c2e9d4b6"
branch_labels = None
depends_on = None

_STATEMENTS = [
    # DDL rendered from app/models/auftrag_leistung.py
    """CREATE TABLE IF NOT EXISTS auftrag_leistungen (
	id UUID DEFAULT uuid_generate_v4() NOT NULL,
	tenant_id UUID NOT NULL,
	auftrag_id UUID NOT NULL,
	pos_nummer TEXT,
	art TEXT DEFAULT 'position' NOT NULL,
	kurztext TEXT,
	langtext TEXT,
	menge NUMERIC(14, 3),
	einheit TEXT,
	einzelpreis NUMERIC(12, 4),
	gesamtpreis_netto NUMERIC(14, 2),
	quelle TEXT DEFAULT 'manuell' NOT NULL,
	gaeb_phase TEXT,
	import_lauf_id UUID,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT check_leistung_art CHECK (art IN ('position', 'titel', 'pauschal', 'stundenlohn', 'wahl', 'hinweis')),
	CONSTRAINT check_leistung_quelle CHECK (quelle IN ('manuell', 'gaeb_da_xml', 'gaeb_90')),
	CONSTRAINT uq_leistung_pos_je_auftrag UNIQUE (tenant_id, auftrag_id, pos_nummer),
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE,
	FOREIGN KEY(auftrag_id) REFERENCES auftraege (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS ix_auftrag_leistungen_tenant_id ON auftrag_leistungen (tenant_id);""",
    """CREATE INDEX IF NOT EXISTS ix_auftrag_leistungen_auftrag_id ON auftrag_leistungen (auftrag_id);""",
    """COMMENT ON COLUMN auftrag_leistungen.gaeb_phase IS 'GAEB-Austauschphase: 81 (LV), 83 (Angebot), 86 (AB)';""",
    """COMMENT ON COLUMN auftrag_leistungen.import_lauf_id IS 'Gruppiert alle Zeilen eines Import-Laufs (Nachvollziehbarkeit)';""",
]


def upgrade():
    for stmt in _STATEMENTS:
        op.execute(stmt)


def downgrade():
    op.execute("DROP TABLE IF EXISTS auftrag_leistungen CASCADE")
