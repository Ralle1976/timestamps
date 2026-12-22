"""Unit & Cross-Pillar Contract Tests for PostgreSQL RLS PoC & Selective WebCrypto (ADR-001, S3).

See ``docs/adr/ADR-001-isolation-architecture.md``.
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.rls_poc import (
    ALLOWED_TENANT_COLUMNS,
    RLS_TENANT_SETTING,
    TENANT_SCOPED_TABLES,
    apply_tenant_rls_context,
    build_all_tenant_rls_sql,
    build_tenant_rls_sql,
    build_tenant_rls_statements,
    clear_tenant_rls_context,
    validate_sql_identifier,
    validate_tenant_context,
)
from app.db.database import Base
import app.models  # noqa: F401

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPTS_DIR = REPO_ROOT / "timestamps" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_zero_leak as zl  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Schema Alignment & SQL Whitelist Tests
# ---------------------------------------------------------------------------


def test_tenant_scoped_tables_match_sqlalchemy_metadata() -> None:
    """Every ORM table with a UUID `tenant_id` column is covered by TENANT_SCOPED_TABLES."""
    orm_tenant_tables = {
        table_name
        for table_name, table in Base.metadata.tables.items()
        if "tenant_id" in table.c
    }
    non_tenant_tables = set(Base.metadata.tables.keys()) - orm_tenant_tables

    assert TENANT_SCOPED_TABLES == orm_tenant_tables
    assert {"tenants", "archivierte_exports", "export_protokoll"}.issubset(non_tenant_tables)
    assert {"mitarbeiter", "zeiteintrag", "auftraege", "auftrag_dokumente", "auftrag_akte_eintraege"}.issubset(
        TENANT_SCOPED_TABLES
    )

    for table_name in orm_tenant_tables:
        col_type = type(Base.metadata.tables[table_name].c.tenant_id.type).__name__
        assert col_type == "UUID", f"{table_name}.tenant_id must be UUID, got {col_type}"


@pytest.mark.parametrize(
    "table_name",
    ["zeiteintrag", "mitarbeiter", "auftraege", "auftrag_dokumente", "auftrag_akte_eintraege"],
)
def test_build_tenant_rls_sql_deterministic_and_fail_closed(table_name: str) -> None:
    sql_first = build_tenant_rls_sql(table_name)
    sql_second = build_tenant_rls_sql(table_name)

    assert sql_first == sql_second
    assert f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;" in sql_first
    assert f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;" in sql_first

    expected_pred = f"NULLIF(current_setting('{RLS_TENANT_SETTING}', true), '')::uuid = tenant_id"
    assert f"USING ({expected_pred})" in sql_first
    assert f"WITH CHECK ({expected_pred})" in sql_first

    statements = build_tenant_rls_statements(table_name)
    assert len(statements) == 4
    assert all(";" in stmt for stmt in statements)


def test_build_tenant_rls_sql_without_force_rls() -> None:
    sql = build_tenant_rls_sql("zeiteintrag", force_rls=False)
    assert "ENABLE ROW LEVEL SECURITY;" in sql
    assert "FORCE ROW LEVEL SECURITY;" not in sql


def test_build_all_tenant_rls_sql_covers_all_tables() -> None:
    all_sql = build_all_tenant_rls_sql()
    for table_name in TENANT_SCOPED_TABLES:
        assert f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;" in all_sql


@pytest.mark.parametrize(
    "bad_identifier",
    [
        "",
        "zeiteintrag; DROP TABLE tenants;--",
        "zeiteintrag OR 1=1",
        "public.zeiteintrag",
        '"zeiteintrag"',
        "Zeiteintrag",
        "1leading_digit",
        "select",
        "a" * 64,
        "tenants",  # global table without tenant_id
        "pg_catalog",
        "nonexistent_table",
    ],
)
def test_build_tenant_rls_sql_rejects_unsafe_or_unlisted_tables(bad_identifier: str) -> None:
    with pytest.raises(ValueError):
        build_tenant_rls_sql(bad_identifier)


@pytest.mark.parametrize(
    "bad_column",
    [
        "",
        "tenant_id; --",
        "id",
        "user_id",
        "tenant_id OR true",
    ],
)
def test_build_tenant_rls_sql_rejects_unsafe_columns(bad_column: str) -> None:
    with pytest.raises(ValueError):
        build_tenant_rls_sql("zeiteintrag", tenant_column=bad_column)


def test_validate_sql_identifier_custom_whitelist() -> None:
    assert validate_sql_identifier("tenant_id", whitelist=ALLOWED_TENANT_COLUMNS) == "tenant_id"
    sql = build_tenant_rls_sql(
        "custom_poc_table",
        tenant_column="tenant_id",
        allowed_tables={"custom_poc_table"},
    )
    assert "ALTER TABLE custom_poc_table ENABLE ROW LEVEL SECURITY;" in sql


# ---------------------------------------------------------------------------
# 2. Tenant Context Validation & Transaction Binding Tests
# ---------------------------------------------------------------------------


def test_validate_tenant_context_accepts_valid_uuid() -> None:
    raw = "87654321-4321-4321-4321-210987654321"
    parsed = validate_tenant_context(raw)
    assert parsed == uuid.UUID(raw)
    assert validate_tenant_context(parsed) == parsed


@pytest.mark.parametrize(
    "invalid_tid",
    [
        None,
        "",
        "   ",
        " 87654321-4321-4321-4321-210987654321",
        "87654321-4321-4321-4321-210987654321 ",
        "not-a-uuid",
        "'; DROP TABLE tenants; --",
        "00000000-0000-0000-0000-000000000000",
        uuid.UUID("00000000-0000-0000-0000-000000000000"),
        "{87654321-4321-4321-4321-210987654321}",
        "urn:uuid:87654321-4321-4321-4321-210987654321",
        12345,
        True,
    ],
)
def test_validate_tenant_context_fails_closed(invalid_tid: object) -> None:
    with pytest.raises(ValueError):
        validate_tenant_context(invalid_tid)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_apply_and_clear_tenant_rls_context_async_session() -> None:
    tid = uuid.UUID("87654321-4321-4321-4321-210987654321")
    mock_session = SimpleNamespace(execute=AsyncMock(return_value=None))

    bound = await apply_tenant_rls_context(mock_session, str(tid))  # type: ignore[arg-type]
    assert bound == tid
    mock_session.execute.assert_awaited_once()

    stmt_arg, params_arg = mock_session.execute.call_args.args
    assert "set_config('app.current_tenant_id', :tid, true)" in str(stmt_arg)
    assert params_arg == {"tid": str(tid)}

    await clear_tenant_rls_context(mock_session)  # type: ignore[arg-type]
    assert mock_session.execute.await_count == 2
    clear_stmt, clear_params = mock_session.execute.call_args.args
    assert "set_config('app.current_tenant_id', '', true)" in str(clear_stmt)
    assert clear_params == {}


@pytest.mark.asyncio
async def test_apply_tenant_rls_context_sync_mock_and_invalid_inputs() -> None:
    tid = uuid.UUID("11111111-2222-3333-4444-555555555555")
    sync_session = SimpleNamespace(execute=MagicMock(return_value=None))

    assert await apply_tenant_rls_context(sync_session, tid) == tid  # type: ignore[arg-type]
    sync_session.execute.assert_called_once()

    with pytest.raises(ValueError):
        await apply_tenant_rls_context(None, tid)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        await apply_tenant_rls_context(sync_session, "invalid-uuid")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 3. Cross-Pillar WebCrypto Contract & Zero-Leak Guard
# ---------------------------------------------------------------------------


def test_selective_webcrypto_contract_and_zero_leak() -> None:
    crypto_dir = REPO_ROOT / "timestamps" / "frontend" / "src" / "security"
    # The module is split by responsibility (contract/primitives/keys/entry);
    # every part carries the same primitive contract and leak guard.
    crypto_modules = sorted(crypto_dir.glob("selectiveWebCrypto*.ts"))
    crypto_test = crypto_dir / "__tests__" / "selectiveWebCrypto.test.ts"
    rls_module = REPO_ROOT / "timestamps" / "backend" / "app" / "core" / "rls_poc.py"
    this_test = Path(__file__).resolve()

    assert crypto_modules, f"Missing selectiveWebCrypto module family in {crypto_dir}"
    for path in (*crypto_modules, crypto_test, rls_module, this_test):
        assert path.is_file(), f"Missing expected S3 file: {path}"
        content = path.read_text(encoding="utf-8")
        rel_path = str(path.relative_to(REPO_ROOT)).replace("\\", "/")
        findings = zl.scan_text(content, path=rel_path, scope="tree")
        assert findings == [], f"Zero-leak findings in {rel_path}: {findings}"

    ts_source = "\n".join(path.read_text(encoding="utf-8") for path in crypto_modules)
    assert "AES-256-GCM" in ts_source
    assert "ECDH" in ts_source
    assert "P-256" in ts_source
    assert "HKDF" in ts_source
    assert "SHA-256" in ts_source
    assert "tenant_admin_recovery" in ts_source
