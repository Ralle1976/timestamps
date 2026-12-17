"""Drop legacy zeiteintrag.gps_requires_consent CHECK constraint (#88).

Revision ID: d1e2f3a4b5c6
Revises: c0d1e2f3a4b5
Create Date: 2026-12-17

GPS consent was moved to dedicated audit table `gps_consent` in f4a3b2c1d0e5,
while Zeiteintrag ORM does not carry `gps_consent`/`gps_zweck`. Legacy
base_sql databases still retained CHECK `gps_requires_consent`, rejecting
GPS clock-in / seed rows on `zeiteintrag`. Drop it idempotently.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "d1e2f3a4b5c6"
down_revision: Union[str, None] = "c0d1e2f3a4b5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS gps_requires_consent")


def downgrade() -> None:
    # Legacy CHECK referenced zeiteintrag.gps_consent/gps_zweck replaced by table gps_consent.
    pass
