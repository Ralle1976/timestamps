"""add zeiteintrag pause_dauer

Revision ID: b7e4f0c2a9d5
Revises: d5f8a2b7c3e1
Create Date: 2026-09-25

Additive migration for the pre-alembic database (schema was created by
hand-written SQL): only op.add_column — no CREATE TABLE for tables that
already exist.

pause_dauer backs the JArbSchG §11 pause check in
app/services/jarbschg_service.py, which previously referenced a
Zeiteintrag.pause_dauer field that never existed on the model.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "b7e4f0c2a9d5"
down_revision: Union[str, None] = "d5f8a2b7c3e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "zeiteintrag",
        sa.Column(
            "pause_dauer",
            sa.Numeric(5, 2),
            nullable=True,
            comment="Break duration in hours (JArbSchG §11 pause check)",
        ),
    )


def downgrade() -> None:
    op.drop_column("zeiteintrag", "pause_dauer")
