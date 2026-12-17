"""add mindestlohn_geprueft + audit_log fk restrict

Revision ID: 8c4f2a91d7b3
Revises:
Create Date: 2026-09-25

Additive migration for the pre-alembic database (schema was created by
hand-written SQL): only op.add_column / op.drop_constraint /
op.create_foreign_key — no CREATE TABLE for tables that already exist.
"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

from migrations.base_schema import ensure_base_schema

# revision identifiers, used by Alembic.
revision: str = "8c4f2a91d7b3"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not context.is_offline_mode():
        ensure_base_schema(op.get_bind())

    op.add_column(
        "zeiteintrag",
        sa.Column(
            "mindestlohn_geprueft",
            sa.Boolean(),
            nullable=True,
            server_default="false",
            comment="MiLoG minimum wage compliance checked",
        ),
    )

    # Audit rows must survive tenant deletion (N4), so RESTRICT replaces CASCADE.
    op.drop_constraint("audit_log_tenant_id_fkey", "audit_log", type_="foreignkey")
    op.create_foreign_key(
        "audit_log_tenant_id_fkey",
        "audit_log",
        "tenants",
        ["tenant_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("audit_log_tenant_id_fkey", "audit_log", type_="foreignkey")
    op.create_foreign_key(
        "audit_log_tenant_id_fkey",
        "audit_log",
        "tenants",
        ["tenant_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_column("zeiteintrag", "mindestlohn_geprueft")
