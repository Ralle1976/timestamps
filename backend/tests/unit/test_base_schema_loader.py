"""Unit tests for migrations.base_schema and scripts.seed_admin CLI."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from migrations.base_schema import (
    AUTH_COMPAT_STATEMENTS,
    BASE_SQL_FILES,
    CORE_TABLES,
    MIGRATIONS_DIR,
    _adapt_statement_for_missing_roles,
    ensure_base_schema,
    split_sql_statements,
)
from scripts.seed_admin import _parse_args, _split_name


class TestSqlSplitter:
    def test_splits_simple_statements_and_ignores_comment_only_chunks(self):
        sql = """
        -- header comment
        CREATE TABLE a (id INT);
        /* block ; comment */
        CREATE TABLE b (name TEXT DEFAULT ';');
        -- trailing comment only
        """
        stmts = split_sql_statements(sql)
        assert stmts == [
            "-- header comment\n        CREATE TABLE a (id INT)",
            "/* block ; comment */\n        CREATE TABLE b (name TEXT DEFAULT ';')",
        ]

    def test_preserves_dollar_quoted_plpgsql_blocks_and_nested_comments(self):
        sql = """
        /* outer /* inner ; */ still comment */
        CREATE FUNCTION f() RETURNS void AS $$
        BEGIN
            PERFORM 1;
            RAISE NOTICE 'it''s ok; really';
        END;
        $$ LANGUAGE plpgsql;
        CREATE FUNCTION g() RETURNS text AS $body$
        BEGIN
            RETURN 'a;b';
        END;
        $body$ LANGUAGE plpgsql;
        """
        stmts = split_sql_statements(sql)
        assert len(stmts) == 2
        assert "PERFORM 1;" in stmts[0]
        assert "$body$" in stmts[1]

    def test_all_base_sql_files_exist_and_split_cleanly(self):
        assert len(AUTH_COMPAT_STATEMENTS) >= 4
        for rel_path in BASE_SQL_FILES:
            path = MIGRATIONS_DIR / rel_path
            assert path.is_file(), f"Missing base SQL file: {path}"
            stmts = split_sql_statements(path.read_text(encoding="utf-8"))
            assert len(stmts) > 0


class TestEnsureBaseSchema:
    def test_skips_when_all_core_tables_already_exist(self):
        bind = MagicMock()
        bind.execute.return_value.scalar.return_value = "public.zeiteintrag"

        applied = ensure_base_schema(bind)

        assert applied is False
        bind.exec_driver_sql.assert_not_called()

    def test_raises_on_partial_base_schema(self):
        bind = MagicMock()
        # First core table exists, remaining do not
        bind.execute.return_value.scalar.side_effect = ["tenants", None, None, None]

        with pytest.raises(RuntimeError, match="Partial base schema"):
            ensure_base_schema(bind)

    def test_applies_auth_compat_and_base_sql_when_db_empty(self):
        bind = MagicMock()
        bind.execute.return_value.scalar.return_value = None
        bind.execute.return_value.fetchall.return_value = [
            ("authenticated",),
            ("service_role",),
        ]

        applied = ensure_base_schema(bind)

        assert applied is True
        assert bind.execute.call_count == len(CORE_TABLES) + 1
        assert bind.exec_driver_sql.call_count > len(AUTH_COMPAT_STATEMENTS) + len(BASE_SQL_FILES)

    def test_missing_legacy_roles_adaptation(self):
        grant_stmt = "GRANT SELECT, INSERT ON deletion_requests TO authenticated"
        assert _adapt_statement_for_missing_roles(grant_stmt, set()) is None
        assert _adapt_statement_for_missing_roles(grant_stmt, {"authenticated", "service_role"}) == grant_stmt

        policy_stmt = "CREATE POLICY p ON t FOR ALL TO authenticated USING (true)"
        adapted = _adapt_statement_for_missing_roles(policy_stmt, set())
        assert adapted == "CREATE POLICY p ON t FOR ALL  USING (true)"


class TestSeedAdminCli:
    def test_parse_args_defaults_and_overrides(self):
        args_pos = _parse_args(["secret-123"])
        assert args_pos.password_pos == "secret-123"
        assert args_pos.email == "admin@demo.local"
        assert args_pos.tenant_slug == "demo"

        args_flags = _parse_args(
            [
                "--password",
                "secret-456",
                "--email",
                "admin@ihre-firma.de",
                "--tenant-slug",
                "meine-firma",
                "--tenant-name",
                "Meine Firma GmbH",
                "--name",
                "Max Mustermann",
            ]
        )
        assert args_flags.password == "secret-456"
        assert args_flags.email == "admin@ihre-firma.de"
        assert args_flags.tenant_slug == "meine-firma"
        assert args_flags.tenant_name == "Meine Firma GmbH"
        assert args_flags.name == "Max Mustermann"

    def test_split_name(self):
        assert _split_name("Max Mustermann") == ("Max", "Mustermann")
        assert _split_name("Admin") == ("Admin", None)
        assert _split_name("  ") == ("Admin", None)

    @pytest.mark.parametrize("passwort", ["nurbuchstaben", "12345678", "12 34 56 78"])
    def test_main_refuses_weak_passwords(self, monkeypatch, passwort):
        """The rule of the API routes holds for both scripts, before a database opens."""
        from scripts import e2e_user, seed_admin

        def nicht_bis_hierher(koroutine):
            koroutine.close()
            raise AssertionError("a refused password reached the database call")

        for skript in (seed_admin, e2e_user):
            monkeypatch.setattr(skript, "asyncio", SimpleNamespace(run=nicht_bis_hierher))
        monkeypatch.setenv("E2E_USER_PASSWORD", passwort)
        monkeypatch.setattr(sys, "argv", ["e2e_user.py", "create"])

        with pytest.raises(SystemExit, match="Buchstaben und Zahlen"):
            seed_admin.main([passwort])
        with pytest.raises(SystemExit, match="Buchstaben und Zahlen"):
            e2e_user.main()

    def test_main_accepts_valid_password(self, monkeypatch):
        from scripts import e2e_user, seed_admin

        erreicht = []

        def bis_hierher(koroutine):
            koroutine.close()
            erreicht.append(True)

        for skript in (seed_admin, e2e_user):
            monkeypatch.setattr(skript, "asyncio", SimpleNamespace(run=bis_hierher))
        monkeypatch.setenv("E2E_USER_PASSWORD", "StrongTestPass123!")
        monkeypatch.setattr(sys, "argv", ["e2e_user.py", "create"])

        seed_admin.main(["StrongTestPass123!"])
        e2e_user.main()
        assert erreicht == [True, True]
