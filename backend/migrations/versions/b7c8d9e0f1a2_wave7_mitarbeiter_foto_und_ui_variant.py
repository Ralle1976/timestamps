"""Wave 7: Optionales Mitarbeiter-Profilfoto (DSGVO Art. 6 Abs. 1 lit. a) & UI-Stilvariante.

Revision ID: b7c8d9e0f1a2
Revises: a6b7c8d9e0f1
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b7c8d9e0f1a2"
down_revision: Union[str, None] = "a6b7c8d9e0f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS foto_storage_key TEXT NULL;",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS foto_einwilligung_am TIMESTAMPTZ NULL;",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS ui_variant TEXT NOT NULL DEFAULT 'werkbank_klar';",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_ui_variant_values;",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_ui_variant_values "
        "CHECK (ui_variant IN ('werkbank_klar', 'saas_modern', 'leitstand_kompakt', 'kontrast_barrierefrei'));"
    ),
]

_DOWNGRADE_STATEMENTS = [
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_ui_variant_values;",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS ui_variant;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS foto_einwilligung_am;",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS foto_storage_key;",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
