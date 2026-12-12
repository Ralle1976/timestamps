"""Tenant Branding & Theme Presets: theme_preset, brand_accent_hex, brand_name_override.

Revision ID: y1a2b3c4d5e6
Revises: x1a2b3c4d5e6
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op

revision: str = "y1a2b3c4d5e6"
down_revision: Union[str, None] = "x1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS theme_preset TEXT NOT NULL DEFAULT 'bau_orange'",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS brand_accent_hex TEXT NULL",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS brand_name_override TEXT NULL",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_theme_preset_values",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_theme_preset_values "
        "CHECK (theme_preset IN ('bau_orange', 'industrie_blau', 'buero_smaragd', 'obsidian_gold', 'alpin_graphit'))"
    ),
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_brand_accent_hex_format",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_brand_accent_hex_format "
        "CHECK (brand_accent_hex IS NULL OR brand_accent_hex ~ '^#[0-9A-Fa-f]{6}$')"
    ),
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_brand_name_override_len",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_brand_name_override_len "
        "CHECK (brand_name_override IS NULL OR char_length(btrim(brand_name_override)) BETWEEN 1 AND 64)"
    ),
]

_DOWNGRADE_STATEMENTS = [
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_brand_name_override_len",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_brand_accent_hex_format",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_theme_preset_values",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS brand_name_override",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS brand_accent_hex",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS theme_preset",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
