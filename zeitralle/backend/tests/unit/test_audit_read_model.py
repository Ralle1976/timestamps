"""Audit read model migration: find_first_tampered_entry + audit_log_chain_view.

Both endpoints selected columns from a view that no migration had created
(GET /audit/chain, /audit/verify-integrity -> 500 in production)."""
import ast
import importlib.util
import re
from pathlib import Path

import pytest

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_MIGRATION_PATH = _BACKEND_ROOT / "migrations" / "versions" / "c3d4e5f6a7b8_audit_read_model.py"
_ROUTER_PATH = _BACKEND_ROOT / "app" / "routers" / "audit.py"


@pytest.fixture(scope="module")
def migration():
    spec = importlib.util.spec_from_file_location("audit_read_model_migration", _MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _view_columns(view: str) -> set:
    # unaliased "a.<column>" plus every "AS <alias>" (quoted names included)
    return set(re.findall(r'\ba\."?(\w+)"?', view)) | set(re.findall(r"\bAS\s+(\w+)", view))


def _columns_selected_from_view() -> set:
    selected = set()
    for node in ast.walk(ast.parse(_ROUTER_PATH.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            for statement in node.value.split("FROM audit_log_chain_view")[:-1]:
                selected.update(c.strip() for c in statement.split("SELECT", 1)[1].split(","))
    return selected


def test_tampered_lookup(migration):
    sql = migration.SQL_FIND_FIRST_TAMPERED
    assert "find_first_tampered_entry(p_tenant_id UUID)" in sql
    assert "FROM verify_audit_log_integrity(p_tenant_id)" in sql
    assert "WHERE is_valid = false" in sql
    assert "ORDER BY sequence_num ASC" in sql


def test_router_selects_only_view_columns(migration):
    # the legacy draft of the view lacked neuer_wert - copying it would have
    # left GET /audit/chain broken
    assert _columns_selected_from_view() <= _view_columns(migration.SQL_CHAIN_VIEW)
    assert _columns_selected_from_view(), "router no longer reads audit_log_chain_view"


def test_view_runs_with_the_rights_of_the_caller(migration):
    assert "WITH (security_invoker = true)" in migration.SQL_CHAIN_VIEW
    assert "LEFT JOIN mitarbeiter m ON m.id = a.user_id" in migration.SQL_CHAIN_VIEW


def test_no_legacy_auth_relics(migration):
    for statement in migration.upgrade_statements():
        assert "auth.uid()" not in statement
        assert "SECURITY DEFINER" not in statement


def test_downgrade_removes_both(migration):
    assert list(migration._DOWNGRADE_STATEMENTS) == [
        "DROP VIEW IF EXISTS audit_log_chain_view",
        "DROP FUNCTION IF EXISTS find_first_tampered_entry(UUID)",
    ]
