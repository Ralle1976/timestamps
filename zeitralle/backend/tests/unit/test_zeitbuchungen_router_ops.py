"""
Unit-Tests Zeitbuchungen-Router Ops (MS 2): Beenden, Notiz und Storno
mit atomarem Audit-Eintrag; BuchungError -> rollback + HTTP-Status.

Router-Funktionen werden DIREKT aufgerufen (Muster test_auftraege_crud.py).
"""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.zeitbuchungen as zb_mod
from app.models.buchung_schemas import (
    ZeitbuchungBeendenRequest,
    ZeitbuchungNotizUpdate,
    ZeitbuchungStartRequest,
)
from app.services.buchung_service import BuchungError

TENANT = uuid4()
USER = uuid4()
START = datetime(2026, 12, 8, 7, 0, tzinfo=timezone.utc)

MITARBEITER = SimpleNamespace(
    user_id=USER, mitarbeiter=SimpleNamespace(rolle="mitarbeiter")
)
ADMIN = SimpleNamespace(user_id=uuid4(), mitarbeiter=SimpleNamespace(rolle="admin"))


def make_request(method="GET"):
    scope = {
        "type": "http",
        "method": method,
        "path": "/api/v1/zeitbuchungen",
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def buchung_obj(**overrides):
    base = dict(
        id=uuid4(), tenant_id=TENANT, user_id=USER,
        auftrag_id=uuid4(), auftrag_leistung_id=None,
        zeiteintrag_id=None, kolonne_id=None,
        start_zeit=START, end_zeit=None,
        notiz=None, is_storniert=False,
        created_at=START,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def rows_result(rows):
    res = MagicMock()
    res.all.return_value = rows
    return res


def patch_router(monkeypatch, fake_service, repo_methods):
    """Repo hat feste Defaults; Overrides muessen fertige AsyncMocks sein."""
    monkeypatch.setattr(
        zb_mod, "BuchungService", MagicMock(return_value=fake_service)
    )
    repo = SimpleNamespace(
        list_fuer_user=AsyncMock(return_value=[]),
        list_fuer_auftrag=AsyncMock(return_value=[]),
        offene_buchung=AsyncMock(return_value=None),
    )
    for key, val in repo_methods.items():
        setattr(repo, key, val)
    monkeypatch.setattr(zb_mod, "ZeitbuchungRepo", MagicMock(return_value=repo))
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(zb_mod, "AuditRepo", MagicMock(return_value=audit))
    return repo, audit


# === Beenden ============================================================


async def test_router_beenden_happy(monkeypatch):
    b = buchung_obj(end_zeit=datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc))
    fake = SimpleNamespace(beenden_buchung=AsyncMock(return_value=b))
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=rows_result([(b.auftrag_id, "Baustelle A")])
    )
    _repo, audit = patch_router(monkeypatch, fake, {})
    result = await zb_mod.beende_zeitbuchung(
        request=make_request("PATCH"),
        buchung_id=b.id,
        data=ZeitbuchungBeendenRequest(),
        current_user=MITARBEITER,
        tenant_id=TENANT,
        db=db,
    )
    assert result.end_zeit is not None
    assert audit.log.await_args.kwargs["aktion"] == "beende_zeitbuchung"
    assert db.commit.await_count == 1


async def test_router_beenden_buchung_error_409(monkeypatch):
    fake = SimpleNamespace(
        beenden_buchung=AsyncMock(side_effect=BuchungError("schon zu", 409))
    )
    db = AsyncMock()
    _repo, _audit = patch_router(monkeypatch, fake, {})
    with pytest.raises(HTTPException) as exc:
        await zb_mod.beende_zeitbuchung(
            request=make_request("PATCH"),
            buchung_id=uuid4(),
            data=ZeitbuchungBeendenRequest(),
            current_user=MITARBEITER,
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 409
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()


# === Notiz ==============================================================


async def test_router_notiz_happy(monkeypatch):
    b = buchung_obj(notiz="neu")
    fake = SimpleNamespace(aktualisiere_notiz=AsyncMock(return_value=b))
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=rows_result([(b.auftrag_id, "Baustelle A")])
    )
    _repo, audit = patch_router(monkeypatch, fake, {})
    result = await zb_mod.update_zeitbuchung_notiz(
        request=make_request("PATCH"),
        buchung_id=b.id,
        data=ZeitbuchungNotizUpdate(notiz="neu"),
        current_user=MITARBEITER,
        tenant_id=TENANT,
        db=db,
    )
    assert result.notiz == "neu"
    assert audit.log.await_args.kwargs["aktion"] == "update_zeitbuchung_notiz"
    assert db.commit.await_count == 1


# === Storno (GoBD) ======================================================


async def test_router_storno_happy(monkeypatch):
    b = buchung_obj()
    fake = SimpleNamespace(storno_buchung=AsyncMock(return_value=b))
    db = AsyncMock()
    _repo, audit = patch_router(monkeypatch, fake, {})
    result = await zb_mod.storno_zeitbuchung(
        request=make_request("DELETE"),
        buchung_id=b.id,
        grund="Falsch gebucht, Korrektur folgt",
        current_user=ADMIN,
        tenant_id=TENANT,
        db=db,
    )
    assert result is None  # 204
    kwargs = audit.log.await_args.kwargs
    assert kwargs["aktion"] == "storno_zeitbuchung"
    assert kwargs["entitaet_id"] == b.id
    assert kwargs["neuer_wert"]["storno_grund"] == "Falsch gebucht, Korrektur folgt"
    assert db.commit.await_count == 1


async def test_router_storno_buchung_error_409(monkeypatch):
    fake = SimpleNamespace(
        storno_buchung=AsyncMock(
            side_effect=BuchungError("bereits storniert", 409)
        )
    )
    db = AsyncMock()
    _repo, _audit = patch_router(monkeypatch, fake, {})
    with pytest.raises(HTTPException) as exc:
        await zb_mod.storno_zeitbuchung(
            request=make_request("DELETE"),
            buchung_id=uuid4(),
            grund="Zweites Storno ist unzulaessig",
            current_user=ADMIN,
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 409
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()


# === Transaktions-Sicherheit ============================================


async def test_router_start_persist_fehler_rollback(monkeypatch):
    """Nicht-BuchungError (z.B. DB-Fehler) -> rollback + Propagation."""
    fake = SimpleNamespace(
        start_buchung=AsyncMock(side_effect=RuntimeError("db down"))
    )
    db = AsyncMock()
    _repo, _audit = patch_router(monkeypatch, fake, {})
    with pytest.raises(RuntimeError):
        await zb_mod.start_zeitbuchung(
            request=make_request("POST"),
            data=ZeitbuchungStartRequest(),
            current_user=MITARBEITER,
            tenant_id=TENANT,
            db=db,
        )
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()
