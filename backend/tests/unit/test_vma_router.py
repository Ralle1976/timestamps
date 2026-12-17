"""The BMF endpoints over HTTP on their own test app: 401 without token, every
role reads, only the tenant admin writes, validation before any database access,
and commit/rollback with the status code of the service. The service is replaced,
the auth dependencies run real."""
import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import IntegrityError

from app.core.auth import get_current_user
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import vma as router_mod
from app.services.auth_service import build_token_pair
from app.services.bmf_registry import STANDARD_KENNUNG, standard_version
from app.services.bmf_sync import BmfSyncError
from app.services.vma import BMF_GUELTIG_AB, BMF_SCHREIBEN_DATUM

TENANT = uuid.uuid4()
BASE = "/api/v1/vma"
BESTAETIGEN = {"jahr": 2026, "kennung": STANDARD_KENNUNG}
DOKUMENT = {
    "kennung": "bmf-ausland-2027",
    "gueltig_ab": "2027-01-01",
    "stand_datum": "2026-12-04",
    "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
    "pauschalen": [
        {
            "code": "AT",
            "land": "Österreich",
            "vma_24h_eur": "52.00",
            "vma_8h_eur": "34.00",
            "uebernachtung_eur": "120.00",
        },
    ],
}


def _konto(rolle):
    return SimpleNamespace(
        user_id=uuid.uuid4(),
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            rolle=rolle, is_active=True, tenant_id=TENANT, email=f"{rolle}@demo.local",
        ),
    )


ADMIN = _konto("admin")


@pytest.fixture
def harness(monkeypatch):
    limiter.reset()
    dienst = SimpleNamespace(
        aktualitaet_pruefen=AsyncMock(return_value={"status": "standard"}),
        importiere=AsyncMock(return_value=(standard_version(), False)),
        importiere_aus_quelle=AsyncMock(return_value=(standard_version(), True)),
        bestaetige=AsyncMock(return_value={"status": "bestaetigt"}),
    )
    for name in ("aktualitaet_pruefen", "importiere", "importiere_aus_quelle", "bestaetige"):
        monkeypatch.setattr(router_mod.bmf_sync, name, getattr(dienst, name))

    session = AsyncMock()
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router_mod.router, prefix="/api/v1")

    def _db():  # a generator function, as the real get_db is
        yield session

    app.dependency_overrides[get_current_user] = lambda: ADMIN
    app.dependency_overrides[get_db] = _db
    # JWT minted for the admin test account, as the tenant middleware reads it from the header
    admin_jwt = build_token_pair(SimpleNamespace(
        id=ADMIN.user_id, tenant_id=TENANT, email=ADMIN.email, rolle="admin", token_version=0,
    ))["access_token"]

    def als(konto):
        app.dependency_overrides[get_current_user] = lambda: konto

    yield SimpleNamespace(
        dienst=dienst,
        session=session,
        als=als,
        client=TestClient(app, headers={"Authorization": f"Bearer {admin_jwt}"}),
        anonym=TestClient(app),
        fehler=TestClient(app, headers={"Authorization": f"Bearer {admin_jwt}"}, raise_server_exceptions=False),
    )
    app.dependency_overrides.clear()


# 1. Authentifizierung und Rollen ----------------------------------------------------


def test_ohne_token_401_auf_jeder_route(harness):
    for methode, pfad, json in [
        ("get", "/aktualitaet", None),
        ("post", "/sync", {"quelle": "url"}),
        ("post", "/aktualitaet/bestaetigen", BESTAETIGEN),
    ]:
        kwargs = {"json": json} if json else {}
        antwort = getattr(harness.anonym, methode)(f"{BASE}{pfad}", **kwargs)

        assert antwort.status_code == 401, pfad
    for name in ("aktualitaet_pruefen", "importiere", "importiere_aus_quelle", "bestaetige"):
        assert getattr(harness.dienst, name).await_count == 0, name


