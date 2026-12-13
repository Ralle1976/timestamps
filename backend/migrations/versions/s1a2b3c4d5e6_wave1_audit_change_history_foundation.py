"""Wave 1: append-only audit_change_history trigger, tarif_rate_slices, policy_risk_acknowledgements & zeiteintrag timing capture.

Revision ID: s1a2b3c4d5e6
Revises: r1a2b3c4d5e6
Create Date: 2026-12-12
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "s1a2b3c4d5e6"
down_revision: Union[str, None] = "r1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UPGRADE_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS audit_change_history (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
        entity_type TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        action TEXT NOT NULL,
        actor_user_id UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        actor_role TEXT NOT NULL,
        changed_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        valid_from_date DATE NULL,
        reason TEXT NULL,
        before_json JSONB NULL,
        after_json JSONB NULL,
        changed_fields TEXT[] NOT NULL DEFAULT '{}'::text[]
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_audit_change_history_tenant_id ON audit_change_history (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_audit_change_history_entity_type ON audit_change_history (entity_type)",
    "CREATE INDEX IF NOT EXISTS ix_audit_change_history_entity_id ON audit_change_history (entity_id)",
    "CREATE INDEX IF NOT EXISTS ix_audit_change_history_changed_at_utc ON audit_change_history (changed_at_utc)",
    "CREATE INDEX IF NOT EXISTS ix_audit_change_history_valid_from_date ON audit_change_history (valid_from_date)",
    "CREATE INDEX IF NOT EXISTS idx_audit_change_history_tenant_entity ON audit_change_history (tenant_id, entity_type, entity_id)",
    """
    CREATE OR REPLACE FUNCTION enforce_audit_change_history_append_only()
    RETURNS TRIGGER AS $$
    BEGIN
        RAISE EXCEPTION 'audit_change_history is append-only (GoBD)';
    END;
    $$ LANGUAGE plpgsql
    """,
    "DROP TRIGGER IF EXISTS audit_change_history_append_only_trg ON audit_change_history",
    """
    CREATE TRIGGER audit_change_history_append_only_trg
    BEFORE UPDATE OR DELETE ON audit_change_history
    FOR EACH ROW EXECUTE FUNCTION enforce_audit_change_history_append_only()
    """,
    """
    DO $$
    BEGIN
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'timestamps_app') THEN
            GRANT SELECT, INSERT ON audit_change_history TO timestamps_app;
            REVOKE UPDATE, DELETE, TRUNCATE ON audit_change_history FROM timestamps_app;
        END IF;
    END $$
    """,
    """
    CREATE TABLE IF NOT EXISTS tarif_rate_slices (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        entity_type TEXT NOT NULL,
        entity_id UUID NOT NULL,
        code TEXT NOT NULL,
        label TEXT NOT NULL,
        hourly_rate_eur NUMERIC(10, 2) NOT NULL,
        valid_from DATE NOT NULL,
        valid_to DATE NULL,
        reason TEXT NULL,
        is_active BOOLEAN NOT NULL DEFAULT true,
        created_by UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT check_tarif_rate_slice_entity_type CHECK (
            entity_type IN ('tarif_rate', 'leistung_rate', 'qualifikation_rate')
        ),
        CONSTRAINT check_tarif_rate_slice_range CHECK (
            valid_to IS NULL OR valid_to >= valid_from
        )
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_tarif_rate_slices_tenant_id ON tarif_rate_slices (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_tarif_rate_slices_valid_from ON tarif_rate_slices (valid_from)",
    "CREATE INDEX IF NOT EXISTS idx_tarif_rate_slices_lookup ON tarif_rate_slices (tenant_id, entity_type, entity_id, valid_from)",
    """
    CREATE TABLE IF NOT EXISTS policy_risk_acknowledgements (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
        rule_model_id UUID NULL,
        rule_snapshot_version INTEGER NOT NULL DEFAULT 1,
        risk_key TEXT NOT NULL,
        acknowledged_by UUID NULL REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        acknowledged_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        reference_note TEXT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_policy_risk_acknowledgements_tenant_id ON policy_risk_acknowledgements (tenant_id)",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS occurred_at_utc TIMESTAMPTZ NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS server_received_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS event_timezone TEXT NOT NULL DEFAULT 'Europe/Berlin'",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS client_clock_drift_sec INTEGER NULL",
]

_DOWNGRADE_STATEMENTS: List[str] = [
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS client_clock_drift_sec",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS event_timezone",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS server_received_at_utc",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS occurred_at_utc",
    "DROP TABLE IF EXISTS policy_risk_acknowledgements",
    "DROP TABLE IF EXISTS tarif_rate_slices",
    "DROP TRIGGER IF EXISTS audit_change_history_append_only_trg ON audit_change_history",
    "DROP FUNCTION IF EXISTS enforce_audit_change_history_append_only()",
    "DROP TABLE IF EXISTS audit_change_history",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
