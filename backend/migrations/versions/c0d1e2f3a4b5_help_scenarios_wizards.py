"""Pillar 4: DB-backed Help Scenarios & Interactive Spotlight Wizard Steps.

Revision ID: c0d1e2f3a4b5
Revises: b9c0d1e2f3a4
Create Date: 2026-12-16
"""
from typing import List, Sequence, Union

from alembic import op

from app.services.help_scenarios_seed import build_seed_upgrade_statements

revision: str = "c0d1e2f3a4b5"
down_revision: Union[str, None] = "b9c0d1e2f3a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DDL_UPGRADE_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS help_scenarios (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        slug TEXT NOT NULL UNIQUE,
        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        role_scope JSONB NOT NULL DEFAULT '[]'::jsonb,
        module_flag TEXT,
        description TEXT NOT NULL DEFAULT '',
        estimated_sec INTEGER NOT NULL DEFAULT 120,
        sort_order INTEGER NOT NULL DEFAULT 0,
        is_active BOOLEAN NOT NULL DEFAULT true,
        version INTEGER NOT NULL DEFAULT 1,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT check_help_scenario_estimated_sec CHECK (estimated_sec >= 10 AND estimated_sec <= 7200),
        CONSTRAINT check_help_scenario_version CHECK (version >= 1)
    );""",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_help_scenarios_slug ON help_scenarios (slug);",
    "CREATE INDEX IF NOT EXISTS ix_help_scenarios_tenant_id ON help_scenarios (tenant_id);",
    "CREATE INDEX IF NOT EXISTS idx_help_scenarios_tenant_active ON help_scenarios (tenant_id, is_active, sort_order);",
    "CREATE INDEX IF NOT EXISTS idx_help_scenarios_category ON help_scenarios (category, is_active);",
    """CREATE TABLE IF NOT EXISTS help_wizard_steps (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        scenario_id UUID NOT NULL REFERENCES help_scenarios(id) ON DELETE CASCADE,
        step_order INTEGER NOT NULL,
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        route TEXT NOT NULL,
        target_selectors JSONB NOT NULL DEFAULT '[]'::jsonb,
        action_type TEXT NOT NULL DEFAULT 'observe',
        action_payload JSONB,
        arrow_placement TEXT NOT NULL DEFAULT 'auto',
        mobile_hint TEXT,
        CONSTRAINT uq_help_wizard_step_order UNIQUE (scenario_id, step_order),
        CONSTRAINT check_help_step_order_positive CHECK (step_order >= 1),
        CONSTRAINT check_help_step_action_type CHECK (action_type IN ('observe', 'click', 'fill', 'navigate')),
        CONSTRAINT check_help_step_arrow_placement CHECK (arrow_placement IN ('auto', 'top', 'bottom', 'left', 'right', 'none'))
    );""",
    "CREATE INDEX IF NOT EXISTS ix_help_wizard_steps_scenario_id ON help_wizard_steps (scenario_id);",
    "CREATE INDEX IF NOT EXISTS idx_help_wizard_steps_scenario_order ON help_wizard_steps (scenario_id, step_order);",
]

_UPGRADE_STATEMENTS: List[str] = _DDL_UPGRADE_STATEMENTS + build_seed_upgrade_statements()

_DOWNGRADE_STATEMENTS = [
    "DROP INDEX IF EXISTS idx_help_wizard_steps_scenario_order;",
    "DROP INDEX IF EXISTS ix_help_wizard_steps_scenario_id;",
    "DROP TABLE IF EXISTS help_wizard_steps;",
    "DROP INDEX IF EXISTS idx_help_scenarios_category;",
    "DROP INDEX IF EXISTS idx_help_scenarios_tenant_active;",
    "DROP INDEX IF EXISTS ix_help_scenarios_tenant_id;",
    "DROP INDEX IF EXISTS ix_help_scenarios_slug;",
    "DROP TABLE IF EXISTS help_scenarios;",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
