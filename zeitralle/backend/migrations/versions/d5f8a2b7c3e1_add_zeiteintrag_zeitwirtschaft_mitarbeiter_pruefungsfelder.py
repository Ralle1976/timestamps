"""add zeiteintrag zeitwirtschaft fields + mitarbeiter pruefungs ids

Revision ID: d5f8a2b7c3e1
Revises: 8c4f2a91d7b3
Create Date: 2026-09-25

Additive migration for the pre-alembic database (schema was created by
hand-written SQL): only op.add_column — no CREATE TABLE for tables that
already exist.

The columns back the GoBD export fields in app/services/export_service.py
(SV-Pruefung, Lohnsteuer, FKS/Zoll) that previously referenced fields
which never existed on the models.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "d5f8a2b7c3e1"
down_revision: Union[str, None] = "8c4f2a91d7b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "zeiteintrag",
        sa.Column(
            "arbeitsbeginn",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Start of work on the entry day",
        ),
    )
    op.add_column(
        "zeiteintrag",
        sa.Column(
            "arbeitsende",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="End of work on the entry day",
        ),
    )
    op.add_column(
        "zeiteintrag",
        sa.Column(
            "reisezeit",
            sa.Numeric(5, 2),
            nullable=True,
            comment="Travel time in hours (Lohnsteuer export)",
        ),
    )
    op.add_column(
        "zeiteintrag",
        sa.Column(
            "bereitschaftszeit",
            sa.Numeric(5, 2),
            nullable=True,
            comment="On-call time in hours (Lohnsteuer export)",
        ),
    )
    op.add_column(
        "zeiteintrag",
        sa.Column(
            "homeoffice",
            sa.Boolean(),
            nullable=True,
            server_default="false",
            comment="Work day performed in home office",
        ),
    )
    op.add_column(
        "zeiteintrag",
        sa.Column(
            "dienstwagen_nutzung",
            sa.Boolean(),
            nullable=True,
            server_default="false",
            comment="Company car used on the entry day",
        ),
    )
    op.add_column(
        "mitarbeiter",
        sa.Column(
            "sv_nummer",
            sa.Text(),
            nullable=True,
            comment="Social security number (DRV SV-Pruefung)",
        ),
    )
    op.add_column(
        "mitarbeiter",
        sa.Column(
            "steuer_id",
            sa.Text(),
            nullable=True,
            comment="Tax ID (Lohnsteuer-Pruefung)",
        ),
    )
    op.add_column(
        "mitarbeiter",
        sa.Column(
            "ausweis_nummer",
            sa.Text(),
            nullable=True,
            comment="ID card number (FKS/Zoll-Pruefung)",
        ),
    )


def downgrade() -> None:
    op.drop_column("mitarbeiter", "ausweis_nummer")
    op.drop_column("mitarbeiter", "steuer_id")
    op.drop_column("mitarbeiter", "sv_nummer")
    op.drop_column("zeiteintrag", "dienstwagen_nutzung")
    op.drop_column("zeiteintrag", "homeoffice")
    op.drop_column("zeiteintrag", "bereitschaftszeit")
    op.drop_column("zeiteintrag", "reisezeit")
    op.drop_column("zeiteintrag", "arbeitsende")
    op.drop_column("zeiteintrag", "arbeitsbeginn")