@pytest.mark.parametrize("rolle", ["mitarbeiter", "kolonnenführer", "admin"])
def test_lesen_darf_jede_rolle(harness, rolle):
    harness.als(_konto(rolle))

    antwort = harness.client.get(
        f"{BASE}/aktualitaet", params={"von_datum": "2026-11-01", "bis_datum": "2027-02-28"}
    )

    assert antwort.status_code == 200
    assert antwort.json() == {"status": "standard"}
    harness.dienst.aktualitaet_pruefen.assert_awaited_once_with(
        harness.session, TENANT, von=date(2026, 11, 1), bis=date(2027, 2, 28)
    )
    harness.session.commit.assert_not_awaited()


def test_lesen_ohne_zeitraum_prueft_heute(harness):
    antwort = harness.client.get(f"{BASE}/aktualitaet")

    assert antwort.status_code == 200
    harness.dienst.aktualitaet_pruefen.assert_awaited_once_with(
        harness.session, TENANT, von=None, bis=None
    )


def test_lesen_zeitraum_ende_vor_beginn(harness):
    antwort = harness.client.get(
        f"{BASE}/aktualitaet", params={"von_datum": "2027-03-01", "bis_datum": "2027-02-01"}
    )

    assert antwort.status_code == 422
    assert "bis_datum" in antwort.json()["detail"]
    harness.dienst.aktualitaet_pruefen.assert_not_awaited()


def test_lesen_zeitraum_hoechstens_wie_die_auswertungen(harness):
    antwort = harness.client.get(
        f"{BASE}/aktualitaet", params={"von_datum": "2024-01-01", "bis_datum": "2026-01-01"}
    )

    assert antwort.status_code == 422
    assert "366 Tage" in antwort.json()["detail"]
    harness.dienst.aktualitaet_pruefen.assert_not_awaited()


def test_lesen_ohne_ende_zaehlt_heute_in_berliner_zeit(harness, monkeypatch):
    # ein UTC-Server hat am Berliner Morgen noch den Vortag
    monkeypatch.setattr(router_mod.bmf_sync, "heute", lambda: date(2027, 3, 9))

    antwort = harness.client.get(f"{BASE}/aktualitaet", params={"von_datum": "2027-03-09"})

    assert antwort.status_code == 200
    harness.dienst.aktualitaet_pruefen.assert_awaited_once_with(
        harness.session, TENANT, von=date(2027, 3, 9), bis=None
    )


@pytest.mark.parametrize("rolle", ["mitarbeiter", "kolonnenführer"])
def test_schreiben_nur_fuer_tenant_admin(harness, rolle):
    harness.als(_konto(rolle))

    sync = harness.client.post(f"{BASE}/sync", json={"quelle": "url"})
    bestaetigen = harness.client.post(f"{BASE}/aktualitaet/bestaetigen", json=BESTAETIGEN)

    assert (sync.status_code, bestaetigen.status_code) == (403, 403)
    assert harness.dienst.importiere.await_count == 0
    assert harness.dienst.importiere_aus_quelle.await_count == 0
    assert harness.dienst.bestaetige.await_count == 0
    harness.session.commit.assert_not_awaited()


# 2. Sync --------------------------------------------------------------------------------


def test_sync_mit_dokument(harness):
    antwort = harness.client.post(f"{BASE}/sync", json={"quelle": "dokument", "dokument": DOKUMENT})

    assert antwort.status_code == 200
    assert antwort.json() == {
        "kennung": STANDARD_KENNUNG,
        "gueltig_ab": BMF_GUELTIG_AB,
        "stand_datum": BMF_SCHREIBEN_DATUM,
        "pruefsumme": standard_version().pruefsumme,
        "anzahl": len(standard_version().pauschalen),
        "ersetzt": False,
    }
    harness.dienst.importiere.assert_awaited_once_with(
        harness.session, TENANT, ADMIN.user_id, DOKUMENT, quelle_typ="upload"
    )
    harness.dienst.importiere_aus_quelle.assert_not_awaited()
    harness.session.commit.assert_awaited_once()
    harness.session.rollback.assert_not_awaited()


