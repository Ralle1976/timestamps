"""PostgreSQL Row-Level Security (RLS) PoC Helpers (ADR-001, Pillar 3).

See ``docs/adr/ADR-001-isolation-architecture.md``.
Provides deterministic, fail-closed PostgreSQL RLS policy DDL generation and
transaction-scoped tenant context binding compatible with SQLAlchemy 2.0
``AsyncSession`` / ``asyncpg`` and the TimeStamps UUID schema.

Design invariants:
1. Fail-closed predicate: ``NULLIF(current_setting('app.current_tenant_id', true), '')::uuid = <tenant_column>``.
   When ``app.current_tenant_id`` is unset or empty, the expression evaluates
   to ``NULL`` (falsy in RLS ``USING`` / ``WITH CHECK``), denying all reads
   and writes. A value that is set but not a UUID never evaluates to a match
   either: the ``::uuid`` cast raises an error (SQLSTATE 22P02) as soon as the
   predicate is evaluated. ``apply_tenant_rls_context`` validates the value
   before binding it, so this only concerns sessions that set the GUC directly.
2. Strict SQL-identifier validation + explicit table/column whitelist so no
   untrusted identifier can ever reach DDL statements.
3. Transaction-local GUC binding via ``set_config('app.current_tenant_id', :tid, true)``
   (semantically equivalent to ``SET LOCAL app.current_tenant_id = '<uuid>'``,
   while supporting bind parameters in ``asyncpg``'s extended query protocol).
"""
from __future__ import annotations

import inspect
import re
from typing import AbstractSet, Optional, Tuple, Union
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

RLS_TENANT_SETTING = "app.current_tenant_id"
RLS_POLICY_PREFIX = "rls_tenant_"
DEFAULT_TENANT_COLUMN = "tenant_id"

# PostgreSQL unquoted lowercase identifier: letter/underscore followed by up to
# 62 lowercase alphanumeric/underscore characters (63 bytes max).
_PG_IDENTIFIER_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

_SQL_RESERVED_KEYWORDS: frozenset[str] = frozenset({
    "all",
    "alter",
    "and",
    "as",
    "asc",
    "between",
    "by",
    "case",
    "check",
    "column",
    "constraint",
    "create",
    "cross",
    "current_user",
    "default",
    "delete",
    "desc",
    "distinct",
    "do",
    "drop",
    "else",
    "end",
    "except",
    "exists",
    "false",
    "for",
    "foreign",
    "from",
    "full",
    "grant",
    "group",
    "having",
    "in",
    "index",
    "inner",
    "insert",
    "intersect",
    "into",
    "is",
    "join",
    "key",
    "left",
    "like",
    "limit",
    "not",
    "null",
    "offset",
    "on",
    "or",
    "order",
    "outer",
    "policy",
    "primary",
    "public",
    "references",
    "revoke",
    "right",
    "select",
    "session_user",
    "set",
    "table",
    "then",
    "to",
    "true",
    "union",
    "unique",
    "update",
    "user",
    "using",
    "values",
    "when",
    "where",
    "with",
})

