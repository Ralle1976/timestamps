"""Wave 6: ArbZG-Auswertungszeitzone + Clock-Drift-Policy.

tenant_settings.arbzg_zeitzone (IANA, Default Europe/Berlin),
tenant_settings.clock_drift_{warn,block}_sec (NULL = Stufe aus),
auftraege.arbzg_zeitzone (NULL = Mandanten-Setting, Auslandseinsatz).

Revision ID: a6b7c8d9e0f1
Revises: z4d5e6f7a8b9
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op

revision: str = "a6b7c8d9e0f1"
down_revision: Union[str, None] = "z4d5e6f7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS = [
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS arbzg_zeitzone TEXT NOT NULL DEFAULT 'Europe/Berlin'",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS clock_drift_warn_sec INTEGER NULL DEFAULT 120",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS clock_drift_block_sec INTEGER NULL DEFAULT 600",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_clock_drift_warn_min",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_clock_drift_warn_min "
        "CHECK (clock_drift_warn_sec IS NULL OR clock_drift_warn_sec >= 10)"
    ),
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_clock_drift_block_min",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_clock_drift_block_min "
        "CHECK (clock_drift_block_sec IS NULL OR clock_drift_block_sec >= 30)"
    ),
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_clock_drift_warn_lt_block",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_clock_drift_warn_lt_block "
        "CHECK (clock_drift_warn_sec IS NULL OR clock_drift_block_sec IS NULL "
        "OR clock_drift_warn_sec < clock_drift_block_sec)"
    ),
    "ALTER TABLE auftraege ADD COLUMN IF NOT EXISTS arbzg_zeitzone TEXT NULL",
]

_DOWNGRADE_STATEMENTS = [
    "ALTER TABLE auftraege DROP COLUMN IF EXISTS arbzg_zeitzone",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_clock_drift_warn_lt_block",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_clock_drift_block_min",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_clock_drift_warn_min",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS clock_drift_block_sec",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS clock_drift_warn_sec",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS arbzg_zeitzone",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
