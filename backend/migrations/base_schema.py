"""Base schema loader for empty PostgreSQL databases during Alembic upgrades.

Historical context: the initial schema (tenants, mitarbeiter, zeiteintrag,
audit_log, ...) was written as SQL files in ``migrations/base_sql/`` before
Alembic was introduced. Previously, only ``scripts/testdb/schema.py`` applied
those files, so ``alembic upgrade head`` on an empty PostgreSQL database failed
at root revision ``8c4f2a91d7b3`` with ``UndefinedTableError``.

This module splits the legacy SQL files into individual statements (asyncpg
disallows multi-command prepared statements) and applies them idempotently when
none of the core tables exist yet. Already-populated databases are left
untouched.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, List

import sqlalchemy as sa

MIGRATIONS_DIR = Path(__file__).resolve().parent

CORE_TABLES = ("tenants", "mitarbeiter", "zeiteintrag", "audit_log")

# Exact proven order matching scripts/testdb/schema.py:
# 003 runs BEFORE 002 because 003 drops/recreates auth.tenant_id() which 002's
# policies depend on. 004 is the rollback and is intentionally excluded.
BASE_SQL_FILES = (
    "base_sql/20250116_001_initial_schema.sql",
    "base_sql/20250119_003_security_fixes_CORRECTED.sql",
    "base_sql/20250116_002_rls_policies.sql",
    "base_sql/20250119_005_gdpr_deletion.sql",
    "base_sql/20250119_006_immutable_audit_log.sql",
    "base_sql/20250119_007_archive_schema.sql",
    "2025_11_23_jugendschutz_tables.sql",
)

# Compatibility shim for legacy RLS helper calls in base_sql/*.sql.
# Self-hosted PostgreSQL uses app-layer JWTs and has no built-in `auth` schema.
AUTH_COMPAT_STATEMENTS = (
    "CREATE SCHEMA IF NOT EXISTS auth",
    """CREATE OR REPLACE FUNCTION auth.uid()
RETURNS UUID AS $$
    SELECT COALESCE(
        NULLIF(current_setting('app.current_user_id', true), ''),
        (NULLIF(current_setting('request.jwt.claims', true), '')::json ->> 'sub')
    )::UUID;
$$ LANGUAGE SQL STABLE""",
    """CREATE OR REPLACE FUNCTION auth.tenant_id()
RETURNS UUID AS $$
    SELECT COALESCE(
        NULLIF(current_setting('app.current_tenant_id', true), ''),
        (NULLIF(current_setting('request.jwt.claims', true), '')::json ->> 'tenant_id')
    )::UUID;
$$ LANGUAGE SQL STABLE""",
    """CREATE OR REPLACE FUNCTION auth.user_id()
RETURNS UUID AS $$
    SELECT auth.uid();
$$ LANGUAGE SQL STABLE""",
)

_ENSURE_LEGACY_ROLES_SQL = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        CREATE ROLE authenticated NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        CREATE ROLE service_role NOLOGIN;
    END IF;
EXCEPTION WHEN insufficient_privilege THEN
    NULL;
END $$;
"""

_DOLLAR_TAG_RE = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)?\$")
_GRANT_LEGACY_ROLE_RE = re.compile(
    r"^\s*GRANT\b.*\bTO\s+(?:authenticated|service_role)\s*;?\s*$",
    re.IGNORECASE | re.DOTALL,
)
_POLICY_TO_AUTHENTICATED_RE = re.compile(
    r"\bTO\s+authenticated\b",
    re.IGNORECASE,
)


