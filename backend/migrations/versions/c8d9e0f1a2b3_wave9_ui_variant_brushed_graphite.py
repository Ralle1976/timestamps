"""Wave 9: 5th optical UI variant `brushed_graphite` (opt-in prototype).

Widens check_ui_variant_values by the new value (purely additive, existing rows unchanged).
Without this migration the parser accepts the value and the first INSERT ends with an IntegrityError.

Revision ID: c8d9e0f1a2b3
Revises: b7c8d9e0f1a2
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op

revision: str = "c8d9e0f1a2b3"
down_revision: Union[str, None] = "b7c8d9e0f1a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Same order as the Wave 7 migration: drop the constraint, then re-add it with the extra value.
_UPGRADE_STATEMENTS = [
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_ui_variant_values;",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_ui_variant_values "
        "CHECK (ui_variant IN ('werkbank_klar', 'saas_modern', 'leitstand_kompakt', "
        "'kontrast_barrierefrei', 'brushed_graphite'));"
    ),
]

# A downgrade must not fail on rows that carry the new value: reset them first.
_DOWNGRADE_STATEMENTS = [
    "UPDATE tenant_settings SET ui_variant = 'werkbank_klar' WHERE ui_variant = 'brushed_graphite';",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_ui_variant_values;",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_ui_variant_values "
        "CHECK (ui_variant IN ('werkbank_klar', 'saas_modern', 'leitstand_kompakt', 'kontrast_barrierefrei'));"
    ),
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