def test_sync_aus_der_quelle(harness):
    antwort = harness.client.post(f"{BASE}/sync", json={"quelle": "url"})

    assert antwort.status_code == 200
    assert antwort.json()["ersetzt"] is True
    harness.dienst.importiere_aus_quelle.assert_awaited_once_with(
        harness.session, TENANT, ADMIN.user_id
    )
    harness.dienst.importiere.assert_not_awaited()
    harness.session.commit.assert_awaited_once()


@pytest.mark.parametrize(
    "body",
    [
        {"quelle": "dokument"},
        {"quelle": "dokument", "dokument": {}},
        {"quelle": "url", "dokument": DOKUMENT},
        {"quelle": "ftp"},
        {"quelle": "url", "url": "https://example.com/tabelle"},
        {},
    ],
)
def test_sync_request_nur_bei_quelle_dokument(harness, body):
    antwort = harness.client.post(f"{BASE}/sync", json=body)

    assert antwort.status_code == 422
    harness.dienst.importiere.assert_not_awaited()
    harness.dienst.importiere_aus_quelle.assert_not_awaited()
    harness.session.commit.assert_not_awaited()


def test_sync_request_nennt_den_grund(harness):
    antwort = harness.client.post(f"{BASE}/sync", json={"quelle": "dokument"})
    assert "dokument ist bei quelle='dokument' erforderlich" in antwort.text

    antwort = harness.client.post(f"{BASE}/sync", json={"quelle": "url", "dokument": DOKUMENT})
    assert "dokument gibt es nur bei quelle='dokument'" in antwort.text


@pytest.mark.parametrize("status", [422, 409, 502, 503])
def test_fehler_des_services_werden_http_status(harness, status):
    harness.dienst.importiere_aus_quelle.side_effect = BmfSyncError("Klappt nicht.", status)

    antwort = harness.client.post(f"{BASE}/sync", json={"quelle": "url"})

    assert antwort.status_code == status
    assert antwort.json()["detail"] == "Klappt nicht."
    harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


def test_gleichzeitige_aenderung_ist_409(harness):
    harness.dienst.importiere.side_effect = IntegrityError("INSERT bmf_pauschalen_version", {}, Exception("duplicate key"))

    antwort = harness.client.post(f"{BASE}/sync", json={"quelle": "dokument", "dokument": DOKUMENT})

    assert antwort.status_code == 409
    assert "erneut laden" in antwort.json()["detail"]
    harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


def test_unerwarteter_fehler_rollt_zurueck(harness):
    harness.dienst.bestaetige.side_effect = RuntimeError("kaputt")

    antwort = harness.fehler.post(f"{BASE}/aktualitaet/bestaetigen", json=BESTAETIGEN)

    assert antwort.status_code == 500
    harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


# 3. Bestaetigung ------------------------------------------------------------------------


def test_bestaetigen(harness):
    antwort = harness.client.post(f"{BASE}/aktualitaet/bestaetigen", json=BESTAETIGEN)

    assert antwort.status_code == 200
    assert antwort.json() == {"status": "bestaetigt"}
    harness.dienst.bestaetige.assert_awaited_once_with(
        harness.session, TENANT, ADMIN.user_id, jahr=2026, kennung=STANDARD_KENNUNG
    )
    harness.session.commit.assert_awaited_once()
    harness.session.rollback.assert_not_awaited()


@pytest.mark.parametrize(
    "body",
    [
        {"jahr": 1999, "kennung": STANDARD_KENNUNG},
        {"jahr": 2026, "kennung": "Ungültig"},
        {"jahr": 2026, "kennung": "ab"},
        {"jahr": 2026},
        {"jahr": 2026, "kennung": STANDARD_KENNUNG, "extra": True},
    ],
)
def test_bestaetigen_request_prueft_jahr_und_kennung(harness, body):
    antwort = harness.client.post(f"{BASE}/aktualitaet/bestaetigen", json=body)

    assert antwort.status_code == 422
    harness.dienst.bestaetige.assert_not_awaited()
    harness.session.commit.assert_not_awaited()
