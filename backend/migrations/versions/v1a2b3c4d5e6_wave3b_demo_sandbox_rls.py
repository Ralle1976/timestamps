"""Wave 3B: Per-Session Demo-Sandbox Felder & Index auf tenants.

Revision ID: v1a2b3c4d5e6
Revises: u1a2b3c4d5e6
Create Date: 2026-12-12
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "v1a2b3c4d5e6"
down_revision: Union[str, None] = "u1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE tenants ADD COLUMN IF NOT EXISTS is_demo_sandbox BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE tenants ADD COLUMN IF NOT EXISTS sandbox_expires_at TIMESTAMPTZ NULL",
    (
        "CREATE INDEX IF NOT EXISTS ix_tenants_demo_sandbox_expires "
        "ON tenants (sandbox_expires_at) WHERE is_demo_sandbox = true"
    ),
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "DROP INDEX IF EXISTS ix_tenants_demo_sandbox_expires",
    "ALTER TABLE tenants DROP COLUMN IF EXISTS sandbox_expires_at",
    "ALTER TABLE tenants DROP COLUMN IF EXISTS is_demo_sandbox",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