# Tenant-scoped tables from app/models/*.py that carry a UUID `tenant_id` column.
# Global/join tables without `tenant_id` (`tenants`, `archivierte_exports`,
# `export_protokoll`, `help_wizard_steps`, `plan_eintrag_ressourcen`) are
# intentionally excluded from direct `tenant_id` RLS policies.
TENANT_SCOPED_TABLES: frozenset[str] = frozenset({
    "abwesenheitsarten",
    "antrag",
    "api_tokens",
    "arbeitstag",
    "arbeitsunfaelle",
    "arbeitszeitkalender",
    "arbeitszeitkonto",
    "audit_change_history",
    "audit_log",
    "auftrag_akte_eintraege",
    "auftrag_dokumente",
    "auftrag_leistungen",
    "auftrag_standort",
    "auftraege",
    "aussendienst_buchungen",
    "auto_pause_konflikte",
    "betriebsferien",
    "bmf_aktualitaet_bestaetigung",
    "bmf_pauschalen_version",
    "data_breaches",
    "einsaetze",
    "export_batch_items",
    "export_batches",
    "export_jobs",
    "export_templates",
    "feiertag",
    "gps_consent",
    "help_scenarios",
    "hinweis_quittung",
    "jugendschutz_profil",
    "jugendschutz_restriktion",
    "jugendschutz_verstoss",
    "kiosk_login_sperre",
    "kiosk_zugang",
    "kolonne_mitglied",
    "kolonnen",
    "konto_bewegungen",
    "korrektur_antrag",
    "lohnart_mappings",
    "maschinen",
    "maschinen_zeiteintraege",
    "merkmal_definitionen",
    "merkmal_werte",
    "mitarbeiter",
    "mitarbeiter_historie",
    "mitarbeiter_stundensaetze",
    "mitarbeiter_zeitmodelle",
    "mitarbeiter_zertifikate",
    "monats_retro_deltas",
    "monatsabschluesse",
    "monitor_geraete",
    "nachbearbeitungen",
    "plan_einstellungen",
    "plan_eintraege",
    "plan_qualifikationen",
    "plan_serien",
    "planungs_ansichten",
    "policy_risk_acknowledgements",
    "qualifikation_saetze",
    "qualifikationen",
    "regieberichte",
    "ressource_qualifikationen",
    "ressource_sperrzeiten",
    "ressource_stundensaetze",
    "ressourcen",
    "schicht_definitionen",
    "schicht_gruppen",
    "schicht_zuordnungen",
    "schicht_zyklen",
    "stundenzettel",
    "stundenzettel_pos",
    "tarif_rate_slices",
    "tenant_settings",
    "urlaubskonten",
    "user_mfa_recovery_codes",
    "user_mfa_totp",
    "user_passkeys",
    "verrechnungssaetze",
    "vier_augen_freigaben",
    "web_push_subscriptions",
    "zeiteintrag",
    "zeiteintrag_leistungen",
    "zeitmodelle",
    "zuschlagssaetze",
})

ALLOWED_TENANT_COLUMNS: frozenset[str] = frozenset({DEFAULT_TENANT_COLUMN})


def validate_sql_identifier(
    identifier: str,
    *,
    label: str = "identifier",
    whitelist: Optional[AbstractSet[str]] = None,
) -> str:
    """Validate a PostgreSQL identifier against syntax and optional whitelist.

    Raises:
        ValueError: If the identifier is not a valid safe PostgreSQL identifier
            or is missing from ``whitelist``.
    """
    if not isinstance(identifier, str) or not identifier:
        raise ValueError(f"{label} must be a non-empty string")
    if not _PG_IDENTIFIER_RE.fullmatch(identifier):
        raise ValueError(
            f"Unsafe {label} {identifier!r}: must match {_PG_IDENTIFIER_RE.pattern}"
        )
    if identifier in _SQL_RESERVED_KEYWORDS:
        raise ValueError(f"Unsafe {label} {identifier!r}: reserved SQL keyword")
    if whitelist is not None and identifier not in whitelist:
        raise ValueError(f"{label} {identifier!r} is not in the allowed whitelist")
    return identifier


def build_tenant_rls_statements(
    table_name: str,
    tenant_column: str = DEFAULT_TENANT_COLUMN,
    *,
    force_rls: bool = True,
    allowed_tables: Optional[AbstractSet[str]] = TENANT_SCOPED_TABLES,
    allowed_columns: Optional[AbstractSet[str]] = ALLOWED_TENANT_COLUMNS,
) -> Tuple[str, ...]:
    """Generate individual deterministic RLS DDL statements for a tenant table.

    Returns a tuple of single SQL statements suitable for sequential execution
    under ``asyncpg`` (which disallows multi-command prepared statements).
    """
    safe_table = validate_sql_identifier(
        table_name, label="table_name", whitelist=allowed_tables
    )
    safe_column = validate_sql_identifier(
        tenant_column, label="tenant_column", whitelist=allowed_columns
    )

    policy_name = f"{RLS_POLICY_PREFIX}{safe_table}"
    validate_sql_identifier(policy_name, label="policy_name", whitelist=None)

    predicate = (
        f"NULLIF(current_setting('{RLS_TENANT_SETTING}', true), '')::uuid = {safe_column}"
    )

    statements = [
        f"ALTER TABLE {safe_table} ENABLE ROW LEVEL SECURITY;",
    ]
    if force_rls:
        statements.append(f"ALTER TABLE {safe_table} FORCE ROW LEVEL SECURITY;")
    statements.extend([
        f"DROP POLICY IF EXISTS {policy_name} ON {safe_table};",
        (
            f"CREATE POLICY {policy_name} ON {safe_table} "
            f"FOR ALL USING ({predicate}) WITH CHECK ({predicate});"
        ),
    ])
    return tuple(statements)


