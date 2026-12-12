"""MS 7: Pflicht-2FA (TOTP) und Zeitmodell-Engine

Revision ID: i1a2b3c4d5e6
Revises: a1b2c3d4e5h0
Create Date: 2026-12-08

Vier neue Tabellen plus Policy-/Constraint-Aenderungen:

  - user_mfa_totp            TOTP-Secret je Konto (Fernet verschluesselt,
                             Schluessel SETTINGS_ENCRYPTION_KEY analog
                             tenant_settings.smtp_password_enc)
  - user_mfa_recovery_codes  Einmal-Codes, nur als SHA-256-Hash gespeichert
  - zeitmodelle              Zeitmodell je Mandant (woche/monat/jahr/
                             saison/gleitzeit), Konfiguration als JSONB
  - mitarbeiter_zeitmodelle  Zuordnung Mitarbeiter -> Zeitmodell mit
                             gueltig_von/gueltig_bis (Ueberschneidungen
                             verhindert der MS-4-Trigger
                             zeitfenster_ueberschneidung_verhindern)

Policy-Felder auf tenant_settings (mfa_pflicht_*) stehen bewusst auf
FALSE-Default: die Pflicht wird pro Mandant auf der Einstellungs-Seite
aktiviert, damit kein bestehendes Konto beim Rollout an der Anmeldung
haengt (Enforcement erzwinge Setup, kein Lockout).

Die starre unique(tenant_id) auf arbeitszeitkalender faellt: Soll-Zeiten
kommen künftig pro Mitarbeiter aus dem zugewiesenen Zeitmodell; der
Tenant-Kalender bleibt als Fallback bestehen.

vier_augen_freigaben bekommt die Aktion mfa_reset (CHECK erweitert).
"""
from typing import List, Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "i1a2b3c4d5e6"
down_revision: Union[str, None] = "a1b2c3d4e5h0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_DDL: List[str] = [
    # ---------------------------------------------------------- TOTP (Pflicht-2FA)
    """
    CREATE TABLE IF NOT EXISTS user_mfa_totp (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        mitarbeiter_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        totp_secret_enc TEXT NOT NULL,
        enabled BOOLEAN DEFAULT false NOT NULL,
        confirmed_at TIMESTAMPTZ,
        last_used_step BIGINT,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT user_mfa_totp_pkey PRIMARY KEY (id),
        CONSTRAINT unique_user_mfa_totp_mitarbeiter UNIQUE (mitarbeiter_id),
        CONSTRAINT check_user_mfa_totp_step
            CHECK (last_used_step IS NULL OR last_used_step >= 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_user_mfa_totp_tenant_id ON user_mfa_totp (tenant_id)",
    """
    CREATE TABLE IF NOT EXISTS user_mfa_recovery_codes (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        mitarbeiter_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        code_hash TEXT NOT NULL,
        verbraucht_am TIMESTAMPTZ,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT user_mfa_recovery_codes_pkey PRIMARY KEY (id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_user_mfa_recovery_mitarbeiter "
    "ON user_mfa_recovery_codes (mitarbeiter_id)",
    "CREATE INDEX IF NOT EXISTS ix_user_mfa_recovery_tenant_id "
    "ON user_mfa_recovery_codes (tenant_id)",
    # ------------------------------------------------------------- Zeitmodelle
    """
    CREATE TABLE IF NOT EXISTS zeitmodelle (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        typ TEXT NOT NULL,
        konfiguration JSONB NOT NULL,
        is_active BOOLEAN DEFAULT true NOT NULL,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT zeitmodelle_pkey PRIMARY KEY (id),
        CONSTRAINT unique_zeitmodell_name_je_tenant UNIQUE (tenant_id, name),
        CONSTRAINT check_zeitmodell_typ CHECK (
            typ IN ('woche', 'monat', 'jahr', 'saison', 'gleitzeit')),
        CONSTRAINT check_zeitmodell_konfig_objekt
            CHECK (jsonb_typeof(konfiguration) = 'object')
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_zeitmodelle_tenant_id ON zeitmodelle (tenant_id)",
    """
    CREATE TABLE IF NOT EXISTS mitarbeiter_zeitmodelle (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        mitarbeiter_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        zeitmodell_id UUID NOT NULL REFERENCES zeitmodelle(id) ON DELETE CASCADE,
        gueltig_von DATE NOT NULL,
        gueltig_bis DATE,
        grund TEXT,
        angelegt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT mitarbeiter_zeitmodelle_pkey PRIMARY KEY (id),
        CONSTRAINT check_mitarbeiter_zeitmodell_zeitraum
            CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von),
        CONSTRAINT check_mitarbeiter_zeitmodell_grund
            CHECK (grund IS NULL OR char_length(btrim(grund)) > 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_mitarbeiter_zeitmodelle_tenant_id "
    "ON mitarbeiter_zeitmodelle (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_mitarbeiter_zeitmodelle_mitarbeiter_id "
    "ON mitarbeiter_zeitmodelle (mitarbeiter_id)",
    # ------------------------------------------------- Mandanten-MFA-Policy
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS mfa_pflicht_aktiv "
    "BOOLEAN DEFAULT false NOT NULL",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS mfa_pflicht_alle_rollen "
    "BOOLEAN DEFAULT false NOT NULL",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS mfa_pflicht_rollen JSONB",
    # ----------------------------- starre Tenant-Kalender-Bindung aufheben
    "ALTER TABLE arbeitszeitkalender "
    "DROP CONSTRAINT IF EXISTS arbeitszeitkalender_tenant_id_key",
]


_VIER_AUGEN_CHECK = (
    "aktion IN ('sammel_storno', 'export_wiedereroeffnung', 'satz_aenderung', "
    "'dsgvo_anonymisierung', 'mfa_reset')"
)


_TRIGGER_TABELLE = ("mitarbeiter_zeitmodelle", "tenant_id, mitarbeiter_id")


def _trigger_ansielerung(tabelle: str, spalten: str) -> List[str]:
    quoted = "','".join(spalten.split(", "))
    return [
        f"DROP TRIGGER IF EXISTS {tabelle}_zeitfenster_guard ON {tabelle}",
        (
            f"CREATE TRIGGER {tabelle}_zeitfenster_guard "
            f"BEFORE INSERT OR UPDATE ON {tabelle} "
            f"FOR EACH ROW EXECUTE FUNCTION "
            f"zeitfenster_ueberschneidung_verhindern('{quoted}')"
        ),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    for statement in _DDL:
        bind.exec_driver_sql(statement)

    # Aktion mfa_reset in die DB-Schranke aufnehmen (MS-4-Constraint erweitern)
    bind.exec_driver_sql(
        "ALTER TABLE vier_augen_freigaben DROP CONSTRAINT IF EXISTS check_vier_augen_aktion"
    )
    bind.exec_driver_sql(
        f"ALTER TABLE vier_augen_freigaben ADD CONSTRAINT check_vier_augen_aktion "
        f"CHECK ({_VIER_AUGEN_CHECK})"
    )

    # Ueberschneidungs-Trigger nur anhaengen, wenn die MS-4-Funktion existiert
    # (frisch eingesetzte DBs erhalten sie ueber b9a4f2c8d1e7, das im selben
    # linearen Chain-Lauf vor dieser Revision ausgefuehrt wird)
    exists = bind.exec_driver_sql(
        "SELECT 1 FROM pg_proc WHERE proname = 'zeitfenster_ueberschneidung_verhindern'"
    ).fetchone()
    if exists:
        for statement in _trigger_ansielerung(*_TRIGGER_TABELLE):
            bind.exec_driver_sql(statement)


def downgrade() -> None:
    bind = op.get_bind()
    for tabelle, _ in [_TRIGGER_TABELLE]:
        bind.exec_driver_sql(f"DROP TRIGGER IF EXISTS {tabelle}_zeitfenster_guard ON {tabelle}")
    bind.exec_driver_sql(
        "ALTER TABLE vier_augen_freigaben DROP CONSTRAINT IF EXISTS check_vier_augen_aktion"
    )
    bind.exec_driver_sql(
        f"ALTER TABLE vier_augen_freigaben ADD CONSTRAINT check_vier_augen_aktion "
        f"CHECK (aktion IN ('sammel_storno', 'export_wiedereroeffnung', "
        f"'satz_aenderung', 'dsgvo_anonymisierung'))"
    )
    bind.exec_driver_sql("DROP TABLE IF EXISTS mitarbeiter_zeitmodelle")
    bind.exec_driver_sql("DROP TABLE IF EXISTS zeitmodelle")
    bind.exec_driver_sql("DROP TABLE IF EXISTS user_mfa_recovery_codes")
    bind.exec_driver_sql("DROP TABLE IF EXISTS user_mfa_totp")
    bind.exec_driver_sql(
        "ALTER TABLE tenant_settings "
        "DROP COLUMN IF EXISTS mfa_pflicht_rollen, "
        "DROP COLUMN IF EXISTS mfa_pflicht_alle_rollen, "
        "DROP COLUMN IF EXISTS mfa_pflicht_aktiv"
    )
    # unique(tenant_id) wiederherstellen (leere Tabelle im Downgrade-Szenario
    # vorausgesetzt — Kalender-Historie existiert vor MS 7 nicht)
    bind.exec_driver_sql(
        "ALTER TABLE arbeitszeitkalender "
        "ADD CONSTRAINT arbeitszeitkalender_tenant_id_key UNIQUE (tenant_id)"
    )
