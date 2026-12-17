"""Regression: SQL-function server defaults must render as expressions.

Migrations that render their DDL from the ORM at runtime (e.g. f4a3b2c1d0e5)
inherit whatever the model declares. A plain string like
server_default="uuid_generate_v4()" renders as the string literal
DEFAULT 'uuid_generate_v4()', which PostgreSQL rejects when the table is
created ("invalid input syntax for type uuid") - this failed the first
production run of that migration. Function defaults must use text().
No test had rendered the models' DDL before.
"""
import app.models  # noqa: F401 - registers every table on Base.metadata
from app.db.database import Base
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

_DIALECT = postgresql.dialect()
_QUOTED_FUNCTIONS = ("DEFAULT 'uuid_generate_v4()'", "DEFAULT 'NOW()'", "DEFAULT 'CURRENT_DATE'")


def _tables():
    return sorted(Base.metadata.tables.values(), key=lambda table: table.name)


def test_every_index_renders_its_ddl():
    # create_all (test-db bootstrap, fresh install) renders indexes too: the
    # partial index below once declared its WHERE with the Text TYPE instead of
    # text(), which made every create_all fail with "SQL expression element
    # for DDL constraint expected".
    indexes = [index for table in _tables() for index in sorted(table.indexes, key=lambda i: i.name)]
    ddl = {index.name: str(CreateIndex(index).compile(dialect=_DIALECT)) for index in indexes}
    assert "WHERE ist_haupt" in ddl["uq_kolonne_mitglied_haupt"], ddl["uq_kolonne_mitglied_haupt"]


def test_every_table_renders_without_quoted_function_defaults():
    bad = []
    for table in _tables():
        ddl = str(CreateTable(table).compile(dialect=_DIALECT))
        for needle in _QUOTED_FUNCTIONS:
            if needle in ddl:
                bad.append(f"{table.name}: {needle}")
    assert not bad, "string-literal function default, use text(): " + ", ".join(bad)


def test_gps_consent_ddl_is_the_one_that_failed_in_production():
    ddl = str(CreateTable(Base.metadata.tables["gps_consent"]).compile(dialect=_DIALECT)).lower()
    assert "default uuid_generate_v4()" in ddl
    assert "default now()" in ddl


def test_all_registered_tables_have_been_rendered():
    # 25 ORM tables were registered when this test was written; the database
    # has two more created by hand-written SQL (no model). The floor only
    # guards against an import regression silently emptying the metadata.
    names = [table.name for table in _tables()]
    assert len(names) >= 25, names
    for required in ("gps_consent", "audit_log", "zeiteintrag", "arbeitstag", "mitarbeiter"):
        assert required in names
