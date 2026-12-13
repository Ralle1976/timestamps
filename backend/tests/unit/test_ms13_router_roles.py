"""HTTP boundary of MS 13: kiosk paths stay reachable without a login, the
other routers keep their role gate (401 anonymous, 403 wrong role, 200 admin).
Services are faked; auth, middleware and rate limiting are the real ones."""
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_tenant_id, get_current_user
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import hinweise as hinweise_router
from app.routers import kiosk as kiosk_router
from app.routers import stundenzettel as stundenzettel_router
from app.routers import zertifikate as zertifikate_router
from app.services.auth_service import build_token_pair
from app.services.hinweis_service import HinweisService
from app.services.stundenzettel_basis import StundenzettelBasisService
from app.services.zertifikat_service import ZertifikatService

TENANT = uuid.uuid4()


def konto(rolle, *, stempel=True):
    user_id = uuid.uuid4()
    return SimpleNamespace(
        user_id=user_id,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            rolle=rolle, is_active=True, tenant_id=TENANT, erfasst_eigene_zeit=stempel,
            email=f"{rolle}@demo.local",
        ),
    )


ADMIN = konto("admin")
MITARBEITER = konto("mitarbeiter")
OHNE_STEMPEL = konto("mitarbeiter", stempel=False)


def baue_app(*routers):
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    for router in routers:
        app.include_router(router, prefix="/api/v1")
    return app


def _db():
    """A generator function, as the real get_db is."""
    yield AsyncMock()


def client_fuer(app, konto_=None):
    app.dependency_overrides[get_db] = _db
    if konto_ is None:
        return TestClient(app)
    app.dependency_overrides[get_current_user] = lambda: konto_
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    token = build_token_pair(SimpleNamespace(
        id=konto_.user_id, tenant_id=TENANT, email=konto_.email,
        rolle=konto_.mitarbeiter.rolle, token_version=0,
    ))["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


@pytest.fixture(autouse=True)
def _limits_zuruecksetzen():
    limiter.reset()


def test_kiosk_session_ist_ohne_login_erreichbar():
    """Der Wandterminal hat keinen Login - der Body wird trotzdem geprueft."""
    client = client_fuer(baue_app(kiosk_router.router))
    antwort = client.post("/api/v1/kiosk/session", json={"tenant_id": str(TENANT)})
    assert antwort.status_code == 422


def test_kiosk_status_ohne_token_ist_401():
    client = client_fuer(baue_app(kiosk_router.router))
    assert client.get("/api/v1/kiosk/status").status_code == 401


def test_zertifikate_brauchen_admin(monkeypatch):
    monkeypatch.setattr(ZertifikatService, "liste", AsyncMock(return_value=[]))
    app = baue_app(zertifikate_router.router)
    assert client_fuer(app).get("/api/v1/zertifikate").status_code == 401
    app.dependency_overrides[get_current_user] = lambda: MITARBEITER
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    token = build_token_pair(SimpleNamespace(
        id=MITARBEITER.user_id, tenant_id=TENANT, email=MITARBEITER.email,
        rolle="mitarbeiter", token_version=0,
    ))["access_token"]
    verweigert = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    assert verweigert.get("/api/v1/zertifikate").status_code == 403


def test_zertifikate_admin_sieht_liste(monkeypatch):
    monkeypatch.setattr(ZertifikatService, "liste", AsyncMock(return_value=[]))
    client = client_fuer(baue_app(zertifikate_router.router), ADMIN)
    antwort = client.get("/api/v1/zertifikate")
    assert antwort.status_code == 200
    assert antwort.json() == []


def test_stundenzettel_ohne_stempelrecht_ist_403(monkeypatch):
    monkeypatch.setattr(StundenzettelBasisService, "liste", AsyncMock(return_value=[]))
    client = client_fuer(baue_app(stundenzettel_router.router), OHNE_STEMPEL)
    assert client.get("/api/v1/stundenzettel/?jahr=2026").status_code == 403


def test_stundenzettel_liste_fuer_berechtigte(monkeypatch):
    monkeypatch.setattr(StundenzettelBasisService, "liste", AsyncMock(return_value=[]))
    client = client_fuer(baue_app(stundenzettel_router.router), MITARBEITER)
    antwort = client.get("/api/v1/stundenzettel/?jahr=2026")
    assert antwort.status_code == 200
    assert antwort.json() == []


def test_hinweise_zaehler_fuer_jeden(monkeypatch):
    monkeypatch.setattr(
        HinweisService, "zaehler", AsyncMock(return_value={"warnung": 2, "kritisch": 1})
    )
    client = client_fuer(baue_app(hinweise_router.router), MITARBEITER)
    antwort = client.get("/api/v1/hinweise/zaehler")
    assert antwort.status_code == 200
    assert antwort.json() == {"warnung": 2, "kritisch": 1}


def test_quittieren_unbekannter_schluessel_ist_404(monkeypatch):
    monkeypatch.setattr(
        HinweisService, "quittiere", AsyncMock(side_effect=LookupError("nicht mehr aktuell"))
    )
    client = client_fuer(baue_app(hinweise_router.router), MITARBEITER)
    antwort = client.post("/api/v1/hinweise/quittieren", json={"schluessel": "x:y:z"})
    assert antwort.status_code == 404
    assert antwort.json()["detail"]["message"] == "nicht mehr aktuell"
