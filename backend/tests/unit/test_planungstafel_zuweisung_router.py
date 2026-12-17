"""
Router der Batch-Zuweisung (Planer 2.0), gemockt wie
test_planungstafel_router.py: Audit + Commit im Erfolgsfall, Rollback im
Fehlerfall.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.planungstafel as pf_mod
from app.models.planungstafel_schemas import ZuweisungResponse
from app.services.planungstafel_service import PlanungstafelFehler
from tests.unit.planungstafel_zuweisung_fixtures import TENANT, anfrage


def make_request(method="POST"):
    scope = {
        "type": "http", "method": method, "path": "/api/v1/planungstafel",
        "headers": [(b"user-agent", b"pytest")], "client": ("127.0.0.1", 12345),
        "query_string": b"", "server": ("testserver", 80), "scheme": "http",
    }
    return Request(scope)


@pytest.mark.asyncio
async def test_router_zuweisung_audit_und_commit(monkeypatch):
    db = SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock())
    audit = SimpleNamespace(log=AsyncMock())
    antwort = ZuweisungResponse(erstellt=2)
    zuweisung_mock = AsyncMock(return_value=antwort)
    monkeypatch.setattr(pf_mod, "zuweisung_anlegen", zuweisung_mock)
    monkeypatch.setattr(pf_mod, "AuditRepo", lambda session: audit)
    user = SimpleNamespace(user_id=uuid4())

    result = await pf_mod.create_zuweisung(
        make_request(), anfrage(), current_user=user, tenant_id=TENANT, db=db,
    )
    assert result.erstellt == 2
    assert audit.log.call_args.kwargs["aktion"] == "zuweisung_einsaetze"
    assert audit.log.call_args.kwargs["entitaet_typ"] == "auftrag"
    db.commit.assert_awaited_once()
    db.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_router_zuweisung_fehler_rollback(monkeypatch):
    db = SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock())
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(
        pf_mod, "zuweisung_anlegen",
        AsyncMock(side_effect=PlanungstafelFehler("Zuweisung ungueltig", 422)),
    )
    monkeypatch.setattr(pf_mod, "AuditRepo", lambda session: audit)
    user = SimpleNamespace(user_id=uuid4())

    with pytest.raises(HTTPException) as exc:
        await pf_mod.create_zuweisung(
            make_request(), anfrage(), current_user=user, tenant_id=TENANT, db=db,
        )
    assert exc.value.status_code == 422
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()
    audit.log.assert_not_awaited()
