"""
Unit-Tests fuer Auftraege-CRUD (D3) — Router + AuftragRepo.

Repo/DB gemockt wie in test_arbzg_service.py (AsyncMock, kein Postgres).
Deckt ab: Tenant-Isolation (fremder Auftrag => 404), Create/Update/
Status/Soft-Delete, kolonne_id-Validierung (AUF-023), Duplicate-Nummer
=> 409, Status-Werte laut DB-Constraint, Decimal->Float-Mapping und
ehrliches 501 bei Stats.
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

import app.routers.auftraege as auftraege_mod
from app.models.schemas import AuftragCreateRequest
from app.repositories.auftrag_repo import AuftragRepo

TENANT = uuid4()
ADMIN = SimpleNamespace(user_id=uuid4())


def make_request(method="GET", path="/api/v1/auftraege"):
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
        name="Baustelle Musterstrasse",
        nummer="B-2026-01",
        beschreibung=None,
        kunde=None,
        adresse=None,
        start_datum=None,
        ende_datum=None,
        status="aktiv",
        budget_stunden=Decimal("100.00"),
        is_active=True,
        created_at=datetime(2026, 11, 19, 8, 0, 0),
        kolonne_id=None,
        typ="kunde",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def kolonne_obj(**overrides):
    base = dict(id=uuid4(), tenant_id=TENANT, name="Kolonne A", is_active=True)
    base.update(overrides)
    return SimpleNamespace(**base)


def fake_repo():
    return SimpleNamespace(
        list=AsyncMock(return_value=[]),
        get=AsyncMock(return_value=None),
        create=AsyncMock(side_effect=lambda **kw: auftrag_obj(**{
            k: v for k, v in kw.items() if k != "tenant_id"
        })),
        update=AsyncMock(return_value=None),
        set_status=AsyncMock(return_value=None),
        soft_delete=AsyncMock(return_value=None),
        get_kolonne=AsyncMock(return_value=None),
    )


class Harness:
    def __init__(self, monkeypatch, repo):
        self.db = AsyncMock()
        self.repo = repo
        self.audit = SimpleNamespace(log=AsyncMock())
        monkeypatch.setattr(auftraege_mod, "AuftragRepo", lambda session: repo)
        monkeypatch.setattr(auftraege_mod, "AuditRepo", lambda session: self.audit)


# === Router: Create =================================================     


async def test_create_auftrag_mit_kolonne(monkeypatch):
    repo = fake_repo()
    kolonne_id = uuid4()
    repo.get_kolonne = AsyncMock(return_value=kolonne_obj(id=kolonne_id))
    h = Harness(monkeypatch, repo)

    result = await auftraege_mod.create_auftrag(
        request=make_request("POST"),
        data=AuftragCreateRequest(
            name="Baustelle Nord", nummer="B-2026-02", budget_stunden=50.5,
            kolonne_id=kolonne_id,
        ),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    # AUF-023: Zuweisung durchgereicht und zurueckgemappt
    assert result.kolonne_id == kolonne_id
    kwargs = repo.create.await_args.kwargs
    assert kwargs["kolonne_id"] == kolonne_id
    assert kwargs["budget_stunden"] == Decimal("50.5")
    assert h.audit.log.await_args.kwargs["aktion"] == "create_auftrag"
    h.db.commit.assert_awaited_once()


async def test_create_auftrag_kolonne_fremder_tenant_400(monkeypatch):
    repo = fake_repo()
    repo.get_kolonne = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.create_auftrag(
            request=make_request("POST"),
            data=AuftragCreateRequest(name="X", kolonne_id=uuid4()),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 400
    repo.create.assert_not_awaited()


async def test_create_auftrag_duplicate_nummer_409(monkeypatch):
    repo = fake_repo()
    repo.create = AsyncMock(
        side_effect=IntegrityError("INSERT", {}, Exception("duplicate key"))
    )
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.create_auftrag(
            request=make_request("POST"),
            data=AuftragCreateRequest(name="X", nummer="DUP"),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 409
    h.db.rollback.assert_awaited_once()
    h.db.commit.assert_not_awaited()


# === Router: Read / Tenant-Isolation ===================================     


async def test_list_auftraege_tenant_scoped_mit_filter(monkeypatch):
    repo = fake_repo()
    repo.list = AsyncMock(return_value=[auftrag_obj()])
    h = Harness(monkeypatch, repo)

    result = await auftraege_mod.list_auftraege(
        request=make_request(),
        is_active=True,
        status_filter="aktiv",
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    kwargs = repo.list.await_args.kwargs
    assert kwargs["tenant_id"] == TENANT
    assert kwargs["is_active"] is True
    assert kwargs["status_filter"] == "aktiv"
    # Decimal -> Float-Mapping fuer das Response-Schema
    assert result[0].budget_stunden == 100.0


async def test_list_auftraege_invalid_status_422(monkeypatch):
    h = Harness(monkeypatch, fake_repo())

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.list_auftraege(
            request=make_request(),
            is_active=None,
            status_filter="offen",  # existiert nicht im DB-Constraint
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 422


async def test_get_auftrag_fremder_tenant_404(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.get_auftrag(
            request=make_request(),
            auftrag_id=uuid4(),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


async def test_get_auftrag_liefert_kolonne_id(monkeypatch):
    repo = fake_repo()
    kolonne_id = uuid4()
    repo.get = AsyncMock(return_value=auftrag_obj(kolonne_id=kolonne_id))
    h = Harness(monkeypatch, repo)

    result = await auftraege_mod.get_auftrag(
        request=make_request(),
        auftrag_id=uuid4(),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.kolonne_id == kolonne_id


# === Router: Update / Status / Soft-Delete =============================     


async def test_update_auftrag_setzt_kolonne(monkeypatch):
    repo = fake_repo()
    a = auftrag_obj()
    kolonne_id = uuid4()
    repo.get = AsyncMock(return_value=a)
    repo.get_kolonne = AsyncMock(return_value=kolonne_obj(id=kolonne_id))
    repo.update = AsyncMock(return_value=auftrag_obj(kolonne_id=kolonne_id))
    h = Harness(monkeypatch, repo)

    result = await auftraege_mod.update_auftrag(
        request=make_request("PATCH"),
        auftrag_id=a.id,
        data=AuftragCreateRequest(name="Neu", kolonne_id=kolonne_id),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    kwargs = repo.update.await_args.kwargs
    assert kwargs["kolonne_id"] == kolonne_id
    assert kwargs["kolonne_setzen"] is True
    assert result.kolonne_id == kolonne_id
    assert h.audit.log.await_args.kwargs["alt_wert"]["kolonne_id"] is None


async def test_update_auftrag_fremder_tenant_404(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.update_auftrag(
            request=make_request("PATCH"),
            auftrag_id=uuid4(),
            data=AuftragCreateRequest(name="X"),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


async def test_update_auftrag_status_valid_transition(monkeypatch):
    repo = fake_repo()
    a = auftrag_obj(status="aktiv")
    repo.get = AsyncMock(return_value=a)
    repo.set_status = AsyncMock(return_value=auftrag_obj(status="abgeschlossen"))
    h = Harness(monkeypatch, repo)

    result = await auftraege_mod.update_auftrag_status(
        request=make_request("PATCH"),
        auftrag_id=a.id,
        new_status="abgeschlossen",
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.status == "abgeschlossen"
    kwargs = h.audit.log.await_args.kwargs
    assert kwargs["alt_wert"] == {"status": "aktiv"}
    assert kwargs["neuer_wert"] == {"status": "abgeschlossen"}


async def test_update_auftrag_status_invalid_422(monkeypatch):
    h = Harness(monkeypatch, fake_repo())

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.update_auftrag_status(
            request=make_request("PATCH"),
            auftrag_id=uuid4(),
            new_status="offen",  # laut DB-Constraint ungueltig
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 422


async def test_update_auftrag_status_not_found_404(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.update_auftrag_status(
            request=make_request("PATCH"),
            auftrag_id=uuid4(),
            new_status="pausiert",
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


async def test_deactivate_auftrag_soft_delete(monkeypatch):
    repo = fake_repo()
    a = auftrag_obj()
    repo.get = AsyncMock(return_value=a)
    repo.soft_delete = AsyncMock(return_value=auftrag_obj(is_active=False))
    h = Harness(monkeypatch, repo)

    result = await auftraege_mod.deactivate_auftrag(
        request=make_request("DELETE"),
        auftrag_id=a.id,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result is None  # 204
    kwargs = repo.soft_delete.await_args.kwargs
    assert kwargs["tenant_id"] == TENANT and kwargs["auftrag_id"] == a.id
    h.db.commit.assert_awaited_once()


# === Router: MS 2 interner Sammelauftrag-Schutz ========================


async def test_deactivate_interner_auftrag_422(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=auftrag_obj(typ="intern"))
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.deactivate_auftrag(
            request=make_request("DELETE"),
            auftrag_id=uuid4(),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 422
    repo.soft_delete.assert_not_awaited()
    h.db.commit.assert_not_awaited()


async def test_status_aendern_interner_auftrag_422(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=auftrag_obj(typ="intern", status="aktiv"))
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.update_auftrag_status(
            request=make_request("PATCH"),
            auftrag_id=uuid4(),
            new_status="archiviert",
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 422
    repo.set_status.assert_not_awaited()


async def test_status_interner_auftrag_bleibt_aktiv_ok(monkeypatch):
    """typ='intern' mit new_status='aktiv' ist erlaubt (No-Op-Update)."""
    repo = fake_repo()
    a = auftrag_obj(typ="intern", status="aktiv")
    repo.get = AsyncMock(return_value=a)
    repo.set_status = AsyncMock(return_value=a)
    h = Harness(monkeypatch, repo)

    result = await auftraege_mod.update_auftrag_status(
        request=make_request("PATCH"),
        auftrag_id=a.id,
        new_status="aktiv",
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.typ == "intern"


# === Router: Stats bleibt ehrlich ======================================     


async def test_stats_bleibt_ehrliches_501(monkeypatch):
    h = Harness(monkeypatch, fake_repo())

    with pytest.raises(HTTPException) as exc:
        await auftraege_mod.get_auftrag_stats(
            request=make_request(),
            auftrag_id=uuid4(),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 501


# === Repo: Tenant-Scoping ==============================================     


def mock_result(scalars=None, scalar=None):
    res = MagicMock()
    res.scalar_one_or_none.return_value = scalar
    res.scalars.return_value.all.return_value = scalars or []
    return res


async def test_repo_queries_filtern_tenant():
    session = AsyncMock()
    session.execute = AsyncMock(return_value=mock_result())

    repo = AuftragRepo(session)
    await repo.list(tenant_id=TENANT)
    await repo.get(tenant_id=TENANT, auftrag_id=uuid4())

    for call in session.execute.await_args_list:
        stmt = str(call.args[0])
        assert "tenant_id" in stmt
        assert "auftraege" in stmt
