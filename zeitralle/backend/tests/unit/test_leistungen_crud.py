"""
Unit-Tests fuer Leistungen-CRUD (MS 2) — Router + AuftragsLeistungRepo.

Repo/DB gemockt wie in test_auftraege_crud.py (AsyncMock, kein Postgres).
Deckt ab: Tenant-Isolation (fremder Auftrag/Leistung => 404), Create/
Update/Soft-Delete, Duplicate-Name je Auftrag => 409, Standard-Leistung
(nur eine je Auftrag), stundensatz_entfernen-Logik, Admin-Only-Write
(Konvention: Require-Admin-Deps, Funktionsaufruf mit ADMIN-User).
"""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

import app.routers.leistungen as leistungen_mod
from app.models.buchung_schemas import (
    LeistungCreateRequest,
    LeistungUpdateRequest,
)
from app.repositories.auftrag_leistung_repo import AuftragsLeistungRepo

TENANT = uuid4()
ADMIN = SimpleNamespace(user_id=uuid4())


def make_request(method="GET", path="/api/v1/leistungen"):
    """ECHTER starlette.Request (slowapi-Decorator prueft den Typ)."""
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def auftrag_obj(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        name="Baustelle Musterstrasse",
        nummer="B-2026-01",
        status="aktiv",
        typ="kunde",
        is_active=True,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def leistung_obj(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        auftrag_id=uuid4(),
        name="Mauerbau",
        code=None,
        beschreibung=None,
        einheit="h",
        stundensatz=Decimal("45.00"),
        ist_standard=False,
        is_active=True,
        created_at=datetime(2026, 12, 8, 7, 0, 0),
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class Harness:
    def __init__(self, monkeypatch, repo, auftrag_repo=None):
        self.db = AsyncMock()
        self.repo = repo
        self.auftrag_repo = auftrag_repo or SimpleNamespace(get=AsyncMock(return_value=None))
        self.audit = SimpleNamespace(log=AsyncMock())
        monkeypatch.setattr(leistungen_mod, "AuftragsLeistungRepo", lambda session: repo)
        monkeypatch.setattr(leistungen_mod, "AuftragRepo", lambda session: self.auftrag_repo)
        monkeypatch.setattr(leistungen_mod, "AuditRepo", lambda session: self.audit)


# === Router: Create =====================================================


async def test_create_leistung_happy(monkeypatch):
    auftrag = auftrag_obj()
    repo = SimpleNamespace(
        get=AsyncMock(return_value=auftrag),
        loese_standard_auf=AsyncMock(),
        create=AsyncMock(
            side_effect=lambda **kw: leistung_obj(**{
                k: v for k, v in kw.items() if k != "tenant_id"
            })
        ),
    )
    h = Harness(monkeypatch, repo)
    h.auftrag_repo.get = AsyncMock(return_value=auftrag)

    result = await leistungen_mod.create_leistung(
        request=make_request("POST"),
        auftrag_id=auftrag.id,
        data=LeistungCreateRequest(
            name="Mauerbau", einheit="h", stundensatz=45.0, ist_standard=True
        ),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.name == "Mauerbau"
    assert result.stundensatz == 45.0
    kwargs = repo.create.await_args.kwargs
    assert kwargs["auftrag_id"] == auftrag.id
    assert kwargs["ist_standard"] is True
    repo.loese_standard_auf.assert_awaited_once()
    assert h.audit.log.await_args.kwargs["aktion"] == "create_leistung"
    h.db.commit.assert_awaited_once()


async def test_create_leistung_duplicate_name_409(monkeypatch):
    auftrag = auftrag_obj()
    repo = SimpleNamespace(
        get=AsyncMock(return_value=auftrag),
        loese_standard_auf=AsyncMock(),
        create=AsyncMock(
            side_effect=IntegrityError("INSERT", {}, Exception("duplicate key"))
        ),
    )
    h = Harness(monkeypatch, repo)
    h.auftrag_repo.get = AsyncMock(return_value=auftrag)

    with pytest.raises(HTTPException) as exc:
        await leistungen_mod.create_leistung(
            request=make_request("POST"),
            auftrag_id=auftrag.id,
            data=LeistungCreateRequest(name="Mauerbau"),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 409
    h.db.rollback.assert_awaited_once()
    h.db.commit.assert_not_awaited()


async def test_create_leistung_fremder_auftrag_404(monkeypatch):
    h = Harness(monkeypatch, SimpleNamespace(get=AsyncMock(return_value=uuid4())))
    h.auftrag_repo.get = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as exc:
        await leistungen_mod.create_leistung(
            request=make_request("POST"),
            auftrag_id=uuid4(),
            data=LeistungCreateRequest(name="X"),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


# === Router: List =======================================================


async def test_list_leistungen_tenant_scoped(monkeypatch):
    repo = SimpleNamespace(
        list=AsyncMock(return_value=[leistung_obj(), leistung_obj(name="Putz")]),
        get=AsyncMock(return_value=None),
    )
    h = Harness(monkeypatch, repo)
    h.auftrag_repo.get = AsyncMock(return_value=auftrag_obj())

    result = await leistungen_mod.list_leistungen(
        request=make_request(),
        auftrag_id=uuid4(),
        nur_aktive=True,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert len(result) == 2
    kwargs = repo.list.await_args.kwargs
    assert kwargs["tenant_id"] == TENANT
    assert kwargs["nur_aktive"] is True
    # Decimal -> Float-Mapping
    assert result[0].stundensatz == 45.0


async def test_list_leistungen_fremder_auftrag_404(monkeypatch):
    h = Harness(monkeypatch, SimpleNamespace(get=AsyncMock(return_value=None)))
    h.auftrag_repo.get = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as exc:
        await leistungen_mod.list_leistungen(
            request=make_request(),
            auftrag_id=uuid4(),
            nur_aktive=True,
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


# === Router: Update =====================================================


async def test_update_leistung_partial(monkeypatch):
    leistung = leistung_obj()
    repo = SimpleNamespace(
        get=AsyncMock(return_value=leistung),
        update=AsyncMock(return_value=leistung_obj(name="Neu")),
        loese_standard_auf=AsyncMock(),
    )
    h = Harness(monkeypatch, repo)

    result = await leistungen_mod.update_leistung(
        request=make_request("PATCH"),
        leistung_id=leistung.id,
        data=LeistungUpdateRequest(name="Neu"),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    kwargs = repo.update.await_args.kwargs
    assert kwargs["name"] == "Neu"
    assert kwargs["stundensatz_entfernen"] is False
    h.db.commit.assert_awaited_once()


async def test_update_leistung_stundensatz_entfernen(monkeypatch):
    """stundensatz explizit null im Request -> Satz wird entfernt."""
    leistung = leistung_obj()
    repo = SimpleNamespace(
        get=AsyncMock(return_value=leistung),
        update=AsyncMock(return_value=leistung_obj(stundensatz=None)),
        loese_standard_auf=AsyncMock(),
    )
    h = Harness(monkeypatch, repo)

    data = LeistungUpdateRequest(stundensatz=None)
    await leistungen_mod.update_leistung(
        request=make_request("PATCH"),
        leistung_id=leistung.id,
        data=data,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    kwargs = repo.update.await_args.kwargs
    assert kwargs["stundensatz_entfernen"] is True


async def test_update_leistung_fremde_leistung_404(monkeypatch):
    repo = SimpleNamespace(
        get=AsyncMock(return_value=None),
        update=AsyncMock(),
        loese_standard_auf=AsyncMock(),
    )
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await leistungen_mod.update_leistung(
            request=make_request("PATCH"),
            leistung_id=uuid4(),
            data=LeistungUpdateRequest(name="X"),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404
    repo.update.assert_not_awaited()


# === Router: Deactivate =================================================


async def test_deactivate_leistung_soft_delete(monkeypatch):
    leistung = leistung_obj()
    repo = SimpleNamespace(
        get=AsyncMock(return_value=leistung),
        soft_delete=AsyncMock(return_value=leistung_obj(is_active=False)),
    )
    h = Harness(monkeypatch, repo)

    result = await leistungen_mod.deactivate_leistung(
        request=make_request("DELETE"),
        leistung_id=leistung.id,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result is None  # 204
    kwargs = repo.soft_delete.await_args.kwargs
    assert kwargs["tenant_id"] == TENANT and kwargs["leistung_id"] == leistung.id
    h.db.commit.assert_awaited_once()
    assert h.audit.log.await_args.kwargs["aktion"] == "deactivate_leistung"


async def test_deactivate_leistung_fremde_404(monkeypatch):
    repo = SimpleNamespace(get=AsyncMock(return_value=None), soft_delete=AsyncMock())
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await leistungen_mod.deactivate_leistung(
            request=make_request("DELETE"),
            leistung_id=uuid4(),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404
    repo.soft_delete.assert_not_awaited()


# === Repo: Tenant-Scoping ===============================================


def mock_result(scalars=None, scalar=None):
    res = MagicMock()
    res.scalar_one_or_none.return_value = scalar
    res.scalars.return_value.all.return_value = scalars or []
    return res


async def test_repo_queries_filtern_tenant():
    session = AsyncMock()
    session.execute = AsyncMock(return_value=mock_result())

    repo = AuftragsLeistungRepo(session)
    await repo.list(tenant_id=TENANT, auftrag_id=uuid4())
    await repo.get(tenant_id=TENANT, leistung_id=uuid4())

    for call in session.execute.await_args_list:
        stmt = str(call.args[0])
        assert "tenant_id" in stmt
        assert "auftrag_leistungen" in stmt
