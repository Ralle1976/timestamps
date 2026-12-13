"""tenant_settings DATEV-Spalten (MS 6: DATEV Lohnimportdatenservice)

Revision ID: h1a2b3c4d5e6
Revises: g1a2b3c4d5e6
Create Date: 2026-12-08

OAuth-2.0-Client-Credentials des DATEV-Zugangs je Mandant: client_id,
client_secret (Fernet-verschluesselt, wie smtp_password_enc), Umgebung
(sandbox/produktion) und konfigurierbare Endpunkt-URLs (DATEV-Endpunkte
variieren je nach Zertifizierungsstand; Live-Verwendung braucht DATEV-
Zertifizierung - siehe docs/ms6-datev-gaeb-offline-pwa.md).
"""
from alembic import op

revision = "h1a2b3c4d5e6"
down_revision = "g1a2b3c4d5e6"
branch_labels = None
depends_on = None

_STATEMENTS = [
    """ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS datev_client_id TEXT;""",
    """ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS datev_client_secret_enc TEXT;""",
    """ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS datev_customer_id TEXT;""",
    """ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS datev_umgebung VARCHAR(10);""",
    """ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS datev_token_url TEXT;""",
    """ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS datev_upload_url TEXT;""",
    """DO $$
BEGIN
	IF NOT EXISTS (
		SELECT 1 FROM pg_constraint WHERE conname = 'check_datev_umgebung_values'
	) THEN
		ALTER TABLE tenant_settings
			ADD CONSTRAINT check_datev_umgebung_values
			CHECK (datev_umgebung IS NULL OR datev_umgebung IN ('sandbox', 'produktion'));
	END IF;
END $$;""",
]


def upgrade():
    for stmt in _STATEMENTS:
        op.execute(stmt)


def downgrade():
    op.execute("ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_datev_umgebung_values")
    for spalte in ("datev_client_id", "datev_client_secret_enc", "datev_customer_id", "datev_umgebung", "datev_token_url", "datev_upload_url"):
        op.execute(f"ALTER TABLE tenant_settings DROP COLUMN IF EXISTS {spalte}")
