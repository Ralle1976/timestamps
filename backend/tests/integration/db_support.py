"""DB-Hilfen der Integrationstests: Verbindung, Leeren, Identitaeten.

Ausgelagert aus dem Conftest, damit dort nur die Fixtures stehen. Die
Aufteilung nach Verantwortung:

  db_support.py  Verbindungen, Tabellenrueckgang, Identitaeten
  conftest.py    die Fixtures darueber

Die Identitaeten sind fest, weil die Tokens der Tests feste Kennungen
tragen: get_current_user loest das JWT-sub ueber auth_user_id auf eine
mitarbeiter-Zeile auf und liest die Rolle von dort.
"""
import json
import os
import time
import uuid

import psycopg2

# Feste Kennungen. Das Root-Conftest baut die Tokens aus test_user_id,
# test_tenant_id und other_user_id - die DB-Zeilen muessen dazu passen.
TENANT_ID = uuid.UUID("87654321-4321-4321-4321-210987654321")
OTHER_TENANT_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
USER_ID = uuid.UUID("12345678-1234-1234-1234-123456789012")
ADMIN_ID = uuid.UUID("12345678-1234-1234-1234-123456789013")
OTHER_USER_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")

# Diese Tabellen bleiben stehen: der Migrationsstand und die Schritte des
# Bootstraps. Alles andere wird zwischen den Tests geleert und die
# Identitaeten danach neu angelegt.
KEEP_TABLES = {"alembic_version", "_bootstrap_steps"}


def database_url() -> str:
    """Die konfigurierte Test-DB."""
    return os.environ["DATABASE_URL"]


def connect():
    """Synchroner Connect zur Test-DB.

    Bewusst psycopg2 statt asyncpg: die Treffer duerfen nicht an einem
    Event-Loop haengen, sonst landen sie im falschen Loop des TestClients.
    """
    return psycopg2.connect(database_url().replace("postgresql+asyncpg://", "postgresql://"))


async def connect_asyncpg(url: str):
    """asyncpg-Verbindung mit Codec fuer jsonb.

    Ohne den Codec schickt asyncpg Python-Objekte als Text - die Spalte
    neuer_wert ist aber jsonb und lehnt das ab.
    """
    import asyncpg

    conn = await asyncpg.connect(url)
    await conn.set_type_codec(
        "jsonb",
        encoder=json.dumps,
        decoder=json.loads,
        schema="pg_catalog",
    )
    return conn


def work_tables(cur) -> list:
    """Alle Tabellen der Test-DB ausser den Stammdaten der Tests.

    Die Reihenfolge ist die fuer das TRUNCATE: Kinder vor Eltern. Sonst
    haelt das TRUNCATE die Sperre auf einer Elterntabelle und wartet
    auf ein Kind, waehrend die App genau andersherum sperrt (INSERT mit
    Fremdschluessel) - das ist ein Deadlock.
    """
    cur.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
    )
    tables = [row[0] for row in cur.fetchall() if row[0] not in KEEP_TABLES]
    return _children_first(cur, tables)


def _children_first(cur, tables: list) -> list:
    """Sortiert die Tabellen so, dass Kinder vor ihren Eltern kommen."""
    cur.execute(
        """
        SELECT child.relname, parent.relname
        FROM pg_constraint con
        JOIN pg_class child ON child.oid = con.conrelid
        JOIN pg_class parent ON parent.oid = con.confrelid
        JOIN pg_namespace n ON n.oid = child.relnamespace
        WHERE con.contype = 'f' AND n.nspname = 'public'
        """
    )
    parents = {table: set() for table in tables}
    for child, parent in cur.fetchall():
        if child in parents and parent in parents and child != parent:
            parents[child].add(parent)

    ordered = []
    remaining = list(tables)
    while remaining:
        # Ein Tisch ist dran, wenn kein Elterntisch mehr offen ist.
        ready = [t for t in remaining if not parents[t] & set(remaining)]
        if not ready:
            # Zyklus in den Fremdschluesseln - der Rest kommt in
            # alphabetischer Reihenfolge, das reicht fuer den Test.
            ready = [min(remaining)]
        ordered.extend(ready)
        remaining = [t for t in remaining if t not in ready]
    return ordered


def truncate(cur, tables: list) -> None:
    """Leert die Arbeitstabellen; ein Deadlock wird wiederholt."""
    statement = (
        "TRUNCATE TABLE "
        + ", ".join(f'"{table}"' for table in tables)
        + " RESTART IDENTITY CASCADE"
    )
    for attempt in range(3):
        try:
            cur.execute("SET lock_timeout = '15s'")
            cur.execute(statement)
            return
        except (psycopg2.errors.DeadlockDetected, psycopg2.errors.LockNotAvailable):
            if attempt == 2:
                raise
            time.sleep(0.5)


def seed_identities(cur) -> None:
    """Legt Mandant und Mitarbeiter an, die die Tokens der Tests aufloesen.

    Idempotent: ON CONFLICT DO UPDATE statt INSERT - der Lauf muss auch
    nach einem Abbruch sauber weitergehen.
    """
    cur.execute(
        """
        INSERT INTO tenants (id, name, slug, is_active)
        VALUES (%s, 'Testbetrieb', 'testbetrieb', true)
        ON CONFLICT (id) DO UPDATE SET is_active = true
        """,
        (str(TENANT_ID),),
    )
    cur.execute(
        """
        INSERT INTO tenants (id, name, slug, is_active)
        VALUES (%s, 'Fremdbetrieb', 'fremdbetrieb', true)
        ON CONFLICT (id) DO UPDATE SET is_active = true
        """,
        (str(OTHER_TENANT_ID),),
    )
    # erfasst_eigene_zeit follows the role (check_admin_readonly_kein_stempel):
    # field roles stamp their own time, the admin account never does.
    for user_id, email, rolle in (
        (USER_ID, "test.user@testbetrieb.de", "mitarbeiter"),
        (ADMIN_ID, "test.admin@testbetrieb.de", "admin"),
        (OTHER_USER_ID, "test.other@testbetrieb.de", "mitarbeiter"),
    ):
        cur.execute(
            """
            INSERT INTO mitarbeiter
                (id, tenant_id, auth_user_id, email, name, rolle,
                 erfasst_eigene_zeit, is_active)
            VALUES (%s, %s, %s, %s, 'Testperson', %s, %s, true)
            ON CONFLICT (id) DO UPDATE
                SET auth_user_id = EXCLUDED.auth_user_id,
                    rolle = EXCLUDED.rolle,
                    erfasst_eigene_zeit = EXCLUDED.erfasst_eigene_zeit,
                    is_active = true
            """,
            (str(user_id), str(TENANT_ID), str(user_id), email, rolle,
             rolle != "admin"),
        )
