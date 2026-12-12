"""tenant mail settings: SMTP columns on tenant_settings

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-11-24

Einstellungen-Seite (Admin): Mailserver je Mandant. smtp_host NULL heisst,
dass die Server-Voreinstellung aus der Umgebung gilt. Das Passwort liegt als
Fernet-Token (Schluessel SETTINGS_ENCRYPTION_KEY) in smtp_password_enc, nie im
Klartext.

Additiv - DDL aus dem ORM-Modell gerendert (CreateColumn), Muster wie
e5f4a3b2c1d0. ADD COLUMN IF NOT EXISTS haelt das Upgrade idempotent.
"""
from typing import List, Sequence, Union

from alembic import op

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateColumn

from app.models.tenant import TenantSettings

# revision identifiers, used by Alembic.
revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABELLE = "tenant_settings"
_SPALTEN = (
    "smtp_host",
    "smtp_port",
    "smtp_user",
    "smtp_password_enc",
    "smtp_from",
    "smtp_security",
)

_DROP_CONSTRAINT = (
    f"ALTER TABLE {TABELLE} DROP CONSTRAINT IF EXISTS check_smtp_security_values;"
)
_ADD_CONSTRAINT = (
    f"ALTER TABLE {TABELLE} ADD CONSTRAINT check_smtp_security_values "
    "CHECK (smtp_security IS NULL OR smtp_security IN ('starttls', 'ssl', 'none'));"
)


def _add_column_sql(spalte: str) -> str:
    """ALTER TABLE ... ADD COLUMN IF NOT EXISTS aus der ORM-Spalte rendern."""
    ddl = str(CreateColumn(TenantSettings.__table__.c[spalte]).compile(dialect=postgresql.dialect()))
    return f"ALTER TABLE {TABELLE} ADD COLUMN IF NOT EXISTS {ddl};"


def upgrade_statements() -> List[str]:
    statements = [_add_column_sql(spalte) for spalte in _SPALTEN]
    # DROP before ADD keeps the upgrade repeatable when the constraint already exists
    statements += [_DROP_CONSTRAINT, _ADD_CONSTRAINT]
    return statements


def upgrade() -> None:
    for statement in upgrade_statements():
        op.execute(statement)


def downgrade() -> None:
    op.execute(_DROP_CONSTRAINT)
    for spalte in reversed(_SPALTEN):
        op.execute(f"ALTER TABLE {TABELLE} DROP COLUMN IF EXISTS {spalte};")
