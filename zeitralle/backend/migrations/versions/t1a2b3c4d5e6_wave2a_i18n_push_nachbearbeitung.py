"""Wave 2A: i18n preferred_locale, VAPID Web-Push subscriptions, D1 auto-pause conflicts, §12.2 nachbearbeitungen & bi-temporal zeitmodell columns.

Revision ID: t1a2b3c4d5e6
Revises: s1a2b3c4d5e6
Create Date: 2026-12-12
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "t1a2b3c4d5e6"
down_revision: Union[str, None] = "s1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS preferred_locale TEXT NOT NULL DEFAULT 'de'",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS notify_target_reached BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS notify_arbzg_warning BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS notify_forgot_clockout BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS notify_forgot_clockout_hours INTEGER NOT NULL DEFAULT 11",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_preferred_locale_values",
    (
        "ALTER TABLE mitarbeiter ADD CONSTRAINT check_preferred_locale_values "
        "CHECK (preferred_locale IN ('de', 'en', 'pl', 'tr', 'el', 'ar'))"
    ),
    "ALTER TABLE zeitmodelle ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1",
    "ALTER TABLE zeitmodelle ADD COLUMN IF NOT EXISTS effective_from DATE NOT NULL DEFAULT '2026-01-01'",
    "ALTER TABLE zeitmodelle ADD COLUMN IF NOT EXISTS effective_to DATE NULL",
    "ALTER TABLE zeitmodelle ADD COLUMN IF NOT EXISTS regelwerk JSONB NULL",
    """
    CREATE TABLE IF NOT EXISTS web_push_subscriptions (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        endpoint TEXT NOT NULL,
        p256dh TEXT NOT NULL,
        auth TEXT NOT NULL,
        user_agent TEXT NULL,
        is_active BOOLEAN NOT NULL DEFAULT true,
        created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        last_sent_at_utc TIMESTAMPTZ NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_web_push_subscriptions_tenant_id ON web_push_subscriptions (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_web_push_subscriptions_user_id ON web_push_subscriptions (user_id)",
    "CREATE INDEX IF NOT EXISTS idx_web_push_sub_user ON web_push_subscriptions (tenant_id, user_id, is_active)",
    """
    CREATE TABLE IF NOT EXISTS auto_pause_konflikte (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        work_date DATE NOT NULL,
        raw_gross_min INTEGER NOT NULL DEFAULT 0,
        recorded_break_min INTEGER NOT NULL DEFAULT 0,
        auto_break_min INTEGER NOT NULL DEFAULT 0,
        raw_order_min INTEGER NOT NULL DEFAULT 0,
        effective_order_min INTEGER NOT NULL DEFAULT 0,
        auftrag_id UUID NULL REFERENCES auftraege(id) ON DELETE SET NULL,
        state TEXT NOT NULL DEFAULT 'AUTO_BREAK_UNREVIEWED',
        override_reason_code TEXT NULL,
        reason TEXT NULL,
        resolved_break_start_utc TIMESTAMPTZ NULL,
        resolved_break_end_utc TIMESTAMPTZ NULL,
        reminded_count INTEGER NOT NULL DEFAULT 0,
        last_reminded_at_utc TIMESTAMPTZ NULL,
        resolved_by UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        resolved_at_utc TIMESTAMPTZ NULL,
        created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT check_auto_pause_konflikt_state CHECK (
            state IN ('AUTO_BREAK_UNREVIEWED', 'REMINDED_EMPLOYEE', 'RESOLVED_REAL_BREAK', 'OVERRIDDEN_WORKED_THROUGH', 'PERIOD_LOCKED')
        )
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_auto_pause_konflikte_tenant_id ON auto_pause_konflikte (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_auto_pause_konflikte_user_id ON auto_pause_konflikte (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_auto_pause_konflikte_work_date ON auto_pause_konflikte (work_date)",
    "CREATE INDEX IF NOT EXISTS idx_auto_pause_konflikte_lookup ON auto_pause_konflikte (tenant_id, user_id, work_date)",
    """
    CREATE TABLE IF NOT EXISTS nachbearbeitungen (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        zeiteintrag_id UUID NULL REFERENCES zeiteintrag(id) ON DELETE SET NULL,
        work_date DATE NOT NULL,
        edit_kind TEXT NOT NULL,
        before_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        after_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        reason TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'PENDING_APPROVAL',
        decided_by UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        decided_at_utc TIMESTAMPTZ NULL,
        decision_reason TEXT NULL,
        created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT check_nachbearbeitung_status CHECK (
            status IN ('PENDING_APPROVAL', 'APPROVED', 'REJECTED')
        ),
        CONSTRAINT check_nachbearbeitung_kind CHECK (
            edit_kind IN ('MISSING_BREAK', 'CLOCK_OUT', 'CLOCK_IN', 'WORKED_THROUGH_OVERRIDE')
        )
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_nachbearbeitungen_tenant_id ON nachbearbeitungen (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_nachbearbeitungen_user_id ON nachbearbeitungen (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_nachbearbeitungen_work_date ON nachbearbeitungen (work_date)",
    "CREATE INDEX IF NOT EXISTS ix_nachbearbeitungen_status ON nachbearbeitungen (status)",
    "CREATE INDEX IF NOT EXISTS idx_nachbearbeitungen_tenant_status ON nachbearbeitungen (tenant_id, status, work_date)",
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "DROP TABLE IF EXISTS nachbearbeitungen",
    "DROP TABLE IF EXISTS auto_pause_konflikte",
    "DROP TABLE IF EXISTS web_push_subscriptions",
    "ALTER TABLE zeitmodelle DROP COLUMN IF EXISTS regelwerk",
    "ALTER TABLE zeitmodelle DROP COLUMN IF EXISTS effective_to",
    "ALTER TABLE zeitmodelle DROP COLUMN IF EXISTS effective_from",
    "ALTER TABLE zeitmodelle DROP COLUMN IF EXISTS version",
    "ALTER TABLE mitarbeiter DROP CONSTRAINT IF EXISTS check_preferred_locale_values",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS notify_forgot_clockout_hours",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS notify_forgot_clockout",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS notify_arbzg_warning",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS notify_target_reached",
    "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS preferred_locale",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
