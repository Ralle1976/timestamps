"""Migrations with a statement list must really contain single statements.

asyncpg refuses several commands in one prepared statement: adjacent
string literals without the separating comma merge into one entry, the
upgrade fails on PostgreSQL while the chain guard stays green (found on
the real database with 9a7c3e1f5b2d).
"""
import importlib.util
import re
from pathlib import Path

import pytest

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
# DO $$ ... END $$; is one statement although it contains semicolons
_DOLLAR_BLOCK = re.compile(r"\$([A-Za-z_]*)\$.*?\$\1\$", re.S)
# DEFAULT ';' is a literal, not the end of the statement
_ZEICHENKETTE = re.compile(r"'(?:[^']|'')*'")


def mehrfach_statements(statements):
    """Entries that hold more than the one statement they are meant to."""
    falsch = []
    for statement in statements:
        sql = _ZEICHENKETTE.sub("", _DOLLAR_BLOCK.sub("", statement))
        if sql.count(";") > 1 or (";" in sql and not sql.rstrip().endswith(";")):
            falsch.append(statement)
    return falsch


def migrations_dateien():
    return [
        path for path in sorted(VERSIONS.glob("*.py"))
        if "STATEMENTS = [" in path.read_text(encoding="utf-8")
    ]


def statement_listen(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return [
        (name, wert) for name, wert in vars(modul).items()
        if name.endswith("STATEMENTS") and isinstance(wert, list)
    ]


def test_erkennt_verkettetes_statement():
    # the original bug: two literals without the comma in between
    assert mehrfach_statements(["CREATE TABLE a (id INT); CREATE INDEX b ON a (id);"])
    assert mehrfach_statements(["DROP TABLE a; DROP TABLE b"])
    assert not mehrfach_statements(["CREATE TABLE a (id INT);"])
    assert not mehrfach_statements(["DO $$ BEGIN IF x THEN y; END IF; END $$;"])
    assert not mehrfach_statements(["CREATE TABLE a (t TEXT DEFAULT ';', u TEXT DEFAULT 'it''s');"])


def test_ms9_migration_wird_geprueft():
    assert any("9a7c3e1f5b2d" in path.name for path in migrations_dateien())


@pytest.mark.parametrize("path", migrations_dateien(), ids=lambda path: path.name)
def test_eine_liste_mit_einzelstatements(path):
    listen = statement_listen(path)
    assert listen, path.name
    for name, statements in listen:
        assert statements
        assert not mehrfach_statements(statements), (name, mehrfach_statements(statements))
