"""Unit-Tests fuer GET /api/v1/audit/bereich/{bereich} (Bereichs-Historie je Modul)."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.core.limiter import limiter
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import audit_objekt as router_mod
from app.services.auth_service import build_token_pair

TENANT = uuid4()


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
    token = build_token_pair(
        SimpleNamespace(
            id=konto.user_id,
            tenant_id=TENANT,
            email=konto.email,
            rolle=rolle,
            token_version=0,
        )
    )["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"}), konto


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


def _db_returning(rows):
    mappings = MagicMock()
    mappings.all.return_value = rows
    result = MagicMock()
    result.mappings.return_value = mappings
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)
    return db


def test_admin_sieht_bereich_ohne_eigeneinschraenkung():
    row = {
        "id": uuid4(),
        "sequence_number": 7,
        "aktion": "branchen_preset_gesetzt",
        "entitaet_typ": "tenant_settings",
        "entitaet_id": uuid4(),
        "user_id": uuid4(),
        "user_name": "Max Admin",
        "timestamp": datetime.now(timezone.utc),
        "alt_wert": {"preset": "bau_handwerk"},
        "neuer_wert": {"preset": "buero_agentur"},
        "previous_hash": "abc",
        "current_hash": "def",
        "hash_version": 2,
        "ip_adresse": "127.0.0.1",
    }
    db = _db_returning([row])
    client, _ = _client(db, "admin")

    res = client.get("/api/v1/audit/bereich/branchen")

    assert res.status_code == 200
    body = res.json()
    assert body["bereich"] == "branchen"
    assert body["nur_eigene"] is False
    assert body["gesamt"] == 1
    assert body["items"][0]["aktion"] == "branchen_preset_gesetzt"
    params = db.execute.await_args.args[1]
    assert "user_id" not in params
    assert "branchen_preset_gesetzt" in params["aktionen"]
    db.commit.assert_not_awaited()


def test_mitarbeiter_sieht_nur_eigene_eintraege():
    db = _db_returning([])
    client, konto = _client(db, "mitarbeiter")

    res = client.get("/api/v1/audit/bereich/zeiterfassung")

    assert res.status_code == 200
    body = res.json()
    assert body["bereich"] == "zeiterfassung"
    assert body["nur_eigene"] is True
    params = db.execute.await_args.args[1]
    assert params["user_id"] == konto.user_id
    assert "zeiteintrag" in params["typen"]


def test_unbekannter_bereich_abgelehnt_mit_422():
    db = _db_returning([])
    client, _ = _client(db, "admin")

    res = client.get("/api/v1/audit/bereich/unbekannt")

    assert res.status_code == 422
    db.execute.assert_not_awaited()
