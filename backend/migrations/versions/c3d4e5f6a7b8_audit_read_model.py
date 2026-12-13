"""audit read model: find_first_tampered_entry + audit_log_chain_view

Revision ID: c3d4e5f6a7b8
Revises: b2c1d0e5f4a3
Create Date: 2026-11-24

Both objects are defined in
backend/migrations/base_sql/20250119_006_immutable_audit_log.sql, but after the
statement at which that script stopped on the deploy target (postgres:16),
so they never reached the database. GET /audit/verify-integrity, /audit/chain
and /audit/entry/{id} answered 500 in production until this migration.

The view differs from the 006 draft:
- it carries neuer_wert (both audit endpoints select it)
- security_invoker: the view runs with the rights of the caller, so future
  RLS policies on audit_log also apply to reads through the view
- no ORDER BY inside the view (both callers sort themselves) and no
  hash_length (no consumer)

Because the column list changed, the view is dropped before it is created
again: CREATE OR REPLACE VIEW cannot rename or remove a view column.
"""
from typing import List

from alembic import op

# flake8: noqa: E501

revision: str = "c3d4e5f6a7b8"
down_revision: str = "b2c1d0e5f4a3"
branch_labels = None
depends_on = None


SQL_FIND_FIRST_TAMPERED = """
CREATE OR REPLACE FUNCTION find_first_tampered_entry(p_tenant_id UUID)
RETURNS UUID AS $$
DECLARE
    v_first_invalid UUID;
BEGIN
    SELECT entry_id INTO v_first_invalid
    FROM verify_audit_log_integrity(p_tenant_id)
    WHERE is_valid = false
    ORDER BY sequence_num ASC
    LIMIT 1;

    RETURN v_first_invalid;
END;
$$ LANGUAGE plpgsql
"""

# CREATE OR REPLACE VIEW kann die Spaltenliste nicht aendern - PG verlangt
# ALTER VIEW ... RENAME COLUMN dafuer. Die alte 006-Sicht hatte
# 'hash_length' an Position 13, diese Migration hat dort 'neuer_wert'.
# Auf einer DB, auf der das Legacy-Skript lief, bricht der Replace deshalb
# mit InvalidTableDefinitionError ab ("kann Namen der Sichtspalte
# 'hash_length' nicht in 'neuer_wert' aendern") - und damit die gesamte
# Migration. Deshalb: alte Sicht vorher weg, dann neu anlegen.
SQL_DROP_CHAIN_VIEW = "DROP VIEW IF EXISTS audit_log_chain_view"

SQL_CHAIN_VIEW = """
CREATE VIEW audit_log_chain_view
WITH (security_invoker = true) AS
SELECT
    a.id,
    a.tenant_id,
    a.sequence_number,
    a.aktion,
    a.entitaet_typ,
    a.entitaet_id,
    a.user_id,
    m.name AS user_name,
    a."timestamp",
    a.previous_hash,
    a.current_hash,
    CASE
        WHEN a.previous_hash = 'GENESIS' THEN 'GENESIS_BLOCK'
        ELSE 'CHAINED'
    END AS block_type,
    a.neuer_wert
FROM audit_log a
LEFT JOIN mitarbeiter m ON m.id = a.user_id
"""

_UPGRADE_STATEMENTS = (SQL_FIND_FIRST_TAMPERED, SQL_DROP_CHAIN_VIEW, SQL_CHAIN_VIEW)

_DOWNGRADE_STATEMENTS = (
    "DROP VIEW IF EXISTS audit_log_chain_view",
    "DROP FUNCTION IF EXISTS find_first_tampered_entry(UUID)",
)


def upgrade_statements() -> List[str]:
    """Upgrade-SQL in Ausfuehrungsreihenfolge (Nutzt auch das Integration-Test-Bootstrap)."""
    return list(_UPGRADE_STATEMENTS)


def _execute(statement: str) -> None:
    # exec_driver_sql statt op.execute: op.execute koerziert Strings nach
    # text() und parst ':name' als Bind-Param - plpgsql-Zuweisungen (':=')
    # wuerden auf asyncpg als Syntaxfehler enden. exec_driver_sql reicht
    # das Statement roh an den Treiber durch.
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _UPGRADE_STATEMENTS:
        _execute(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE_STATEMENTS:
        _execute(statement)
