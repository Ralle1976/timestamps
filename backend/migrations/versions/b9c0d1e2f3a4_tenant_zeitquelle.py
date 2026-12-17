"""Tenant-Zeitquelle: konfigurierbarer NTP-Abgleich (system_ntp | ntp_abgleich).

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
Create Date: 2026-12-16
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "b9c0d1e2f3a4"
down_revision: Union[str, None] = "a8b9c0d1e2f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    """
    ALTER TABLE tenant_settings
    ADD COLUMN IF NOT EXISTS zeitquelle_modus TEXT NOT NULL DEFAULT 'system_ntp'
    """,
    """
    ALTER TABLE tenant_settings
    ADD COLUMN IF NOT EXISTS zeitserver_hosts TEXT NULL DEFAULT 'ptbtime1.ptb.de, ptbtime2.ptb.de, de.pool.ntp.org'
    """,
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_zeitquelle_modus_values",
    """
    ALTER TABLE tenant_settings
    ADD CONSTRAINT check_zeitquelle_modus_values
    CHECK (zeitquelle_modus IN ('system_ntp', 'ntp_abgleich'))
    """,
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_zeitquelle_modus_values",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS zeitserver_hosts",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS zeitquelle_modus",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
