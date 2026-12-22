"""Identical shift assignment replaces the storniert row, and a uniqueness
collision the database reports late ends in 409 on both write routes
(GitHub #232).

Router with a mocked service, like test_schichtplan_router.py, plus the
swap read that locks its row, so that of two parallel swaps only the first
one wins. The real PostgreSQL - replacement, swap forward and back, swap
collision and the races between two requests - is covered in
tests/integration/test_schichtplan_ersetzung.py.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

import app.routers.schichtplan as sp_mod
from app.models.schichtplan_schemas import (
    SchichtTauschRequest,
    SchichtZuordnungRequest,
)
from app.repositories.schichtplan_repo import SchichtplanRepo
from app.services.schichtplan_service import SchichtplanService
from tests.unit.test_schichtplan_router import (
    ADMIN, TENANT, Harness, make_request, zuordnung_obj,
)

INDEX = "unique_schicht_zuordnung_aktiv_tenant_user_tag_def"
MELDUNG = "bereits zugeordnet"


def _kollision(constraint=INDEX):
    return IntegrityError(
        "INSERT INTO schicht_zuordnungen", {},
        Exception(f'duplicate key value violates unique constraint "{constraint}"'),
    )


def _zuordnung_request(schicht_definition_id=None):
    return SchichtZuordnungRequest(
        user_id=uuid4(), datum=date(2031, 3, 3), schicht_definition_id=schicht_definition_id,
    )


# === Storno-Replace ==========================================================


@pytest.mark.asyncio
async def test_ersetzt_vorgaenger_mit_hinweis(monkeypatch):
    vorgaenger = uuid4()
    gespeichert = zuordnung_obj(schicht_definition_id=uuid4())
    service = AsyncMock()
    service.zuordnung_speichern = AsyncMock(return_value=(gespeichert, [], vorgaenger))
    h = Harness(monkeypatch, service=service)
    data = SchichtZuordnungRequest(
        user_id=gespeichert.user_id, datum=gespeichert.datum,
        schicht_definition_id=gespeichert.schicht_definition_id, grund="Erneut geplant",
    )

    result = await sp_mod.create_zuordnung(
        make_request("POST"), data, current_user=ADMIN, tenant_id=TENANT, db=h.db,
    )

    assert result["id"] == gespeichert.id
    assert result["ersetzt_zuordnung_id"] == vorgaenger
    audit = h.audit.log.call_args.kwargs
    assert audit["aktion"] == "create_schicht_zuordnung"
    assert audit["alt_wert"] == {
        "zuordnung_id": str(vorgaenger), "aktion": "storniert_durch_ersetzung",
    }
    assert audit["neuer_wert"]["grund"] == "Erneut geplant"
    assert "force" not in audit["neuer_wert"]
    h.db.commit.assert_awaited_once()


# === Kollision, die erst die Datenbank meldet ================================


def _nach_kollision(h, exc):
    assert exc.value.status_code == 409
    assert MELDUNG in exc.value.detail
    h.db.rollback.assert_awaited_once()
    h.db.commit.assert_not_awaited()
    h.audit.log.assert_not_called()


@pytest.mark.asyncio
async def test_zuordnung_kollision_409_ohne_spur(monkeypatch):
    service = AsyncMock()
    service.zuordnung_speichern = AsyncMock(side_effect=_kollision())
    h = Harness(monkeypatch, service=service)

    with pytest.raises(HTTPException) as exc:
        await sp_mod.create_zuordnung(
            make_request("POST"), _zuordnung_request(uuid4()),
            current_user=ADMIN, tenant_id=TENANT, db=h.db,
        )

    _nach_kollision(h, exc)


@pytest.mark.asyncio
async def test_tausch_kollision_409_ohne_spur(monkeypatch):
    service = AsyncMock()
    service.tauschen = AsyncMock(side_effect=_kollision())
    h = Harness(monkeypatch, service=service)
    data = SchichtTauschRequest(zuordnung_id=uuid4(), neuer_user_id=uuid4())

    with pytest.raises(HTTPException) as exc:
        await sp_mod.tausche_schicht(
            make_request("POST"), data, current_user=ADMIN, tenant_id=TENANT, db=h.db,
        )

    _nach_kollision(h, exc)


@pytest.mark.asyncio
async def test_fremder_integrity_fehler_bleibt_sichtbar(monkeypatch):
    service = AsyncMock()
    service.zuordnung_speichern = AsyncMock(
        side_effect=_kollision("schicht_zuordnungen_user_id_fkey")
    )
    h = Harness(monkeypatch, service=service)

    with pytest.raises(IntegrityError):
        await sp_mod.create_zuordnung(
            make_request("POST"), _zuordnung_request(uuid4()),
            current_user=ADMIN, tenant_id=TENANT, db=h.db,
        )

    h.db.rollback.assert_awaited_once()
    h.db.commit.assert_not_awaited()


# === Tausch: nur der erste gewinnt ============================================


@pytest.mark.asyncio
async def test_tausch_nutzt_die_gesperrte_abfrage(monkeypatch):
    """The swap reads its original through the one read that locks the row.
    A second swap of the same row waits and then finds it storniert - not a
    second active line."""
    original = zuordnung_obj(schicht_definition_id=uuid4())
    repo = SimpleNamespace(
        get_zuordnung=AsyncMock(return_value=original),
        create_zuordnung=AsyncMock(side_effect=lambda zeile: zeile),
    )
    service = SchichtplanService(AsyncMock())
    monkeypatch.setattr(service, "repo", repo)
    monkeypatch.setattr(service, "_guards_fuer", AsyncMock(return_value=()))
    neuer = uuid4()

    gespeichert, _ = await service.tauschen(
        tenant_id=TENANT, zuordnung_id=original.id, neuer_user_id=neuer,
        actor_id=ADMIN.user_id,
    )

    repo.get_zuordnung.assert_awaited_once_with(tenant_id=TENANT, zuordnung_id=original.id)
    assert original.is_storniert
    assert (gespeichert.user_id, gespeichert.tausch_partner) == (neuer, original.user_id)


@pytest.mark.asyncio
async def test_gesperrte_abfrage_haelt_die_zeile():
    db = AsyncMock()
    db.execute.return_value = SimpleNamespace(scalar_one_or_none=lambda: None)

    await SchichtplanRepo(db).get_zuordnung(tenant_id=TENANT, zuordnung_id=uuid4())

    sql = str(db.execute.await_args.args[0])
    assert "schicht_zuordnungen.tenant_id = " in sql
    assert sql.endswith("FOR UPDATE")
