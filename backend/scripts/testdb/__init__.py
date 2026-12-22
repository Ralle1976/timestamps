"""Reproduzierbarer Aufbau der Test-Datenbank.

Bausteine:
  - database.py  Verbindung, Rolle/Datenbank anlegen, DB verwerfen
  - schema.py    Basisschema, Alembic-Kette, ORM-Tabellen

Der Einstieg fuer die Kommandozeile ist scripts/bootstrap_test_db.py.
"""
from scripts.testdb.database import (
    DEFAULT_DB_NAME,
    DEFAULT_PASSWORD,
    DEFAULT_ROLE,
    database_exists,
    default_url,
    drop_database,
    ensure_role_and_database,
    role_exists,
)
from scripts.testdb.verify import missing_orm_tables, schema_is_complete
from scripts.testdb.schema import (
    BASE_SQL_STEPS,
    apply_base_sql,
    bootstrap,
    create_missing_orm_tables,
    run_alembic_upgrade,
)

__all__ = [
    "BASE_SQL_STEPS",
    "DEFAULT_DB_NAME",
    "DEFAULT_PASSWORD",
    "DEFAULT_ROLE",
    "apply_base_sql",
    "bootstrap",
    "create_missing_orm_tables",
    "missing_orm_tables",
    "schema_is_complete",
    "database_exists",
    "default_url",
    "drop_database",
    "ensure_role_and_database",
    "role_exists",
    "run_alembic_upgrade",
]
