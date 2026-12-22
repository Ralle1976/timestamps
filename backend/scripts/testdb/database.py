"""Rolle und Datenbank fuer die Testsuite anlegen (idempotent).

Der Aufbau laeuft in drei Stufen, die sich im Namen der Test-DB wiederfinden:
Rolle, Datenbank, Schema. Diese Datei deckt die ersten beiden ab.
"""
import os
from urllib.parse import urlparse, urlunparse

DEFAULT_DB_NAME = "timestamps_test"
DEFAULT_ROLE = "test"
DEFAULT_PASSWORD = "test"


def default_url() -> str:
    """Die lokale Test-DB - der Default fuer die ganze Testsuite."""
    return os.environ.get(
        "TEST_DATABASE_URL",
        f"postgresql://{DEFAULT_ROLE}:{DEFAULT_PASSWORD}"
        f"@localhost:5432/{DEFAULT_DB_NAME}",
    )


def psql_url(url: str) -> str:
    """URL fuer psycopg2 (der asyncpg-Driver steckt nicht in psycopg2)."""
    return url.replace("postgresql+asyncpg://", "postgresql://")


def app_url(url: str) -> str:
    """URL in der Form, wie app.core.config sie liest."""
    return psql_url(url)


def url_parts(url: str) -> dict:
    parts = urlparse(psql_url(url))
    return {
        "host": parts.hostname or "localhost",
        "port": parts.port or 5432,
        "user": parts.username or "postgres",
        "password": parts.password or "",
        "database": (parts.path or "/postgres").lstrip("/"),
    }


def superuser_url(url: str) -> str:
    """Verbindung als Superuser - CREATE ROLE/DATABASE braucht ihn."""
    admin = os.environ.get("PG_SUPERUSER", "postgres")
    password = os.environ.get("PG_SUPERUSER_PASSWORD", "postgres")
    parts = url_parts(url)
    netloc = f"{admin}:{password}@{parts['host']}:{parts['port']}"
    return urlunparse(("postgresql", netloc, "/postgres", "", "", ""))


def connect(url: str):
    """psycopg2-Verbindung zur Ziel-DB."""
    import psycopg2

    return psycopg2.connect(psql_url(url))


def ensure_role_and_database(url: str) -> bool:
    """Legt Rolle und Datenbank an, falls sie fehlen.

    Returns True, wenn die Datenbank neu angelegt wurde.
    """
    import psycopg2

    parts = url_parts(url)
    database = parts["database"]
    role = parts["user"]

    admin = None
    try:
        admin = connect(superuser_url(url))
        admin.autocommit = True
    except psycopg2.OperationalError:
        # Kein Superuser-Zugang: die DB muss dann schon existieren.
        pass

    created = False
    try:
        if admin is None:
            return False

        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
            if cur.fetchone() is None:
                cur.execute(
                    f'CREATE ROLE "{role}" LOGIN PASSWORD %s CREATEDB',
                    (parts["password"] or role,),
                )
                print(f"bootstrap: role '{role}' angelegt")

            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{database}" OWNER "{role}"')
                print(f"bootstrap: database '{database}' angelegt")
                created = True
            else:
                cur.execute(f'ALTER DATABASE "{database}" OWNER TO "{role}"')

            # Die Basis-SQL-Datei 005_gdpr_deletion.sql grantet Rechte an diese
            # Legacy-NOLOGIN-Rollen. Die selbst gehostete App nutzt sie nicht,
            # aber ohne sie schlaegt das GRANT beim Bootstrap fehl.
            for legacy_role in ("authenticated", "service_role"):
                cur.execute(
                    "SELECT 1 FROM pg_roles WHERE rolname = %s", (legacy_role,)
                )
                if cur.fetchone() is None:
                    cur.execute(f'CREATE ROLE "{legacy_role}" NOLOGIN')
    finally:
        if admin is not None:
            admin.close()

    return created


def drop_database(url: str) -> None:
    """Wirft die Test-DB weg (fuer --reset)."""
    parts = url_parts(url)
    database = parts["database"]
    admin = connect(superuser_url(url))
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (database,),
            )
            cur.execute(f'DROP DATABASE IF EXISTS "{database}"')
            print(f"bootstrap: database '{database}' verworfen")
    finally:
        admin.close()


def database_exists(url: str) -> bool:
    """True, wenn die Ziel-DB erreichbar ist."""
    import psycopg2

    try:
        conn = connect(url)
    except psycopg2.OperationalError:
        return False
    conn.close()
    return True


def role_exists(url: str, role: str) -> bool:
    """True, wenn die Rolle im Cluster existiert (mit den Rechten der Ziel-DB gelesen)."""
    conn = connect(url)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
            return cur.fetchone() is not None
    finally:
        conn.close()
