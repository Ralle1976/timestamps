"""Schema-Aufbau der Test-DB: Basisschema, Alembic-Kette, ORM-Tabellen.

Die Reihenfolge ist nicht frei gewaehlt:
  1. handgeschriebenes Basisschema (SQL von vor Alembic)
  2. Alembic bis head (legt die restlichen Tabellen samt Spalten an)
  3. create_all (nur fuer Tabellen, die weder SQL noch Migration kennt)

Schritt 3 muss nach Alembic laufen: Alembic legt arbeitszeitkalender,
feiertag und gps_consent mit "CREATE TABLE" an - waere die Tabelle schon da,
schlaegt die Migration mit "relation already exists" fehl.
"""
import asyncio
import os
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent

# Das handgeschriebene Basisschema. Abweichung von der Reihenfolge der
# Compliance-Dokumente: 003 laeuft vor 002, nicht danach.
#
# Grund: 003 macht "DROP FUNCTION auth.tenant_id()" und legt die Funktion
# mit Validierung neu an. Die Policies aus 002 haengen aber an genau dieser
# Funktion - mit 002 zuerst schlaegt der DROP an der Abhaengigkeit fehl.
# Vorwaerts laufend gibt es keine Policies, die den DROP blockieren.
#
# 003_security_fixes_CORRECTED.sql ist die produktionsreife Fassung;
# 004 ist nur der Rollback und gehoert nicht in den Aufbau.
BASE_SQL_STEPS = [
    "backend/migrations/base_sql/20250116_001_initial_schema.sql",
    "backend/migrations/base_sql/20250119_003_security_fixes_CORRECTED.sql",
    "backend/migrations/base_sql/20250116_002_rls_policies.sql",
    "backend/migrations/base_sql/20250119_005_gdpr_deletion.sql",
    "backend/migrations/base_sql/20250119_006_immutable_audit_log.sql",
    "backend/migrations/base_sql/20250119_007_archive_schema.sql",
    "backend/migrations/2025_11_23_jugendschutz_tables.sql",
]

# Die Schritte-Tabelle liegt in der Test-DB und macht den Aufbau resumierbar.
STEPS_TABLE = "_bootstrap_steps"

# Shim fuer das Legacy-Schema `auth` - die Basis-SQL-Dateien brauchen es.
AUTH_COMPAT_SQL = Path(__file__).resolve().parent / "auth_compat.sql"

# Nur Platzhalter: config.py verlangt JWT_SECRET, der Wert wird hier nie
# benutzt - die Testsuite setzt ihren eigenen.
_PLACEHOLDER_SECRET = "bootstrap-placeholder-not-a-secret"


def _prepare_env(url: str) -> None:
    """Setzt DATABASE_URL/JWT_SECRET, bevor app.core.config importiert wird."""
    from scripts.testdb.database import app_url

    os.environ["DATABASE_URL"] = app_url(url)
    os.environ.setdefault("JWT_SECRET", _PLACEHOLDER_SECRET)


def _ensure_steps_table(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {STEPS_TABLE} (
                step TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
    conn.commit()


def _applied_steps(conn) -> set:
    with conn.cursor() as cur:
        cur.execute(f"SELECT step FROM {STEPS_TABLE}")
        return {row[0] for row in cur.fetchall()}


def apply_base_sql(url: str) -> None:
    """Spielt das handgeschriebene Basisschema ab (idempotent ueber Schritte)."""
    from scripts.testdb.database import connect

    conn = connect(url)
    conn.autocommit = True
    try:
        _ensure_steps_table(conn)
        done = _applied_steps(conn)

        # Der auth-Shim muss vor den Basis-Dateien laufen: sie definieren
        # Funktionen im Schema `auth`, das es sonst nicht gibt.
        for relative in [str(AUTH_COMPAT_SQL.relative_to(PROJECT_ROOT))] + BASE_SQL_STEPS:
            step = f"sql:{relative}"
            if step in done:
                continue
            path = PROJECT_ROOT / relative
            if not path.exists():
                raise FileNotFoundError(f"Basis-SQL fehlt: {path}")
            with conn.cursor() as cur:
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute(
                    f"INSERT INTO {STEPS_TABLE} (step) VALUES (%s) "
                    "ON CONFLICT DO NOTHING",
                    (step,),
                )
            print(f"bootstrap: {relative} angewendet")
    finally:
        conn.close()


def run_alembic_upgrade(url: str) -> None:
    """Spielt die Alembic-Kette bis head."""
    from alembic import command
    from alembic.config import Config

    _prepare_env(url)

    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    command.upgrade(config, "head")
    print("bootstrap: alembic upgrade head ausgefuehrt")


def create_missing_orm_tables(url: str) -> None:
    """Legt die Tabellen an, die das ORM kennt, aber keine Migration kennt."""
    _prepare_env(url)

    from sqlalchemy.ext.asyncio import create_async_engine

    import app.models  # noqa: F401 — registriert alle Tabellen auf Base.metadata
    from app.db.database import Base, get_database_url

    async def _create() -> None:
        engine = create_async_engine(get_database_url())
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        finally:
            await engine.dispose()

    asyncio.run(_create())
    print("bootstrap: ORM-Tabellen vervollstaendigt")


def bootstrap(url: str, reset: bool = False) -> None:
    """Baut die Test-DB komplett auf (idempotent).

    Drei Faelle:
      - DB fehlt            -> anlegen und komplett aufbauen
      - DB hat den Stand    -> nur die fehlenden Schritte nachziehen
      - DB hat ein fremdes Schema (kein Bootstrap-Stand, aber Tabellen)
                            -> neu aufbauen. Genau der Zustand, an dem die
                               Integrationstests previously gescheitert sind.
                               Das ist nur fuer Test-DBs erlaubt - der Name
                               muss "test" oder "qa" enthalten, sonst bricht
                               das Skript ab.
    """
    from scripts.testdb.database import (
        database_exists,
        drop_database,
        ensure_role_and_database,
        url_parts,
    )
    from scripts.testdb.roles import ensure_app_role, ensure_rls_role

    if reset:
        drop_database(url)
    elif database_exists(url) and not _has_bootstrap_state(url):
        if not _is_test_database(url):
            raise RuntimeError(
                "Die Zieldatenbank hat ein fremdes Schema und ist keine "
                "Test-DB (Name enthaelt weder 'test' noch 'qa'). "
                "Nicht automatisch neu aufbauen - bitte ausdruecklich "
                "--reset verwenden."
            )
        print(
            "bootstrap: vorhandenes Schema ohne Bootstrap-Stand - "
            "Datenbank wird neu aufgebaut"
        )
        drop_database(url)

    ensure_role_and_database(url)
    apply_base_sql(url)
    run_alembic_upgrade(url)
    create_missing_orm_tables(url)
    ensure_app_role(url)
    ensure_rls_role(url)

    parts = url_parts(url)
    print(
        "bootstrap: fertig - "
        f"postgresql://{parts['user']}@{parts['host']}:"
        f"{parts['port']}/{parts['database']}"
    )


def _has_bootstrap_state(url: str) -> bool:
    """True, wenn die DB von diesem Bootstrap gebaut wurde."""
    from scripts.testdb.database import connect

    try:
        conn = connect(url)
    except Exception:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = %s",
                (STEPS_TABLE,),
            )
            return cur.fetchone() is not None
    finally:
        conn.close()


def _is_test_database(url: str) -> bool:
    """Nur Test-DBs duerfen automatisch neu gebaut werden."""
    from scripts.testdb.database import url_parts

    name = url_parts(url)["database"].lower()
    return "test" in name or "qa" in name