def build_tenant_rls_sql(
    table_name: str,
    tenant_column: str = DEFAULT_TENANT_COLUMN,
    *,
    force_rls: bool = True,
    allowed_tables: Optional[AbstractSet[str]] = TENANT_SCOPED_TABLES,
    allowed_columns: Optional[AbstractSet[str]] = ALLOWED_TENANT_COLUMNS,
) -> str:
    """Build deterministic PostgreSQL RLS DDL for a single tenant-scoped table."""
    statements = build_tenant_rls_statements(
        table_name,
        tenant_column=tenant_column,
        force_rls=force_rls,
        allowed_tables=allowed_tables,
        allowed_columns=allowed_columns,
    )
    return "\n".join(statements)


def build_all_tenant_rls_sql(*, force_rls: bool = True) -> str:
    """Build deterministic PostgreSQL RLS DDL for all known tenant-scoped tables."""
    blocks = [
        build_tenant_rls_sql(table_name, force_rls=force_rls)
        for table_name in sorted(TENANT_SCOPED_TABLES)
    ]
    return "\n\n".join(blocks)


def validate_tenant_context(tenant_id: Union[UUID, str]) -> UUID:
    """Validate and normalize a tenant UUID for RLS session binding.

    Rejects ``None``, non-UUID values, malformed strings (whitespace, braces,
    URNs), and the nil UUID (``00000000-0000-0000-0000-000000000000``).
    """
    if isinstance(tenant_id, UUID):
        parsed = tenant_id
    elif isinstance(tenant_id, str):
        if not tenant_id or tenant_id != tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty UUID without surrounding whitespace")
        lowered = tenant_id.lower()
        if lowered.startswith(("urn:", "{")) or lowered.endswith("}"):
            raise ValueError("tenant_id must be a canonical UUID string")
        try:
            parsed = UUID(tenant_id)
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"Invalid tenant_id UUID: {tenant_id!r}") from exc
    else:
        raise ValueError(f"tenant_id must be UUID or str, got {type(tenant_id).__name__}")

    if parsed.int == 0:
        raise ValueError("tenant_id must not be the nil UUID")
    return parsed


async def apply_tenant_rls_context(
    session: AsyncSession,
    tenant_id: Union[UUID, str],
) -> UUID:
    """Bind ``app.current_tenant_id`` transaction-locally on ``session``.

    Uses PostgreSQL's parameterized ``set_config('app.current_tenant_id', :tid, true)``
    (equivalent to ``SET LOCAL app.current_tenant_id = '<uuid>'``) so the setting
    is scoped strictly to the current transaction and works safely with
    ``asyncpg`` bind parameters. Fails closed with ``ValueError`` if ``session``
    or ``tenant_id`` is invalid.
    """
    if session is None or not callable(getattr(session, "execute", None)):
        raise ValueError("Valid SQLAlchemy session with execute() is required")

    validated_tid = validate_tenant_context(tenant_id)
    stmt = text(f"SELECT set_config('{RLS_TENANT_SETTING}', :tid, true)")
    result = session.execute(stmt, {"tid": str(validated_tid)})
    if inspect.isawaitable(result):
        await result
    return validated_tid


async def clear_tenant_rls_context(session: AsyncSession) -> None:
    """Reset ``app.current_tenant_id`` to empty string (fail-closed) in the transaction."""
    if session is None or not callable(getattr(session, "execute", None)):
        raise ValueError("Valid SQLAlchemy session with execute() is required")

    stmt = text(f"SELECT set_config('{RLS_TENANT_SETTING}', '', true)")
    result = session.execute(stmt, {})
    if inspect.isawaitable(result):
        await result
