"""antrag: krank = Anzeige statt Antrag (§5 EFZG)

Revision ID: a3e7c9f1b2d4
Revises: b7e4f0c2a9d5
Create Date: 2026-09-26

Sick reports (typ='krank') are legal NOTIFICATIONS under §5 EFZG
(duty to report), not approval requests: the employer cannot reject
them. New status 'angezeigt' is assigned directly on creation; the
approval flow stays reserved for urlaub/gleitzeit/sonderurlaub/unbezahlt.

Replaces the check_status_values constraint and migrates existing
open sick reports to the new status.
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3e7c9f1b2d4"
down_revision: Union[str, None] = "b7e4f0c2a9d5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_OLD_CHECK = "status IN ('offen', 'genehmigt', 'abgelehnt', 'zurückgezogen')"
_NEW_CHECK = (
    "status IN ('offen', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'angezeigt')"
)


def upgrade() -> None:
    # Constraint-Name variiert je nach Bootstrap-Pfad: Supabase-Initial-SQL
    # nutzte check_status_values, frisches Postgres erzeugt antrag_status_check.
    # Daher namen-agnostisch die status-Check-Constraint entfernen.
    op.execute(
        """
        DO $$
        DECLARE c text;
        BEGIN
            SELECT conname INTO c FROM pg_constraint
            WHERE conrelid = 'antrag'::regclass AND contype = 'c'
              AND pg_get_constraintdef(oid) LIKE '%status%';
            IF c IS NOT NULL THEN
                EXECUTE format('ALTER TABLE antrag DROP CONSTRAINT %I', c);
            END IF;
        END $$;
        """
    )
    # krank = Anzeige (§5 EFZG): existing open sick reports become notifications.
    op.execute(
        "UPDATE antrag SET status = 'angezeigt' WHERE typ = 'krank' AND status = 'offen'"
    )
    op.create_check_constraint("check_status_values", "antrag", _NEW_CHECK)


def downgrade() -> None:
    op.execute("ALTER TABLE antrag DROP CONSTRAINT IF EXISTS check_status_values")
    op.execute(
        "UPDATE antrag SET status = 'offen' WHERE typ = 'krank' AND status = 'angezeigt'"
    )
    # Safety net: a sick report can never legitimately be 'genehmigt'
    # (approval is blocked for krank), so reset any historical anomaly
    # before the old constraint comes back.
    op.execute(
        "UPDATE antrag SET status = 'offen' WHERE typ = 'krank' AND status = 'genehmigt'"
    )
    op.create_check_constraint("check_status_values", "antrag", _OLD_CHECK)
