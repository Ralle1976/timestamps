"""Unit-Tests fuer den Passkey / WebAuthn Router (/api/v1/auth/passkeys/*)."""
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Optional
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.core.limiter import limiter
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import passkey as router_mod
from app.services import passkey_service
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
            vorname="Max",
            nachname="Test",
            rolle=rolle,
            is_active=True,
            tenant_id=TENANT,
            kolonne_id=None,
            erfasst_eigene_zeit=(rolle == "mitarbeiter"),
            email=f"{rolle}@demo.local",
            token_version=0,
        ),
    )


def _client(rolle: Optional[str]):
    app = FastAPI()
    app.state.limiter = limiter
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router_mod.router, prefix="/api/v1")
    db = AsyncMock()
    app.dependency_overrides[get_db] = lambda: (yield db)  # type: ignore[misc]
    if rolle is None:
        return TestClient(app), None, db
    konto = _konto(rolle)
    app.dependency_overrides[get_current_user] = lambda: konto
    token = build_token_pair(konto.mitarbeiter)["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"}), konto, db


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


def test_passkeys_list_requires_token_and_lists_user_keys(monkeypatch):
    anon, _, _ = _client(None)
    assert anon.get("/api/v1/auth/passkeys").status_code == 401

    pk = SimpleNamespace(
        id=uuid4(),
        geraete_name="iPhone Face ID",
        transports=["internal"],
        created_at=datetime.now(timezone.utc),
        letzte_nutzung=None,
    )
    monkeypatch.setattr(passkey_service, "liste_fuer_mitarbeiter", AsyncMock(return_value=[pk]))
    client, _, _ = _client("mitarbeiter")
    res = client.get("/api/v1/auth/passkeys")
    assert res.status_code == 200
    assert res.json()[0]["geraete_name"] == "iPhone Face ID"


def test_passkey_login_verify_enforces_admin_portal_separation(monkeypatch):
    admin_konto = _konto("admin").mitarbeiter
    monkeypatch.setattr(
        passkey_service,
        "authentifizierung_abschliessen",
        AsyncMock(return_value=admin_konto),
    )
    anon, _, db = _client(None)

    body = {
        "challenge_token": "x" * 24,
        "raw_id": "cred123456",
        "client_data_json": "data123456",
        "authenticator_data": "auth123456",
        "signature": "sig1234567",
        "portal": "employee",
    }
    res_employee = anon.post("/api/v1/auth/passkeys/login/verify", json=body)
    assert res_employee.status_code == 403
    assert res_employee.json()["detail"]["code"] == "admin_portal_required"

    body["portal"] = "admin"
    res_admin = anon.post("/api/v1/auth/passkeys/login/verify", json=body)
    assert res_admin.status_code == 200
    assert "access_token" in res_admin.json()
    db.commit.assert_awaited_once()