def split_sql_statements(sql: str) -> List[str]:
    """Split a PostgreSQL script into single non-empty SQL statements.

    Preserves semicolons inside ``--`` line comments, nested ``/* ... */``
    block comments, single-quoted literals (``'...'``), double-quoted
    identifiers (``"..."``), and dollar-quoted blocks (``$tag$...$tag$``).
    Comment-only fragments are omitted so drivers never receive empty queries.
    """
    statements: List[str] = []
    buf: List[str] = []
    has_code = False
    n = len(sql)
    i = 0

    while i < n:
        ch = sql[i]

        # Line comment: -- ...\n
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            end = sql.find("\n", i + 2)
            if end == -1:
                buf.append(sql[i:])
                i = n
            else:
                buf.append(sql[i : end + 1])
                i = end + 1
            continue

        # Block comment: /* ... */ (supports PostgreSQL nesting)
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            depth = 1
            j = i + 2
            while j < n and depth > 0:
                if sql[j] == "/" and j + 1 < n and sql[j + 1] == "*":
                    depth += 1
                    j += 2
                elif sql[j] == "*" and j + 1 < n and sql[j + 1] == "/":
                    depth -= 1
                    j += 2
                else:
                    j += 1
            buf.append(sql[i:j])
            i = j
            continue

        # Single-quoted literal: '...' (with '' or E'...' backslash escapes)
        if ch == "'":
            has_code = True
            is_escaped = i > 0 and sql[i - 1] in ("e", "E")
            j = i + 1
            while j < n:
                if is_escaped and sql[j] == "\\":
                    j += 2
                    continue
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            buf.append(sql[i:j])
            i = j
            continue

        # Double-quoted identifier: "..."
        if ch == '"':
            has_code = True
            j = i + 1
            while j < n:
                if sql[j] == '"':
                    if j + 1 < n and sql[j + 1] == '"':
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            buf.append(sql[i:j])
            i = j
            continue

        # Dollar-quoted block: $tag$...$tag$
        if ch == "$":
            m = _DOLLAR_TAG_RE.match(sql, i)
            if m:
                has_code = True
                tag = m.group(0)
                close_pos = sql.find(tag, m.end())
                if close_pos == -1:
                    buf.append(sql[i:])
                    i = n
                else:
                    end_pos = close_pos + len(tag)
                    buf.append(sql[i:end_pos])
                    i = end_pos
                continue

        # Top-level statement terminator
        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt and has_code:
                statements.append(stmt)
            buf = []
            has_code = False
            i += 1
            continue

        if not ch.isspace():
            has_code = True
        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail and has_code:
        statements.append(tail)

    return statements


def _existing_core_tables(bind) -> List[str]:
    present: List[str] = []
    for table in CORE_TABLES:
        reg = bind.execute(
            sa.text("SELECT to_regclass(:relname)"),
            {"relname": f"public.{table}"},
        ).scalar()
        if reg is not None:
            present.append(table)
    return present


def _available_roles(bind, names: Iterable[str]) -> set[str]:
    rows = bind.execute(
        sa.text("SELECT rolname FROM pg_roles WHERE rolname = ANY(:names)"),
        {"names": list(names)},
    ).fetchall()
    return {row[0] for row in rows}


def _adapt_statement_for_missing_roles(stmt: str, roles: set[str]) -> str | None:
    """Keep legacy GRANT/POLICY clauses safe if CREATEROLE was unavailable."""
    if {"authenticated", "service_role"} <= roles:
        return stmt
    if _GRANT_LEGACY_ROLE_RE.match(stmt):
        if "authenticated" not in roles and "authenticated" in stmt.lower():
            return None
        if "service_role" not in roles and "service_role" in stmt.lower():
            return None
    if "authenticated" not in roles and _POLICY_TO_AUTHENTICATED_RE.search(stmt):
        return _POLICY_TO_AUTHENTICATED_RE.sub("", stmt)
    return stmt


def ensure_base_schema(bind) -> bool:
    """Apply legacy base_sql schema if core tables do not yet exist.

    Returns ``True`` when the base schema was applied, ``False`` when all core
    tables were already present (e.g., pre-Alembic DB or testdb bootstrap).
    """
    present = _existing_core_tables(bind)
    if len(present) == len(CORE_TABLES):
        return False
    if present:
        missing = [t for t in CORE_TABLES if t not in present]
        raise RuntimeError(
            "Partial base schema detected before root Alembic migration "
            f"(present={present}, missing={missing}). "
            "Cannot safely auto-initialize; inspect the target database."
        )

    # Ensure legacy NOLOGIN roles referenced by 005/jugendschutz SQL exist
    # when the DB user has CREATEROLE; ignore insufficient_privilege on locked-down DBs.
    bind.exec_driver_sql(_ENSURE_LEGACY_ROLES_SQL)
    roles = _available_roles(bind, ("authenticated", "service_role"))

    for stmt in AUTH_COMPAT_STATEMENTS:
        bind.exec_driver_sql(stmt)

    for rel_path in BASE_SQL_FILES:
        sql_path = MIGRATIONS_DIR / rel_path
        if not sql_path.is_file():
            raise FileNotFoundError(f"Base schema SQL file not found: {sql_path}")
        sql_text = sql_path.read_text(encoding="utf-8")
        for stmt in split_sql_statements(sql_text):
            adapted = _adapt_statement_for_missing_roles(stmt, roles)
            if adapted is not None:
                bind.exec_driver_sql(adapted)

    return True
