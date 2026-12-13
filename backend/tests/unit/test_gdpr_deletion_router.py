"""Unit-Tests fuer den DSGVO-Loeschantrags-Router (/api/v1/gdpr/deletion-requests)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import gdpr_deletion as router_mod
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


def _client(rolle: str):
    app = FastAPI()
    app.state.limiter = limiter
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router_mod.router, prefix="/api/v1")
    konto = _konto(rolle)
    db = AsyncMock()
    app.dependency_overrides[get_db] = lambda: (yield db)  # type: ignore[misc]
    app.dependency_overrides[get_current_user] = lambda: konto
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    token = build_token_pair(
        SimpleNamespace(
            id=konto.user_id,
            tenant_id=TENANT,
            email=konto.email,
            rolle=rolle,
            token_version=0,
        )
    )["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"}), konto, db


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


def test_mitarbeiter_kann_loeschantrag_stellen_und_darf_keine_admin_liste_lesen(monkeypatch):
    req_id = uuid4()
    service = SimpleNamespace(
        request_deletion=AsyncMock(
            return_value={
                "id": str(req_id),
                "tenant_id": str(TENANT),
                "status": "pending",
                "requested_reason": "Austritt zum Monatsende",
            }
        ),
        get_deletion_requests=AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(router_mod, "GDPRDeletionService", lambda db: service)
    client, konto, db = _client("mitarbeiter")

    created = client.post(
        "/api/v1/gdpr/deletion-requests",
        json={"reason": "Austritt zum Monatsende"},
    )
    assert created.status_code == 201
    assert created.json()["status"] == "pending"
    assert service.request_deletion.await_args.kwargs["user_id"] == konto.user_id
    db.commit.assert_awaited_once()

    forbidden = client.get("/api/v1/gdpr/deletion-requests")
    assert forbidden.status_code == 403


def test_admin_sieht_genehmigt_und_lehnt_ab(monkeypatch):
    req_id = uuid4()
    service = SimpleNamespace(
        get_deletion_requests=AsyncMock(return_value=[{"id": str(req_id), "status": "pending"}]),
        get_deletion_request=AsyncMock(return_value=None),
        approve_deletion=AsyncMock(return_value={"user_id": str(uuid4()), "tables_affected": ["mitarbeiter"]}),
        reject_deletion=AsyncMock(return_value={"id": str(req_id), "status": "rejected"}),
    )
    monkeypatch.setattr(router_mod, "GDPRDeletionService", lambda db: service)
    client, _, _ = _client("admin")

    listed = client.get("/api/v1/gdpr/deletion-requests")
    assert listed.status_code == 200
    assert listed.json()["count"] == 1

    missing = client.get(f"/api/v1/gdpr/deletion-requests/{req_id}")
    assert missing.status_code == 404

    approved = client.post(f"/api/v1/gdpr/deletion-requests/{req_id}/approve")
    assert approved.status_code == 200

    rejected = client.post(
        f"/api/v1/gdpr/deletion-requests/{req_id}/reject",
        json={"reason": "HGB §257 Aufbewahrungspflicht gilt weiterhin"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"


def test_not_found_wird_404_statt_500(monkeypatch):
    req_id = uuid4()
    service = SimpleNamespace(
        approve_deletion=AsyncMock(side_effect=ValueError(f"Deletion request {req_id} not found")),
    )
    monkeypatch.setattr(router_mod, "GDPRDeletionService", lambda db: service)
    client, _, db = _client("admin")

    res = client.post(f"/api/v1/gdpr/deletion-requests/{req_id}/approve")
    assert res.status_code == 404
    db.rollback.assert_awaited_once()
