"""soll-arbeitszeitkalender + feiertag pro tenant

Revision ID: e7f2b8c4d9a1
Revises: a3e7c9f1b2d4
Create Date: 2026-09-26

Soll-Arbeitszeitkalender (MVP): one active calendar per tenant
(working days + target weekly hours, one calendar per tenant via
unique tenant_id; `gueltig_ab` prepares later calendar history) and
tenant-specific holidays (they differ by Bundesland, so the admin
maintains the days valid for his business). No data conversion.

Enables soll-hours calculation per period; the actual-vs-target
(Ist-Abgleich against zeiteintrag) is a separate follow-up task.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "e7f2b8c4d9a1"
down_revision: Union[str, None] = "a3e7c9f1b2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ARBEITSTAGE_CHECK = (
    "arbeitstage ~ '^(mo|di|mi|do|fr|sa|so)(,(mo|di|mi|do|fr|sa|so))*$'"
)
_SOLL_CHECK = "soll_wochenstunden > 0 AND soll_wochenstunden <= 60"


def upgrade() -> None:
    op.create_table(
        "arbeitszeitkalender",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "arbeitstage",
            sa.Text(),
            nullable=False,
            comment="Comma-separated weekdays: mo,di,mi,do,fr,sa,so",
        ),
        sa.Column(
            "soll_wochenstunden",
            sa.Numeric(5, 2),
            nullable=False,
            comment="Target hours per week (> 0, <= 60)",
        ),
        sa.Column(
            "gueltig_ab",
            sa.Date(),
            nullable=False,
            server_default=sa.text("CURRENT_DATE"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.CheckConstraint(_ARBEITSTAGE_CHECK, name="check_arbeitstage_values"),
        sa.CheckConstraint(_SOLL_CHECK, name="check_soll_wochenstunden_range"),
    )

    op.create_table(
        "feiertag",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("datum", sa.Date(), nullable=False),
        sa.Column("bezeichnung", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.UniqueConstraint("tenant_id", "datum", name="unique_feiertag_tenant_datum"),
    )
    op.create_index(
        "ix_feiertag_tenant_datum",
        "feiertag",
        ["tenant_id", "datum"],
    )


def downgrade() -> None:
    op.drop_index("ix_feiertag_tenant_datum", table_name="feiertag")
    op.drop_table("feiertag")
    op.drop_table("arbeitszeitkalender")
