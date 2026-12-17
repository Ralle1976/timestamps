"""Wave 10B: BMF-Auslandspauschalen-Registry (versioniert, je Mandant).

Zwei additive Tabellen: importierte Tabellenstaende (Gueltigkeit ab, Stand der
Quelle, Pruefsumme) und die Bestaetigung eines Mandanten-Admins pro Jahr.
Der mitgelieferte Standard bleibt im Code; ohne Registry-Eintrag laeuft jede
Auswertung weiter (nur mit Hinweis statt Bestaetigung).

Revision ID: d9e0f1a2b3c4
Revises: c8d9e0f1a2b3
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op

revision: str = "d9e0f1a2b3c4"
down_revision: Union[str, None] = "c8d9e0f1a2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS bmf_pauschalen_version (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        kennung VARCHAR(64) NOT NULL,
        gueltig_ab DATE NOT NULL,
        stand_datum DATE NOT NULL,
        quelle_typ TEXT NOT NULL,
        quelle_hinweis TEXT NOT NULL,
        quelle_url TEXT,
        pauschalen JSONB NOT NULL,
        pruefsumme VARCHAR(64) NOT NULL,
        importiert_am TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        importiert_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        CONSTRAINT uq_bmf_version_tenant_kennung UNIQUE (tenant_id, kennung),
        CONSTRAINT check_bmf_version_kennung CHECK (kennung ~ '^[a-z0-9][a-z0-9-]{2,63}$'),
        CONSTRAINT check_bmf_version_quelle_typ CHECK (quelle_typ IN ('upload', 'url')),
        CONSTRAINT check_bmf_version_pauschalen CHECK (jsonb_typeof(pauschalen) = 'array' AND jsonb_array_length(pauschalen) BETWEEN 1 AND 400),
        CONSTRAINT check_bmf_version_pruefsumme CHECK (pruefsumme ~ '^[0-9a-f]{64}$')
    );""",
    "CREATE INDEX IF NOT EXISTS idx_bmf_version_tenant_gueltig_ab ON bmf_pauschalen_version (tenant_id, gueltig_ab);",
    """CREATE TABLE IF NOT EXISTS bmf_aktualitaet_bestaetigung (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        jahr INTEGER NOT NULL,
        kennung VARCHAR(64) NOT NULL,
        pruefsumme VARCHAR(64) NOT NULL,
        bestaetigt_am TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        bestaetigt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        CONSTRAINT uq_bmf_bestaetigung_tenant_jahr_kennung UNIQUE (tenant_id, jahr, kennung),
        CONSTRAINT check_bmf_bestaetigung_jahr CHECK (jahr BETWEEN 2000 AND 2100),
        CONSTRAINT check_bmf_bestaetigung_pruefsumme CHECK (pruefsumme ~ '^[0-9a-f]{64}$')
    );""",
]

_DOWNGRADE_STATEMENTS = [
    "DROP TABLE IF EXISTS bmf_aktualitaet_bestaetigung;",
    "DROP TABLE IF EXISTS bmf_pauschalen_version;",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
