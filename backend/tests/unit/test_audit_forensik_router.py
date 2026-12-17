"""Unit-Tests fuer GET /api/v1/audit/forensik (RBAC, Validierung, nur Lesen)."""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.core.limiter import limiter
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import audit_forensik as router_mod
from app.schemas.forensik import ForensikAntwort
from app.services.auth_service import build_token_pair
from app.utils.schichtpaarung import LOKALE_ZEITZONE

TENANT = uuid4()
URL = "/api/v1/audit/forensik"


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


def _leere_antwort(von: date, bis: date) -> ForensikAntwort:
    return ForensikAntwort(
        von=von, bis=bis, ereignisse=[], gesamt=0, limit_erreicht=False,
        anzahl_nach_typ={}, anzahl_nach_anomalie={}, schwellen={},
    )


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def service(monkeypatch):
    mock = AsyncMock(side_effect=lambda db, **kw: _leere_antwort(kw["von"], kw["bis"]))
    monkeypatch.setattr(router_mod, "lade_forensik", mock)
    return mock


@pytest.mark.parametrize("rolle", ["mitarbeiter", "disponent", "kolonnenführer", "sachbearbeiter_lohn"])
def test_ohne_prueferrolle_bekommt_403(service, rolle):
    db = AsyncMock()

    res = _client(db, rolle).get(URL)

    assert res.status_code == 403
    service.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.parametrize("rolle", ["admin", "pruefer_readonly"])
def test_admin_und_pruefer_sehen_die_zeitachse(service, rolle):
    db = AsyncMock()

    res = _client(db, rolle).get(
        URL,
        params={
            "von": "2026-03-01",
            "bis": "2026-03-31",
            "typen": "satz, stempel",
            "nur_anomalien": "true",
            "limit": 50,
        },
    )

    assert res.status_code == 200
    assert res.json()["gesamt"] == 0
    service.assert_awaited_once_with(
        db,
        tenant_id=TENANT,
        von=date(2026, 3, 1),
        bis=date(2026, 3, 31),
        mitarbeiter_id=None,
        typen=("satz", "stempel"),
        nur_anomalien=True,
        limit=50,
    )
    db.commit.assert_not_awaited()


def test_ohne_zeitraum_gelten_die_letzten_30_tage(service):
    heute = datetime.now(timezone.utc).astimezone(LOKALE_ZEITZONE).date()

    res = _client(AsyncMock(), "admin").get(URL)

    assert res.status_code == 200
    assert date.fromisoformat(res.json()["von"]) == heute - timedelta(days=29)
    assert date.fromisoformat(res.json()["bis"]) == heute
    assert service.await_args.kwargs["typen"] == ()


def test_ungueltige_angaben_enden_in_422(service):
    db = AsyncMock()
    service.side_effect = ValueError("Der Zeitraum darf höchstens 366 Tage umfassen.")
    client = _client(db, "admin")

    zu_lang = client.get(URL, params={"von": "2025-01-01", "bis": "2026-03-31"})
    assert zu_lang.status_code == 422
    assert zu_lang.json()["detail"] == "Der Zeitraum darf höchstens 366 Tage umfassen."

    for limit in ("1001", "0"):
        assert client.get(URL, params={"limit": limit}).status_code == 422
    db.commit.assert_not_awaited()
