"""
Fixtures für Security-Tests OHNE Postgres.

Hintergrund: die Security-Tests laufen gegen die echte App, aber ohne DB
(kein Postgres in der Test-Umgebung). Vorher brachen alle Tests, die über
den Auth-Dependency-Pfad gehen, mit RuntimeError("Database not initialized")
aus der leeren DB-Session. Strategie:

- client_auth_bypassed: get_current_user/get_current_tenant_id werden
  überschrieben (die JWT-Prüfung der Middleware läuft trotzdem echt),
  get_db liefert eine leere Fake-Session (Repo-Queries -> None -> 404).
- write_path_mocks: Schreibpfade (ArbZG-Check, Zeiteintrag.create,
  AuditRepo.log) werden gemockt, damit clockin ohne DB 200 liefern kann.
- identity_mock: resolve_mitarbeiter (DB-Autorität) wird an der Grenze
  app.core.auth gemockt — JWT-Decode + Middleware bleiben echt.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.db.database import get_db
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.repositories.audit_repo import AuditRepo
from app.services.arbzg_service import ArbZGService
from app.core.limiter import limiter as central_limiter


class NoRowsSession:
    """Fake-AsyncSession ohne Zeilen: Repo-Queries liefern None (404-Pfad)."""

    def __init__(self):
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    def add(self, obj):
        return obj

    async def execute(self, stmt):
        return SimpleNamespace(
            scalars=lambda: SimpleNamespace(all=lambda: [], first=lambda: None),
            scalar_one_or_none=lambda: None,
            # Wave 6: lade_clock_drift_policy liest per Result.first() das
            # (hier leere) Tuple-Result der Drift-Schwellen.
            first=lambda: None,
            all=lambda: [],
        )


def _stub_payload(tenant_id=None):
    payload = TokenPayload({
        "sub": "12345678-1234-1234-1234-123456789012",
        "tenant_id": str(tenant_id) if tenant_id else "87654321-4321-4321-4321-210987654321",
        "email": "test@example.com",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
    })
    payload.user_id = payload.auth_user_id
    payload.tenant_id = payload.tenant_id
    # Stempel-Gate (v2 MS 1): Stubs simulieren einen legitimen
    # Stempel-Benutzer, sonst 403 auf /clockin.
    payload.mitarbeiter = SimpleNamespace(
        id=payload.user_id,
        tenant_id=uuid4() if not tenant_id else tenant_id,
        rolle="mitarbeiter",
        erfasst_eigene_zeit=True,
    )
    return payload


@pytest.fixture
def client_auth_bypassed(monkeypatch):
    """TestClient mit überschriebenen Auth-DB-Dependencies.

    Die JWT-Prüfung der Middleware (decode-only) läuft weiter echt —
    Tests nutzen weiterhin auth_headers. Rate-Limit-Zähler werden pro
    Test zurückgesetzt, damit sich Tests nicht gegenseitig 429-en.
    """
    payload = _stub_payload()
    app.dependency_overrides[get_current_user] = lambda: payload
    app.dependency_overrides[get_current_tenant_id] = lambda: payload.tenant_id

    async def _fake_db():
        yield NoRowsSession()

    app.dependency_overrides[get_db] = _fake_db

    central_limiter.reset()

    yield TestClient(app)

    app.dependency_overrides.clear()
    central_limiter.reset()


@pytest.fixture
def write_path_mocks(monkeypatch):
    """Schreibpfade ohne DB: ArbZG-Check leer, create/log geben Stub-Objekte."""

    async def _no_violations(self, **kwargs):
        return []

    async def _create(self, **kwargs):
        return SimpleNamespace(id=uuid4(), **{
            k: v for k, v in kwargs.items() if k in (
                "tenant_id", "user_id", "typ", "timestamp",
                "timestamp_gerundet", "notiz", "auftrag_id", "kolonne_id",
            )
        })

    async def _log(self, **kwargs):
        return SimpleNamespace(id=uuid4())

    monkeypatch.setattr(ArbZGService, "validate_clock_in", _no_violations)
    monkeypatch.setattr(ZeiteintragRepo, "create", _create)
    monkeypatch.setattr(AuditRepo, "log", _log)
    return {"create": _create, "log": _log}


@pytest.fixture
def identity_mock(monkeypatch):
    """Mockt die DB-Identitätsauflösung an der app.core.auth-Grenze.

    Gibt eine Funktion zurück, mit der Tests das Resolutionsergebnis
    steuern (None = unbekannter Mitarbeiter -> 401, sonst Stub-Row).
    get_db wird mit leeren Fake-Session überschrieben (resolve braucht
    keine echten Rows), damit get_current_user ohne Postgres läuft.
    """
    state = {"mitarbeiter": None}

    async def _resolve(db, auth_user_id, claim_tenant_id=None):
        return state["mitarbeiter"]

    monkeypatch.setattr("app.core.auth.resolve_mitarbeiter", _resolve)

    async def _fake_db():
        yield NoRowsSession()

    app.dependency_overrides[get_db] = _fake_db
    yield SimpleNamespace(set=lambda m: state.__setitem__("mitarbeiter", m))
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def stub_mitarbeiter():
    """Mitarbeiter-Stub (DB-Autorität): tenant_id ist die DB-Wahrheit."""
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=uuid4(),
        auth_user_id=None,
        email="db.user@example.com",
        vorname="Datenbank",
        nachname="Autoritaet",
        rolle="gehilfe",
        kolonne_id=None,
        is_active=True,
        token_version=0,
        password_hash=None,
        erfasst_eigene_zeit=True,
    )
