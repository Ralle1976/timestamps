"""Unit-Tests fuer /api/v1/analytics/wunschbericht (RBAC, 422, Download, Allowlist)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import PRUEFER_WRITE_ALLOWLIST, PRUEFER_WRITE_METHODS, get_current_user
from app.core.config import settings
from app.core.limiter import limiter
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import analytics_wunschbericht as router_mod
from app.schemas.wunschbericht import WunschberichtAntwort, WunschberichtSpec
from app.services.auth_service import build_token_pair
from app.services.wunschbericht_filter import WunschberichtFehler

TENANT = uuid4()
URL = "/api/v1/analytics/wunschbericht"
BERICHT = {"quelle": "buchungen", "spalten": ["mitarbeiter", "tag"], "von": "2026-03-01", "bis": "2026-03-31"}


def _konto(rolle: str):
    uid = uuid4()
    return SimpleNamespace(
        user_id=uid,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            id=uid,
            rolle=rolle,
            is_active=True,
            tenant_id=TENANT,
            email=f"{rolle}@demo.local",
        ),
    )


def _client(db_mock, rolle: str):
    app = FastAPI()
    app.state.limiter = limiter
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router_mod.router, prefix="/api/v1")

    konto = _konto(rolle)

    def _db():
        yield db_mock

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: konto
    auth_pair = build_token_pair(
        SimpleNamespace(
            id=konto.user_id,
            tenant_id=TENANT,
            email=konto.email,
            rolle=rolle,
            token_version=0,
        )
    )
    return TestClient(app, headers={"Authorization": f"Bearer {auth_pair['access_token']}"})


def _antwort() -> WunschberichtAntwort:
    return WunschberichtAntwort(
        spalten=["Mitarbeiter", "Tag"],
        zeilen=[["Ana Archer", "14.03.2026"]],
        zeilen_anzahl=1,
        zeitraum="01.03.2026 – 31.03.2026",
        gruppiert_nach=[],
    )


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def service(monkeypatch):
    mock = AsyncMock(side_effect=lambda db, **kw: _antwort())
    monkeypatch.setattr(router_mod, "wunschbericht", mock)
    return mock


@pytest.fixture
def export(monkeypatch):
    mock = AsyncMock(
        return_value=(b"a;b", "TimeStamps_Wunschbericht_20260301_20260331.csv", "text/csv; charset=utf-8")
    )
    monkeypatch.setattr(router_mod, "export_wunschbericht", mock)
    return mock


@pytest.mark.parametrize("rolle", ["mitarbeiter", "disponent", "kolonnenführer", "sachbearbeiter_lohn"])
def test_ohne_prueferrolle_bleibt_alles_gesperrt(service, export, rolle):
    db = AsyncMock()
    client = _client(db, rolle)

    assert client.get(f"{URL}/spalten").status_code == 403
    assert client.post(URL, json=BERICHT).status_code == 403
    assert client.post(f"{URL}/export", json=BERICHT).status_code == 403
    service.assert_not_awaited()
    export.assert_not_awaited()


@pytest.mark.parametrize("rolle", ["admin", "pruefer_readonly"])
def test_admin_und_pruefer_erhalten_katalog_und_bericht(service, rolle):
    client = _client(AsyncMock(), rolle)

    katalog = client.get(f"{URL}/spalten")
    bericht = client.post(URL, json={**BERICHT, "gruppiere_nach": ["mitarbeiter", "tag"]})

    assert katalog.status_code == 200
    assert katalog.json()["max_zeilen"] == 5000
    assert katalog.json()["spalten"][0]["key"] == "mitarbeiter"
    assert bericht.status_code == 200
    assert bericht.json()["zeilen_anzahl"] == 1
    service.assert_awaited_once()
    assert service.await_args.kwargs["tenant_id"] == TENANT
    assert service.await_args.kwargs["spec"] == WunschberichtSpec(
        spalten=["mitarbeiter", "tag"],
        gruppiere_nach=["mitarbeiter", "tag"],
        von="2026-03-01",
        bis="2026-03-31",
    )


def test_ungueltige_spezifikation_wird_422(service, export):
    service.side_effect = WunschberichtFehler("Unbekannte Spalte 'lohnsumme' (Spalten).")
    export.side_effect = WunschberichtFehler("Der Bericht hätte mehr als 5000 Zeilen.")
    client = _client(AsyncMock(), "admin")

    bericht = client.post(URL, json=BERICHT)
    assert bericht.status_code == 422
    assert bericht.json()["detail"] == "Unbekannte Spalte 'lohnsumme' (Spalten)."
    assert client.post(f"{URL}/export", json=BERICHT).status_code == 422


def test_unbekannte_felder_und_leere_spalten_werden_422(service):
    client = _client(AsyncMock(), "admin")

    unbekannt = client.post(URL, json={**BERICHT, "order_by": "x; DROP TABLE y"})
    leer = client.post(URL, json={**BERICHT, "spalten": []})

    assert unbekannt.status_code == 422
    assert leer.status_code == 422
    service.assert_not_awaited()


def test_export_ist_download_mit_schutzheadern(export):
    client = _client(AsyncMock(), "admin")

    res = client.post(f"{URL}/export", json={**BERICHT, "format": "csv"})

    assert res.status_code == 200
    assert res.content == b"a;b"
    assert res.headers["content-type"] == "text/csv; charset=utf-8"
    assert res.headers["content-disposition"].startswith("attachment;")
    assert "TimeStamps_Wunschbericht_20260301_20260331.csv" in res.headers["content-disposition"]
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["cache-control"] == "no-store, private"
    export.assert_awaited_once()
    assert export.await_args.kwargs["spec"].format == "csv"


def test_pruefer_darf_die_auswertung_senden():
    # POST ist fuer pruefer_readonly gesperrt; die Wunschbericht-Routen sind Ausnahme
    assert "POST" in PRUEFER_WRITE_METHODS
    assert f"{settings.API_V1_PREFIX}/analytics/wunschbericht" in PRUEFER_WRITE_ALLOWLIST
    assert f"{settings.API_V1_PREFIX}/analytics/wunschbericht/export" in PRUEFER_WRITE_ALLOWLIST
    # die klassischen Exporte bleiben gesperrt
    assert f"{settings.API_V1_PREFIX}/analytics/export/csv" not in PRUEFER_WRITE_ALLOWLIST
