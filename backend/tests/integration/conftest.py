"""Fixtures der Integrationstests: echte Postgres-DB, pro Test sauber.

Warum es die gibt
-----------------
Die Modelle sprechen PostgreSQL (JSONB, INET, UUID, generierte Spalten), und
die App holt die Identitaet aus der Datenbank: get_current_user nimmt das
JWT-sub, sucht die mitarbeiter-Zeile ueber auth_user_id und liest die Rolle
von dort. Ein Token allein reicht also nicht - ohne Mandanten- und
Mitarbeiterzeilen in der DB antwortet die API mit 401 statt mit dem
erwarteten Ergebnis.

Dieses Conftest liefert beides:
  - eine DB, die ohne Handarbeit bereitsteht (scripts/bootstrap_test_db.py)
  - Mandant, Normal-User, Admin und Zweit-User als echte Zeilen
  - einen Client, der den Lebenszyklus der App lauft - sonst ist die
    DB-Verbindung der App nie initialisiert ("Database not initialized")
  - ein Aufraeumen zwischen den Tests, damit sie sich keine Daten
    vorschieben

Die DB-Hilfen stehen in db_support.py.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
import jwt

from app.core.config import settings
from app.main import app
from tests.integration.db_support import (
    ADMIN_ID,
    connect,
    connect_asyncpg,
    database_url,
    seed_identities,
    truncate,
    work_tables,
)


@pytest.fixture(scope="session", autouse=True)
def _test_database():
    """Sorgt fuer eine bereite Test-DB - sonst laeuft der Test nicht.

    Ohne erreichbare DB werden die Integrationstests ehrlich uebersprungen
    (kein False-Green), mit klarer Begruendung im Report. Eine halb
    gebaute DB wird neu aufgebaut - das ist genau der Zustand, an dem
    die Integrationstests vorher gescheitert sind.
    """
    from scripts.testdb import bootstrap, database_exists, schema_is_complete

    url = database_url()
    if not database_exists(url) or not schema_is_complete(url):
        try:
            bootstrap(url)
        except Exception as exc:  # pragma: no cover - nur bei kaputter DB
            pytest.skip(
                f"Test-DB nicht bereit und nicht aufbaubar: {exc}",
                allow_module_level=False,
            )
    if not schema_is_complete(url):
        pytest.skip(
            f"Test-DB unvollstaendig: {url} "
            "(Aufbau: python scripts/bootstrap_test_db.py --reset)",
            allow_module_level=False,
        )


@pytest.fixture(scope="session")
def rls_role(_test_database):
    """Stellt die App-Rolle ohne BYPASSRLS bereit - nur fuer Tests, die sie anfordern.

    Eine DB, die vor der RLS-Rolle aufgebaut wurde, hat jede Tabelle - nur
    die Rolle nicht (bootstrap() legt sie an, laeuft hier aber nicht mehr).
    Ist sie nicht anlegbar, scheitern allein die Tests mit diesem Grund.
    """
    from scripts.testdb import role_exists
    from scripts.testdb.roles import RLS_ROLE, ensure_rls_role

    url = database_url()
    if not role_exists(url, RLS_ROLE):
        try:
            ensure_rls_role(url)
        except Exception as exc:
            pytest.fail(f"Test-DB ohne RLS-Rolle '{RLS_ROLE}', nicht anlegbar: {exc}", pytrace=False)


@pytest.fixture(autouse=True)
def _clean_db(_test_database):
    """Setzt die DB vor jedem Test auf den Ausgangszustand zurueck.

    Ohne das schieben sich die Tests gegenseitig ihre Zeilen zu - ein
    Test, der "genau einen Antrag" erwartet, sieht sonst die Antraege
    des Tests davor.

    TRUNCATE ... CASCADE leert auch die Tabellen, die ueber Fremdschluessel
    an den geleerten haengen - also auch tenants und mitarbeiter. Deshalb
    werden die Identitaeten danach wieder angelegt.
    """
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            tables = work_tables(cur)
            if tables:
                truncate(cur, tables)
            seed_identities(cur)
    finally:
        conn.close()


@pytest.fixture
async def db_connection():
    """asyncpg-Verbindung mit den Rechten der App.

    Die Audit-Tests schreiben im Roh-SQL-Dialekt von Postgres ($1,
    fetchval, fetchrow) - da passt asyncpg direkt.

    Die Verbindung laeuft als App-Rolle (BYPASSRLS, auf audit_log nur
    SELECT und INSERT). Genau so laeuft die App in Produktion, und genau
    daran haengt der append-only-Schutz des Audit-Logs: der Eigner der
    Tabelle darf sonst alles, auch UPDATE.
    """
    from scripts.testdb.roles import app_role_url

    conn = await connect_asyncpg(app_role_url(database_url()))
    try:
        yield conn
    finally:
        await conn.close()


@pytest.fixture
async def owner_db_connection():
    """asyncpg-Verbindung als Eigner der Tabellen.

    Nur fuer Tests, die es brauchen: RLS abschalten, DDL machen oder
    bewusst manipulieren - der Eigner darf das, die App-Rolle nicht.
    """
    conn = await connect_asyncpg(
        database_url().replace("postgresql+asyncpg://", "postgresql://")
    )
    try:
        yield conn
    finally:
        await conn.close()


@pytest.fixture
async def app_db_ready():
    """Initialisiert die DB-Engine der App im Loop des Tests.

    Der Audit-Monitoring-Service holt seine Session aus der globalen
    Session-Factory der App - ohne initialisierte Engine gibt es
    "Database not initialized". Die Engine muss im selben Loop laufen wie
    der Test, sonst haengt der Future am falschen Loop.
    """
    from app.db.database import close_db, init_db

    await init_db()
    try:
        yield
    finally:
        await close_db()


@pytest.fixture
def client():
    """TestClient, der den Lebenszyklus der App lauft.

    Nur mit Lebenszyklus initialisiert die App ihre DB-Verbindung
    (init_db beim Start). Ohne das schlagen alle Endpunkte mit
    "Database not initialized" fehl.

    client=("127.0.0.1", 50000): der Default-Host des TestClients ist
    "testclient" - das ist keine IP und damit fuer die INET-Spalte
    ip_adresse im Audit-Log unbrauchbar.
    """
    with TestClient(app, client=("127.0.0.1", 50000)) as test_client:
        yield test_client


@pytest.fixture
def admin_user_id() -> uuid.UUID:
    """Kennung des Admin-Mitarbeiters (eigene, nicht die des Root-Fixtures)."""
    return ADMIN_ID


@pytest.fixture
def admin_token(admin_user_id: uuid.UUID, test_tenant_id: uuid.UUID) -> str:
    """Admin-Token mit eigener Kennung.

    Das Root-Conftest nutzt fuer valid_token und admin_token dieselbe sub.
    Die Rolle kommt aber aus der DB, nicht aus dem Token - fuer die
    Integrationstests braucht es darum zwei verschiedene Mitarbeiter:
    einer ohne Adminrechte, einer mit.
    """
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(admin_user_id),
            "tenant_id": str(test_tenant_id),
            "email": "test.admin@testbetrieb.de",
            "role": "authenticated",
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
