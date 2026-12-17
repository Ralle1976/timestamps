"""
Router des Planungstafel-Assistenten (Planer 2.0, Slice 2), gemockt wie
test_planungstafel_zuweisung_router.py: Audit + Commit nur im Echtlauf
mit uebernommenen Einsaetzen, Rollback im Fehlerfall.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.planungstafel_assistent as mod
from app.models.planungstafel_assistent_schemas import (
    ErsatzVorschlagResponse,
    HinweiseResponse,
    WocheKopierenEintragOut,
    WocheKopierenRequest,
    WocheKopierenResponse,
    WocheKopierenUebersprungenOut,
)
from app.services.planungstafel_service import PlanungstafelFehler
from tests.unit.planungstafel_assistent_fixtures import QUELLE, TENANT, ZIEL


def make_request(method="POST"):
    scope = {
        "type": "http", "method": method, "path": "/api/v1/planungstafel",
        "headers": [(b"user-agent", b"pytest")], "client": ("127.0.0.1", 12345),
        "query_string": b"", "server": ("testserver", 80), "scheme": "http",
    }
    return Request(scope)


def make_db():
    return SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock())


def antwort(dry_run=False):
    return WocheKopierenResponse(
        dry_run=dry_run, quell_von=QUELLE, ziel_von=ZIEL,
        uebernommen=[WocheKopierenEintragOut(
            quell_einsatz_id=uuid4(), name="Anna", datum=ZIEL, slot="tag", einsatz_id=uuid4(),
        )],
        uebersprungen=[WocheKopierenUebersprungenOut(
            quell_einsatz_id=uuid4(), name="Ben", datum=ZIEL, slot="tag",
            typ="abwesenheit", grund="Urlaub: Ben ist am 14.12.2026 abwesend",
        )],
    )


def test_routes():
    assert [(r.path, sorted(r.methods)) for r in mod.router.routes] == [
        ("/planungstafel/woche-kopieren", ["POST"]),
        ("/planungstafel/ersatzvorschlag", ["GET"]),
        ("/planungstafel/hinweise", ["GET"]),
    ]


@pytest.mark.asyncio
async def test_woche_kopieren_echtlauf_audit_und_commit(monkeypatch):
    db, audit = make_db(), SimpleNamespace(log=AsyncMock())
    antwort_ = antwort()
    monkeypatch.setattr(mod, "woche_kopieren", AsyncMock(return_value=antwort_))
    monkeypatch.setattr(mod, "AuditRepo", lambda session: audit)
    user = SimpleNamespace(user_id=uuid4())
    data = WocheKopierenRequest(quell_von=QUELLE, ziel_von=ZIEL, dry_run=False)

    result = await mod.create_woche_kopieren(
        make_request(), data, current_user=user, tenant_id=TENANT, db=db,
    )

    assert result is antwort_
    mod.woche_kopieren.assert_awaited_once()
    assert mod.woche_kopieren.await_args.kwargs["tenant_id"] == TENANT
    assert mod.woche_kopieren.await_args.kwargs["data"] is data
    log = audit.log.call_args.kwargs
    assert (log["aktion"], log["entitaet_typ"]) == ("woche_kopiert", "einsatz")
    assert log["entitaet_id"] == antwort_.uebernommen[0].einsatz_id
    assert (log["tenant_id"], log["user_id"]) == (TENANT, user.user_id)
    assert log["ip_adresse"] == "127.0.0.1"
    assert log["neuer_wert"] == {
        "quell_von": "2026-12-07", "ziel_von": "2026-12-14",
        "einsatz_ids": [str(antwort_.uebernommen[0].einsatz_id)],
        "uebersprungen": [{"name": "Ben", "datum": "2026-12-14", "typ": "abwesenheit"}],
    }
    db.commit.assert_awaited_once()
    db.rollback.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("dry_run", [True, False])
async def test_woche_kopieren_ohne_audit_wenn_nichts_gespeichert(monkeypatch, dry_run):
    db, audit = make_db(), SimpleNamespace(log=AsyncMock())
    leer = antwort(dry_run)
    if not dry_run:
        leer.uebernommen = []
    monkeypatch.setattr(mod, "woche_kopieren", AsyncMock(return_value=leer))
    monkeypatch.setattr(mod, "AuditRepo", lambda session: audit)

    result = await mod.create_woche_kopieren(
        make_request(),
        WocheKopierenRequest(quell_von=QUELLE, ziel_von=ZIEL, dry_run=dry_run),
        current_user=SimpleNamespace(user_id=uuid4()), tenant_id=TENANT, db=db,
    )

    assert result is leer
    audit.log.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_woche_kopieren_fehler_rollback(monkeypatch):
    db, audit = make_db(), SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(
        mod, "woche_kopieren",
        AsyncMock(side_effect=PlanungstafelFehler("Quellwoche und Zielwoche sind dieselbe Woche", 422)),
    )
    monkeypatch.setattr(mod, "AuditRepo", lambda session: audit)

    with pytest.raises(HTTPException) as exc:
        await mod.create_woche_kopieren(
            make_request(), WocheKopierenRequest(quell_von=QUELLE, ziel_von=QUELLE),
            current_user=SimpleNamespace(user_id=uuid4()), tenant_id=TENANT, db=db,
        )

    assert (exc.value.status_code, exc.value.detail) == (
        422, "Quellwoche und Zielwoche sind dieselbe Woche",
    )
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()
    audit.log.assert_not_awaited()


@pytest.mark.asyncio
async def test_ersatzvorschlag_durchreichen(monkeypatch):
    antwort_ = ErsatzVorschlagResponse(einsatz_id=uuid4(), konflikte=["Doppelbelegung"])
    service = AsyncMock(return_value=antwort_)
    monkeypatch.setattr(mod, "ersatzvorschlag", service)
    db = object()

    result = await mod.get_ersatzvorschlag(
        make_request("GET"), einsatz_id=antwort_.einsatz_id,
        current_user=SimpleNamespace(user_id=uuid4()), tenant_id=TENANT, db=db,
    )

    assert result is antwort_
    assert service.await_args.kwargs == {"tenant_id": TENANT, "einsatz_id": antwort_.einsatz_id}


@pytest.mark.asyncio
async def test_ersatzvorschlag_404(monkeypatch):
    monkeypatch.setattr(
        mod, "ersatzvorschlag",
        AsyncMock(side_effect=PlanungstafelFehler("Einsatz existiert nicht im Mandanten", 404)),
    )

    with pytest.raises(HTTPException) as exc:
        await mod.get_ersatzvorschlag(
            make_request("GET"), einsatz_id=uuid4(),
            current_user=SimpleNamespace(user_id=uuid4()), tenant_id=TENANT, db=object(),
        )

    assert (exc.value.status_code, exc.value.detail) == (404, "Einsatz existiert nicht im Mandanten")


@pytest.mark.asyncio
async def test_hinweise_durchreichen(monkeypatch):
    antwort_ = HinweiseResponse(von=ZIEL, bis=ZIEL)
    service = AsyncMock(return_value=antwort_)
    monkeypatch.setattr(mod, "hinweise_laden", service)

    result = await mod.get_hinweise(
        make_request("GET"), von=ZIEL, bis=ZIEL,
        current_user=SimpleNamespace(user_id=uuid4()), tenant_id=TENANT, db=object(),
    )

    assert result is antwort_
    assert service.await_args.kwargs == {"tenant_id": TENANT, "von": ZIEL, "bis": ZIEL}


@pytest.mark.asyncio
async def test_hinweise_422(monkeypatch):
    monkeypatch.setattr(
        mod, "hinweise_laden",
        AsyncMock(side_effect=PlanungstafelFehler("bis muss auf oder hinter von liegen", 422)),
    )

    with pytest.raises(HTTPException) as exc:
        await mod.get_hinweise(
            make_request("GET"), von=ZIEL, bis=ZIEL,
            current_user=SimpleNamespace(user_id=uuid4()), tenant_id=TENANT, db=object(),
        )

    assert exc.value.status_code == 422
