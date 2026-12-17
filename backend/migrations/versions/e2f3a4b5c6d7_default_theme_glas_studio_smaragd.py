"""Set default theme preset to buero_smaragd and UI variant to saas_modern.

Revision ID: e2f3a4b5c6d7
Revises: d1e2f3a4b5c6
Create Date: 2026-12-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e2f3a4b5c6d7"
down_revision: Union[str, None] = "d1e2f3a4b5c6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "tenant_settings",
        "theme_preset",
        existing_type=sa.Text(),
        server_default=sa.text("'buero_smaragd'"),
        existing_nullable=False,
    )
    op.alter_column(
        "tenant_settings",
        "ui_variant",
        existing_type=sa.Text(),
        server_default=sa.text("'saas_modern'"),
        existing_nullable=False,
    )
    op.execute(
        "UPDATE tenant_settings SET theme_preset = 'buero_smaragd', ui_variant = 'saas_modern' "
        "WHERE theme_preset = 'bau_orange' AND ui_variant = 'werkbank_klar' "
        "AND brand_accent_hex IS NULL AND brand_name_override IS NULL"
    )


def downgrade() -> None:
    op.alter_column(
        "tenant_settings",
        "ui_variant",
        existing_type=sa.Text(),
        server_default=sa.text("'werkbank_klar'"),
        existing_nullable=False,
    )
    op.alter_column(
        "tenant_settings",
        "theme_preset",
        existing_type=sa.Text(),
        server_default=sa.text("'bau_orange'"),
        existing_nullable=False,
    )
