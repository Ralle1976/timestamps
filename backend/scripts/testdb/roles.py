"""Rollen der Test-DB: Eigner und App-Rolle.

Die App-Rolle bildet nach, was in Produktion laeuft (scripts/harden_db_role.sh
auf dem Server):

  role timestamps_test_app  LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
                           NOREPLICATION BYPASSRLS
  - DML auf den Anwendungstabellen
  - auf audit_log nur SELECT und INSERT, KEIN UPDATE, KEIN DELETE

BypassRLS ist Absicht, solange DB_RLS_TENANT_BINDING aus ist: die
Legacy-Policies lesen den Mandanten aus request.jwt.claims (ueber auth.*())
bzw. app.current_tenant_id / app.current_user_id, und ohne diese Settings
gibt die Datenbank keine Zeile frei (audit_log, deletion_requests: Fehler
22P02 statt leerem Ergebnis).

Der Schutz des Audit-Logs haengt an den Rechten, nicht an RLS - das ist
produktiv so und wird hier nachgebaut. Der Eigner der Tabellen darf
ausdruecklich (der Unveraenderlichkeitstest manipuliert damit bewusst).

Warum zwei Rollen: der Tabelleneigner hat automatisch alle Rechte, auch
UPDATE auf audit_log. Ein "UPDATE ist blockiert"-Test braucht darum eine
Rolle ohne dieses Recht.

Die dritte Rolle (RLS_ROLE) ist die App-Rolle ohne BYPASSRLS: gleiche
Tabellenrechte, aber die Policies gelten. Sie ist der gemessene Pfad fuer
die Tenant-Isolation (#282) und wird nur in Tests benutzt.
"""
import os
from urllib.parse import urlparse, urlunparse

APP_ROLE = "timestamps_test_app"
APP_ROLE_PASSWORD = "timestamps_test_app"

# App-Rolle ohne BYPASSRLS. BYPASSRLS ist ein Rollenattribut und wird nicht
# vererbt: die Mitgliedschaft in APP_ROLE bringt die Tabellenrechte, nicht
# den Bypass. Ohne SET ROLE zur App-Rolle - das waere der Weg zurueck. Die
# Option WITH SET gibt es ab PostgreSQL 16.
RLS_ROLE = "timestamps_test_rls"
RLS_ROLE_PASSWORD = "timestamps_test_rls"

# Archivtabellen: read-only fuer die App (HGB Par. 257). Die
# Archivfunktionen laufen als SECURITY DEFINER und schreiben darum
# trotzdem - die App selbst darf es nicht.
ARCHIVE_TABLES = (
    "zeiteintrag_archive",
    "antrag_archive",
    "arbeitszeitkonto_archive",
    "archive_metadata",
)


def _role_url(url: str, role: str, password: str) -> str:
    parts = urlparse(url.replace("postgresql+asyncpg://", "postgresql://"))
    netloc = f"{role}:{password}@{parts.hostname or 'localhost'}:{parts.port or 5432}"
    return urlunparse(("postgresql", netloc, parts.path, "", "", ""))


def app_role_url(url: str) -> str:
    """Verbindungs-URL der App-Rolle zur selben Datenbank."""
    return _role_url(url, APP_ROLE, APP_ROLE_PASSWORD)


def rls_role_url(url: str) -> str:
    """Verbindungs-URL der App-Rolle ohne BYPASSRLS zur selben Datenbank."""
    return _role_url(url, RLS_ROLE, RLS_ROLE_PASSWORD)


def _owner_of(url: str) -> str:
    parts = urlparse(url.replace("postgresql+asyncpg://", "postgresql://"))
    return parts.username or "postgres"


def ensure_rls_role(url: str) -> None:
    """Legt die App-Rolle ohne BYPASSRLS an (nach ensure_app_role).

    Die Tabellenrechte erbt sie ueber die Mitgliedschaft in APP_ROLE. Dazu
    braucht sie USAGE auf dem Schema auth: die Policies rufen auth.*() auf,
    und ohne das Usage verweigert PostgreSQL z. B. jedes SELECT auf
    zeiteintrag (42501) - die App-Rolle merkt das nie, weil sie Policies
    wegen BYPASSRLS nicht auswertet.

    Idempotent: CREATE ROLE nur, wenn es die Rolle noch nicht gibt; Kennwort
    und Grants werden bei jedem Aufruf gesetzt.
    """
    import psycopg2

    from scripts.testdb.database import connect, superuser_url

    admin = psycopg2.connect(superuser_url(url))
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (RLS_ROLE,))
            if cur.fetchone() is None:
                cur.execute(
                    f'CREATE ROLE "{RLS_ROLE}" LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB '
                    "NOCREATEROLE NOREPLICATION PASSWORD %s",
                    (RLS_ROLE_PASSWORD,),
                )
                print(f"bootstrap: RLS-Rolle '{RLS_ROLE}' ohne BYPASSRLS angelegt")
            # bei jedem Aufruf, nicht nur beim Anlegen: die Tests melden sich mit
            # RLS_ROLE_PASSWORD an, egal wer die Rolle wann mit welchem Kennwort anlegte
            cur.execute(f'ALTER ROLE "{RLS_ROLE}" WITH LOGIN PASSWORD %s', (RLS_ROLE_PASSWORD,))
            cur.execute(f'GRANT "{APP_ROLE}" TO "{RLS_ROLE}" WITH SET FALSE')
    finally:
        admin.close()

    # Schema-Grants gehen zur Ziel-DB (superuser_url oeffnet "postgres").
    conn = connect(url)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'GRANT USAGE ON SCHEMA auth TO "{RLS_ROLE}"')
    finally:
        conn.close()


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
