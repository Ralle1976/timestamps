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

Additive migration - IF NOT EXISTS haelt das Upgrade idempotent gegen die
per-Hand-gebootstrappete Server-DB.

The DDL for zeiteintrag_leistungen is frozen to the MS 2 state on purpose.
It used to be rendered from the live ORM (pattern f1a2b3c4d5e6/f4a3b2c1d0e5),
which silently pulled every later column of the model into this revision -
including the FKs to auftrag_standort that x1a2b3c4d5e6 creates 29 revisions
further up the chain. A fresh `alembic upgrade head` therefore died here with
"relation auftrag_standort does not exist". The columns added later
(intern_notiz, ist_produktiv, GPS waypoints, ...) come from their own
migrations via ADD COLUMN IF NOT EXISTS, so the schema at head is unchanged.
"""
from typing import Sequence, Tuple, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f6a5b4c3d2e1"
down_revision: Union[str, None] = "h1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ZEITBUCHUNG_DDL = """
CREATE TABLE IF NOT EXISTS zeiteintrag_leistungen (
    id UUID DEFAULT uuid_generate_v4() NOT NULL,
    tenant_id UUID NOT NULL,
    user_id UUID NOT NULL,
    auftrag_id UUID NOT NULL,
    auftrag_leistung_id UUID,
    zeiteintrag_id UUID,
    kolonne_id UUID,
    start_zeit TIMESTAMP WITH TIME ZONE NOT NULL,
    end_zeit TIMESTAMP WITH TIME ZONE,
    notiz TEXT,
    is_storniert BOOLEAN DEFAULT false NOT NULL,
    storniert_am TIMESTAMP WITH TIME ZONE,
    storniert_von UUID,
    storno_grund TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT check_zeitbuchung_zeitraum
        CHECK (end_zeit IS NULL OR end_zeit >= start_zeit),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE,
    FOREIGN KEY(user_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE,
    FOREIGN KEY(auftrag_id) REFERENCES auftraege (id) ON DELETE CASCADE,
    FOREIGN KEY(auftrag_leistung_id) REFERENCES auftrag_leistungen (id) ON DELETE SET NULL,
    FOREIGN KEY(zeiteintrag_id) REFERENCES zeiteintrag (id) ON DELETE SET NULL,
    FOREIGN KEY(kolonne_id) REFERENCES kolonnen (id) ON DELETE SET NULL,
    FOREIGN KEY(storniert_von) REFERENCES mitarbeiter (id) ON DELETE SET NULL
)
"""

_ZEITBUCHUNG_INDEXES: Tuple[Tuple[str, str], ...] = (
    ("idx_zeitbuchung_auftrag", "tenant_id, auftrag_id"),
    ("idx_zeitbuchung_user_start", "tenant_id, user_id, start_zeit"),
    ("ix_zeiteintrag_leistungen_auftrag_id", "auftrag_id"),
    ("ix_zeiteintrag_leistungen_start_zeit", "start_zeit"),
    ("ix_zeiteintrag_leistungen_tenant_id", "tenant_id"),
    ("ix_zeiteintrag_leistungen_user_id", "user_id"),
)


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

    # 5) zeiteintrag_leistungen (frozen MS 2 DDL)
    op.execute(_ZEITBUCHUNG_DDL)
    for name, columns in _ZEITBUCHUNG_INDEXES:
        op.execute(
            f"CREATE INDEX IF NOT EXISTS {name} "
            f"ON zeiteintrag_leistungen ({columns})"
        )


def downgrade() -> None:
    for name, _ in reversed(_ZEITBUCHUNG_INDEXES):
        op.execute(f"DROP INDEX IF EXISTS {name}")
    op.execute("DROP TABLE IF EXISTS zeiteintrag_leistungen")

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
