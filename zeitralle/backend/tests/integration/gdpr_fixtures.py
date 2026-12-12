"""
Gemeinsame Fixtures der DSGVO-Loeschungstests (Art. 17 DSGVO).

Warum es die gibt
-----------------
Die Loeschung wird auf der Service-Ebene getestet, nicht ueber HTTP: die
Endpunkte aus docs/compliance/GDPR_DELETION_PROCESS.md sind in der App nicht
registriert (app/routers/gdpr.py hat nur die Export-Endpunkte). Was existiert,
ist app/services/gdpr_deletion.py auf der Tabelle deletion_requests, die
Schemas in app/models/gdpr_schemas.py und die Rollenregel in
app/core/auth.py::require_admin.

Die Fixtures stehen in dieser Datei, weil drei Testdateien sie brauchen
(test_gdpr_deletion.py, test_gdpr_deletion_requests.py,
test_gdpr_pseudonymization.py) - pytest importiert sie ueber
"from tests.integration.gdpr_fixtures import ...".

Die Identitaet kommt aus der Datenbank, nicht aus dem Token: die Tokens
zeigen auf die gefixten Kennungen, die der Integration-Conftest in die
Test-DB seedet (TENANT_ID / USER_ID / ADMIN_ID / OTHER_USER_ID).
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.auth import AuthError, AuthService
from app.core.config import settings
from app.core.identity import resolve_mitarbeiter
from app.db.database import get_database_url
from app.services.gdpr_deletion import GDPRDeletionService

# Kennung des Kolonnenfuehrers: die Rolle 'kolonnenführer' gibt es in der
# DB nicht als Seed, der Test legt die Zeile deshalb selbst an (Spalte
# rolle erlaubt 'admin', 'kolonnenführer', 'mitarbeiter').
KOLONNENFUERER_ID = uuid.UUID("12345678-1234-1234-1234-123456789014")


# =============================================================================
# TOKEN-HILFEN
# =============================================================================


def _payload(sub, tenant_id, email="test.user@zeitralle.local") -> dict:
    """JWT-Payload mit int-Timestamps (exp/iat als Epoch-Sekunden)."""
    now = datetime.now(timezone.utc)
    return {
        "sub": str(sub),
        "tenant_id": str(tenant_id),
        "email": email,
        "rolle": "mitarbeiter",  # Rollenclaims werden nicht ausgewertet
        "aud": "authenticated",
        "exp": int((now + timedelta(hours=1)).timestamp()),
        "iat": int(now.timestamp()),
    }


def _encode(payload: dict) -> str:
    """JWT mit dem Secret der App signieren."""
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


# =============================================================================
# TOKEN-FIXTURES
# =============================================================================


@pytest.fixture
def user_token(test_user_id, test_tenant_id):
    """Token der Test-Identitaet mit Rolle 'mitarbeiter' (aus der DB)."""
    payload = _payload(test_user_id, test_tenant_id, "test.user@zeitralle.local")
    return _encode(payload), payload


@pytest.fixture
def admin_token(admin_user_id, test_tenant_id):
    """Token der Admin-Identitaet mit Rolle 'admin' (aus der DB).

    Die Rolle kommt aus der mitarbeiter-Zeile, nicht aus dem Token - deshalb
    zeigt der Token auf die eigene Admin-Kennung und nicht auf die des
    Normal-Users.
    """
    payload = _payload(admin_user_id, test_tenant_id, "test.admin@zeitralle.local")
    return _encode(payload), payload


@pytest.fixture
async def kolonnenfuehrer_token(db, test_tenant_id):
    """Token einer Identitaet mit Rolle 'kolonnenführer' (Zeile wird angelegt).

    'kolonnenführer' ist Vorarbeiter ohne Admin-Rechte (nicht in ADMIN_ROLES).
    """
    await db.execute(
        text(
            """
            INSERT INTO mitarbeiter
                (id, tenant_id, auth_user_id, email, name, rolle, is_active)
            VALUES (:id, :tenant_id, :id, 'test.kolonnenfuehrer@zeitralle.local',
                    'Testperson', 'kolonnenführer', true)
            ON CONFLICT (id) DO UPDATE
                SET rolle = EXCLUDED.rolle, is_active = true
            """
        ),
        {"id": str(KOLONNENFUERER_ID), "tenant_id": str(test_tenant_id)},
    )
    await db.commit()

    payload = _payload(
        KOLONNENFUERER_ID, test_tenant_id, "test.kolonnenfuehrer@zeitralle.local"
    )
    return _encode(payload), payload


# =============================================================================
# DB-FIXTURES
# =============================================================================


@pytest.fixture
async def db(test_user_id, test_tenant_id, other_user_id, admin_user_id):
    """Eigene AsyncSession auf der Test-DB.

    Bewusst nicht die Session-Factory der App: deren Engine laeuft im
    Event-Loop des TestClients, pytest-asyncio nutzt einen eigenen Loop.
    NullPool verhindert, dass Verbindungen ueber Tests hinweg haengen.

    AUTOCOMMIT: die Session haelt sonst bis zum Testende eine offene
    Transaktion (und damit Locks) - das blockiert das TRUNCATE einer
    parallel laufenden Testsession auf derselben DB.
    """
    engine = create_async_engine(
        get_database_url(),
        poolclass=NullPool,
        hide_parameters=True,
        isolation_level="AUTOCOMMIT",
    )
    factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with factory() as session:
        try:
            await _ensure_identities(
                session,
                tenant_id=test_tenant_id,
                users=(
                    (test_user_id, "test.user@zeitralle.local", "mitarbeiter"),
                    (admin_user_id, "test.admin@zeitralle.local", "admin"),
                    (other_user_id, "test.other@zeitralle.local", "mitarbeiter"),
                ),
            )
            yield session
        finally:
            # Rollback vor dem Schliessen: eine offene Transaktion haelt
            # Locks auf den Tabellen und wuerde das TRUNCATE des Conftests
            # blockieren.
            await session.rollback()
    await engine.dispose()


async def _ensure_identities(session, tenant_id, users) -> None:
    """Mandant und Mitarbeiter sicherstellen (idempotent).

    Das Conftest seedet die Identitaeten vor jedem Test. Eine parallel
    laufende Testsession auf derselben DB kann sie aber zwischenzeitlich
    wegkuerzen (das TRUNCATE ... CASCADE leert mitarbeiter mit). Deshalb
    stellt der Test die Identitaeten selbst sicher.
    """
    await session.execute(
        text(
            """
            INSERT INTO tenants (id, name, slug, is_active)
            VALUES (:id, 'Testbetrieb', 'testbetrieb', true)
            ON CONFLICT (id) DO UPDATE SET is_active = true
            """
        ),
        {"id": str(tenant_id)},
    )
    for user_id, email, rolle in users:
        await session.execute(
            text(
                """
                INSERT INTO mitarbeiter
                    (id, tenant_id, auth_user_id, email, name, rolle, is_active)
                VALUES (:id, :tenant_id, :id, :email, 'Testperson', :rolle, true)
                ON CONFLICT (id) DO UPDATE
                    SET rolle = EXCLUDED.rolle, is_active = true
                """
            ),
            {
                "id": str(user_id),
                "tenant_id": str(tenant_id),
                "email": email,
                "rolle": rolle,
            },
        )
    await session.commit()


@pytest.fixture
def deletion_service(db):
    """Der Loesch-Service der App auf der Test-DB."""
    return GDPRDeletionService(db)


# =============================================================================
# HILFEN
# =============================================================================


async def resolve_identity(db, token):
    """Token aufloesen: Identitaet und Rolle kommen aus der DB.

    Das ist der Weg der App (get_current_user -> resolve_mitarbeiter).
    """
    payload = AuthService.decode_token(token)
    mitarbeiter = await resolve_mitarbeiter(
        db, payload.auth_user_id, claim_tenant_id=payload.tenant_id
    )
    if mitarbeiter is None:
        raise AuthError("No employee profile found for the authenticated user")
    payload.user_id = mitarbeiter.id
    payload.tenant_id = mitarbeiter.tenant_id
    payload.mitarbeiter = mitarbeiter
    return payload
