"""Rollen der Test-DB: Eigner und App-Rolle.

Die App-Rolle bildet nach, was in Produktion laeuft (scripts/harden_db_role.sh
auf dem Server):

  role timestamps_test_app  LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
                           NOREPLICATION BYPASSRLS
  - DML auf den Anwendungstabellen
  - auf audit_log nur SELECT und INSERT, KEIN UPDATE, KEIN DELETE

BypassRLS ist Absicht: die Legacy-Policies erwarten die Session-Settings
app.current_tenant_id / app.current_user_id, die die App nicht setzt. Ohne
den Flag wuerde jeder Audit-INSERT abgelehnt.

Der Schutz des Audit-Logs haengt an den Rechten, nicht an RLS - das ist
produktiv so und wird hier nachgebaut. Der Eigner der Tabellen darf
ausdruecklich (der Unveraenderlichkeitstest manipuliert damit bewusst).

Warum zwei Rollen: der Tabelleneigner hat automatisch alle Rechte, auch
UPDATE auf audit_log. Ein "UPDATE ist blockiert"-Test braucht darum eine
Rolle ohne dieses Recht.
"""
import os
from urllib.parse import urlparse, urlunparse

APP_ROLE = "timestamps_test_app"
APP_ROLE_PASSWORD = "timestamps_test_app"

# Archivtabellen: read-only fuer die App (HGB Par. 257). Die
# Archivfunktionen laufen als SECURITY DEFINER und schreiben darum
# trotzdem - die App selbst darf es nicht.
ARCHIVE_TABLES = (
    "zeiteintrag_archive",
    "antrag_archive",
    "arbeitszeitkonto_archive",
    "archive_metadata",
)


def app_role_url(url: str) -> str:
    """Verbindungs-URL der App-Rolle zur selben Datenbank."""
    parts = urlparse(url.replace("postgresql+asyncpg://", "postgresql://"))
    netloc = f"{APP_ROLE}:{APP_ROLE_PASSWORD}@{parts.hostname or 'localhost'}:{parts.port or 5432}"
    return urlunparse(("postgresql", netloc, parts.path, "", "", ""))


def _owner_of(url: str) -> str:
    parts = urlparse(url.replace("postgresql+asyncpg://", "postgresql://"))
    return parts.username or "postgres"


def ensure_app_role(url: str) -> None:
    """Legt die App-Rolle an und grantet ihr die Rechte der Produktion.

    Idempotent: CREATE ROLE nur, wenn es die Rolle noch nicht gibt, die
    Grants sind selbst wiederholbar.
    """
    import psycopg2

    from scripts.testdb.database import connect, superuser_url

    parts = urlparse(url.replace("postgresql+asyncpg://", "postgresql://"))
    database = (parts.path or "/").lstrip("/")
    owner = _owner_of(url)

    admin = psycopg2.connect(superuser_url(url))
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,))
            if cur.fetchone() is None:
                cur.execute(
                    f'CREATE ROLE "{APP_ROLE}" LOGIN NOSUPERUSER NOCREATEDB '
                    "NOCREATEROLE NOREPLICATION BYPASSRLS PASSWORD %s",
                    (APP_ROLE_PASSWORD,),
                )
                print(f"bootstrap: app-Rolle '{APP_ROLE}' angelegt")
    finally:
        admin.close()

    conn = connect(url)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'GRANT USAGE ON SCHEMA public TO "{APP_ROLE}"')
            cur.execute(
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public '
                f'TO "{APP_ROLE}"'
            )
            cur.execute(
                f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "{APP_ROLE}"'
            )
            cur.execute(
                f'GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO "{APP_ROLE}"'
            )
            # Das Audit-Log ist append-only: kein UPDATE, kein DELETE. Der
            # GRANT oben galt fuer alle Tabellen, das Audit-Log wird wieder
            # zurueckgenommen.
            cur.execute(f'REVOKE UPDATE, DELETE ON audit_log FROM "{APP_ROLE}"')
            # Die Archivtabellen sind read-only (HGB Par. 257). Die
            # Archivfunktionen laufen als SECURITY DEFINER und duerfen
            # darum schreiben - die App selbst nicht.
            for table in ARCHIVE_TABLES:
                cur.execute(
                    f'REVOKE INSERT, UPDATE, DELETE ON "{table}" FROM "{APP_ROLE}"'
                )
            # Neu aufkommende Tabellen (Default Privileges) bekommen dieselben
            # Rechte - sonst waeren sie fuer die App-Rolle unbenutzbar.
            cur.execute(
                f'ALTER DEFAULT PRIVILEGES FOR ROLE "{owner}" IN SCHEMA public '
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO "{APP_ROLE}"'
            )
            cur.execute(
                f'ALTER DEFAULT PRIVILEGES FOR ROLE "{owner}" IN SCHEMA public '
                f'GRANT USAGE, SELECT ON SEQUENCES TO "{APP_ROLE}"'
            )
    finally:
        conn.close()

    print(f"bootstrap: Rechte der App-Rolle '{APP_ROLE}' in '{database}' gesetzt")
