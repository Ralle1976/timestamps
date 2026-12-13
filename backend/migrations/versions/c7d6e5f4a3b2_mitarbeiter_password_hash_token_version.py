"""mitarbeiter.password_hash + token_version (self-hosted auth)

Revision ID: c7d6e5f4a3b2
Revises: b8c7d6e5f4a3
Create Date: 2026-11-19

Self-hosted PostgreSQL auth upgrade — password_hash + token_version.
Login verifies bcrypt hashes stored on mitarbeiter (password_hash,
NULL = no password login, so existing rows keep working untouched).
token_version enables refresh-token revocation: it is bumped on
logout/password change/reset; refresh tokens embed the version at
issue time and are rejected once the DB value is higher.

Additive only, DDL rendered from app/models/mitarbeiter.py.
"""
from alembic import op

revision = "c7d6e5f4a3b2"
down_revision = "b8c7d6e5f4a3"
branch_labels = None
depends_on = None

_STATEMENTS = [
    """ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS password_hash TEXT;""",
    """ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS token_version INTEGER DEFAULT 0 NOT NULL;""",
]


def upgrade():
    for stmt in _STATEMENTS:
        op.execute(stmt)


def downgrade():
    op.execute("ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS token_version")
    op.execute("ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS password_hash")
