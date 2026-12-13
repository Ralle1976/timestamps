"""
Unit-Tests Zeitbuchungen-Router (MS 2): Start (201 + Namens-Anreicherung),
Listen- und Aktiv-Endpunkte mit Zugriffsregeln (fremder Mitarbeiter/
Auftrag nur ADMIN_ROLES).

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
from app.models.buchung_schemas import ZeitbuchungStartRequest

TENANT = uuid4()
USER = uuid4()
START = datetime(2026, 12, 8, 7, 0, tzinfo=timezone.utc)

MITARBEITER = SimpleNamespace(
    user_id=USER, mitarbeiter=SimpleNamespace(rolle="mitarbeiter")
)
ADMIN = SimpleNamespace(user_id=uuid4(), mitarbeiter=SimpleNamespace(rolle="admin"))


def make_request(method="GET"):
    """ECHTER starlette.Request (slowapi-Decorator prueft den Typ)."""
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
    """Mock fuer _name_maps-Queries: rows.all() -> [(id, name), ...]."""
    res = MagicMock()
    res.all.return_value = rows
    return res


def patch_router(monkeypatch, fake_service, repo_methods):
    """BuchungService/ZeitbuchungRepo/AuditRepo im Router-Modul ersetzen.
    Repo hat feste Defaults (leere Liste/None); Overrides in repo_methods
    muessen fertige AsyncMocks sein."""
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


# === Start (201) ========================================================


async def test_router_start_201(monkeypatch):
    b = buchung_obj()
    fake = SimpleNamespace(start_buchung=AsyncMock(return_value=[b]))
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=rows_result([(b.auftrag_id, "Baustelle A")])
    )
    repo, _audit = patch_router(monkeypatch, fake, {})
    result = await zb_mod.start_zeitbuchung(
        request=make_request("POST"),
        data=ZeitbuchungStartRequest(),
        current_user=MITARBEITER,
        tenant_id=TENANT,
        db=db,
    )
    assert result[0].auftrag_name == "Baustelle A"
    assert db.commit.await_count == 1
    repo.offene_buchung.assert_not_awaited()


# === Listen + Zugriffsregeln ============================================


async def test_router_list_fremd_mitarbeiter_403(monkeypatch):
    fake = SimpleNamespace()
    repo, _audit = patch_router(monkeypatch, fake, {})
    with pytest.raises(HTTPException) as exc:
        await zb_mod.list_zeitbuchungen(
            request=make_request(),
            mitarbeiter_id=uuid4(),  # fremd
            auftrag_id=None,
            limit=100,
            current_user=MITARBEITER,
            tenant_id=TENANT,
            db=AsyncMock(),
        )
    assert exc.value.status_code == 403
    repo.list_fuer_user.assert_not_awaited()


async def test_router_list_fremd_admin_ok(monkeypatch):
    b = buchung_obj(user_id=uuid4())
    fake = SimpleNamespace()
    repo, _audit = patch_router(
        monkeypatch, fake,
        {"list_fuer_user": AsyncMock(return_value=[b])},
    )
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=rows_result([(b.auftrag_id, "Baustelle A")])
    )
    result = await zb_mod.list_zeitbuchungen(
        request=make_request(),
        mitarbeiter_id=b.user_id,
        auftrag_id=None,
        limit=100,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=db,
    )
    assert len(result) == 1
    assert result[0].user_id == b.user_id


async def test_router_list_eigene_ok(monkeypatch):
    b = buchung_obj()
    fake = SimpleNamespace()
    repo, _audit = patch_router(
        monkeypatch, fake,
        {"list_fuer_user": AsyncMock(return_value=[b])},
    )
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=rows_result([(b.auftrag_id, "Baustelle A")])
    )
    result = await zb_mod.list_zeitbuchungen(
        request=make_request(),
        mitarbeiter_id=None,
        auftrag_id=None,
        limit=100,
        current_user=MITARBEITER,
        tenant_id=TENANT,
        db=db,
    )
    assert len(result) == 1
    kwargs = repo.list_fuer_user.await_args.kwargs
    assert kwargs["user_id"] == USER


async def test_router_list_auftrag_filter_403(monkeypatch):
    fake = SimpleNamespace()
    repo, _audit = patch_router(monkeypatch, fake, {})
    with pytest.raises(HTTPException) as exc:
        await zb_mod.list_zeitbuchungen(
            request=make_request(),
            mitarbeiter_id=None,
            auftrag_id=uuid4(),
            limit=100,
            current_user=MITARBEITER,
            tenant_id=TENANT,
            db=AsyncMock(),
        )
    assert exc.value.status_code == 403
    repo.list_fuer_auftrag.assert_not_awaited()


async def test_router_list_auftrag_filter_admin_ok(monkeypatch):
    b = buchung_obj()
    fake = SimpleNamespace()
    repo, _audit = patch_router(
        monkeypatch, fake,
        {"list_fuer_auftrag": AsyncMock(return_value=[b])},
    )
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=rows_result([(b.auftrag_id, "Baustelle A")])
    )
    result = await zb_mod.list_zeitbuchungen(
        request=make_request(),
        mitarbeiter_id=None,
        auftrag_id=b.auftrag_id,
        limit=100,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=db,
    )
    assert len(result) == 1
    assert result[0].auftrag_name == "Baustelle A"


# === Offene Buchung =====================================================


async def test_router_aktiv_happy(monkeypatch):
    b = buchung_obj()
    fake = SimpleNamespace()
    repo, _audit = patch_router(
        monkeypatch, fake, {"offene_buchung": AsyncMock(return_value=b)}
    )
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=rows_result([(b.auftrag_id, "Baustelle A")])
    )
    result = await zb_mod.aktive_zeitbuchungen(
        request=make_request(),
        mitarbeiter_id=None,
        current_user=MITARBEITER,
        tenant_id=TENANT,
        db=db,
    )
    assert len(result) == 1
    assert result[0].auftrag_name == "Baustelle A"
    repo.offene_buchung.assert_awaited_once()


async def test_router_aktiv_leer(monkeypatch):
    fake = SimpleNamespace()
    repo, _audit = patch_router(
        monkeypatch, fake, {"offene_buchung": AsyncMock(return_value=None)}
    )
    result = await zb_mod.aktive_zeitbuchungen(
        request=make_request(),
        mitarbeiter_id=None,
        current_user=MITARBEITER,
        tenant_id=TENANT,
        db=AsyncMock(),
    )
    assert result == []
