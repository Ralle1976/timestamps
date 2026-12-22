"""
Unit-Tests fuer Kolonnen-CRUD (D3) — Router + KolonneRepo.

Repo/DB gemockt wie in test_arbzg_service.py / test_ist_abgleich.py
(AsyncMock, kein Postgres). Router-Funktionen werden direkt aufgerufen;
slowapi verlangt dafuer echte starlette.Requests (Scope konstruiert).
Deckt ab: Tenant-Isolation (fremde Kolonne => 404), Create/Update/
Soft-Delete, Mitglieder zuweisen/entfernen, Kolonnenfuehrer-Validierung,
Umlaut-Mapping kolonnenführer_id (Schema) vs kolonnenfuehrer_id (ORM),
Haupt-Kolonnen-Sync auf mitarbeiter.kolonne_id (Legacy, ORG-014).
"""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.kolonnen as kolonnen_mod
from app.models.schemas import KolonneCreateRequest, KolonneMitgliedAddRequest
from app.repositories.kolonne_repo import (
    KolonneRepo,
    MitgliedschaftExistiertError,
)

TENANT = uuid4()
ADMIN = SimpleNamespace(user_id=uuid4())


def make_request(method="GET", path="/api/v1/kolonnen"):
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


def kolonne_obj(**overrides):
    base = dict(
        id=uuid4(),
        name="Kolonne A",
        beschreibung=None,
        kolonnenfuehrer_id=None,
        is_active=True,
        created_at=datetime(2026, 11, 19, 8, 0, 0),
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def mitglied_obj(**overrides):
    base = dict(
        id=uuid4(),
        kolonne_id=uuid4(),
        user_id=uuid4(),
        rolle="mitglied",
        ist_haupt=False,
        gueltig_von=None,
        gueltig_bis=None,
        created_at=datetime(2026, 11, 19, 8, 0, 0),
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def fake_repo():
    return SimpleNamespace(
        list=AsyncMock(return_value=[]),
        get=AsyncMock(return_value=None),
        create=AsyncMock(side_effect=lambda **kw: kolonne_obj(**{
            k: v for k, v in kw.items() if k != "tenant_id"
        })),
        update=AsyncMock(return_value=None),
        soft_delete=AsyncMock(return_value=None),
        list_mitglieder=AsyncMock(return_value=[]),
        get_mitgliedschaft=AsyncMock(return_value=None),
        add_mitglied=AsyncMock(side_effect=lambda **kw: mitglied_obj(**{
            k: v for k, v in kw.items() if k != "tenant_id"
        })),
        remove_mitglied=AsyncMock(return_value=(mitglied_obj(), False)),
        get_mitarbeiter=AsyncMock(return_value=None),
    )


class Harness:
    """Router-Call mit gemocktem Repo + Audit, db als AsyncMock."""

    def __init__(self, monkeypatch, repo):
        self.db = AsyncMock()
        self.repo = repo
        self.audit = SimpleNamespace(log=AsyncMock())
        monkeypatch.setattr(
            kolonnen_mod, "KolonneRepo", lambda session: repo
        )
        monkeypatch.setattr(
            kolonnen_mod, "AuditRepo", lambda session: self.audit
        )


# === Router: Create =================================================     


async def test_create_kolonne_mit_fuehrer_und_umlaut_mapping(monkeypatch):
    repo = fake_repo()
    fuehrer_id = uuid4()
    repo.get_mitarbeiter = AsyncMock(
        return_value=SimpleNamespace(id=fuehrer_id, name="Chefin", kolonne_id=None)
    )
    h = Harness(monkeypatch, repo)

    result = await kolonnen_mod.create_kolonne(
        request=make_request("POST"),
        data=KolonneCreateRequest(name="Kolonne A", kolonnenführer_id=fuehrer_id),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )

    # Umlaut-Mapping: Schema-Feld kolonnenführer_id <- ORM kolonnenfuehrer_id
    assert result.kolonnenführer_id == fuehrer_id
    repo.create.assert_awaited_once()
    assert repo.create.await_args.kwargs["kolonnenfuehrer_id"] == fuehrer_id
    # Fuehrer bekommt automatisch eine Haupt-Mitgliedschaft (Legacy-Sync)
    repo.add_mitglied.assert_awaited_once()
    kwargs = repo.add_mitglied.await_args.kwargs
    assert kwargs["rolle"] == "fuehrer"
    assert kwargs["ist_haupt"] is True
    assert kwargs["user_id"] == fuehrer_id
    assert h.audit.log.await_args.kwargs["aktion"] == "create_kolonne"
    h.db.commit.assert_awaited_once()


async def test_create_kolonne_fuehrer_fremder_tenant_400(monkeypatch):
    repo = fake_repo()
    repo.get_mitarbeiter = AsyncMock(return_value=None)  # nicht im Tenant
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await kolonnen_mod.create_kolonne(
            request=make_request("POST"),
            data=KolonneCreateRequest(name="Kolonne A", kolonnenführer_id=uuid4()),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 400
    repo.create.assert_not_awaited()
    h.db.commit.assert_not_awaited()


async def test_create_kolonne_ohne_fuehrer_ohne_mitgliedschaft(monkeypatch):
    repo = fake_repo()
    h = Harness(monkeypatch, repo)

    result = await kolonnen_mod.create_kolonne(
        request=make_request("POST"),
        data=KolonneCreateRequest(name="Kolonne B"),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.kolonnenführer_id is None
    repo.add_mitglied.assert_not_awaited()
    h.db.commit.assert_awaited_once()


# === Router: Read / Tenant-Isolation ===================================     


async def test_list_kolonnen_tenant_scoped(monkeypatch):
    repo = fake_repo()
    repo.list = AsyncMock(return_value=[kolonne_obj(name="K1"), kolonne_obj(name="K2")])
    h = Harness(monkeypatch, repo)

    result = await kolonnen_mod.list_kolonnen(
        request=make_request(),
        is_active=True,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert [r.name for r in result] == ["K1", "K2"]
    kwargs = repo.list.await_args.kwargs
    assert kwargs["tenant_id"] == TENANT
    assert kwargs["is_active"] is True


async def test_get_kolonne_fremder_tenant_404(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await kolonnen_mod.get_kolonne(
            request=make_request(),
            kolonne_id=uuid4(),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


async def test_get_kolonne_liefert_mitglieder(monkeypatch):
    repo = fake_repo()
    k = kolonne_obj()
    m = mitglied_obj(kolonne_id=k.id, rolle="fuehrer", ist_haupt=True)
    repo.get = AsyncMock(return_value=k)
    repo.list_mitglieder = AsyncMock(return_value=[(m, "Chefin")])
    h = Harness(monkeypatch, repo)

    result = await kolonnen_mod.get_kolonne(
        request=make_request(),
        kolonne_id=k.id,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.mitglieder is not None and len(result.mitglieder) == 1
    assert result.mitglieder[0].name == "Chefin"
    assert result.mitglieder[0].rolle == "fuehrer"


# === Router: Update / Soft-Delete ======================================     


async def test_update_kolonne_audit_alt_neu(monkeypatch):
    repo = fake_repo()
    k_alt = kolonne_obj(name="Alt")
    repo.get = AsyncMock(return_value=k_alt)
    repo.update = AsyncMock(return_value=kolonne_obj(name="Neu"))
    h = Harness(monkeypatch, repo)

    result = await kolonnen_mod.update_kolonne(
        request=make_request("PATCH"),
        kolonne_id=k_alt.id,
        data=KolonneCreateRequest(name="Neu"),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.name == "Neu"
    kwargs = h.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "update_kolonne"
    assert kwargs["alt_wert"]["name"] == "Alt"
    assert kwargs["neuer_wert"]["name"] == "Neu"
    h.db.commit.assert_awaited_once()


async def test_update_kolonne_fremder_tenant_404(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await kolonnen_mod.update_kolonne(
            request=make_request("PATCH"),
            kolonne_id=uuid4(),
            data=KolonneCreateRequest(name="X"),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


async def test_deactivate_kolonne_soft_delete(monkeypatch):
    repo = fake_repo()
    k = kolonne_obj()
    repo.get = AsyncMock(return_value=k)
    repo.soft_delete = AsyncMock(return_value=kolonne_obj(is_active=False))
    h = Harness(monkeypatch, repo)

    result = await kolonnen_mod.deactivate_kolonne(
        request=make_request("DELETE"),
        kolonne_id=k.id,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result is None  # 204
    kwargs = repo.soft_delete.await_args.kwargs
    assert kwargs["tenant_id"] == TENANT and kwargs["kolonne_id"] == k.id
    assert h.audit.log.await_args.kwargs["neuer_wert"] == {"is_active": False}
    h.db.commit.assert_awaited_once()


# === Router: Mitglieder =================================================     


async def test_add_member_valide_und_audit(monkeypatch):
    repo = fake_repo()
    k = kolonne_obj()
    repo.get = AsyncMock(return_value=k)
    repo.get_mitarbeiter = AsyncMock(
        return_value=SimpleNamespace(id=uuid4(), name="Max", kolonne_id=None)
    )
    h = Harness(monkeypatch, repo)
    user_id = repo.get_mitarbeiter.return_value.id

    result = await kolonnen_mod.add_kolonne_member(
        request=make_request("POST"),
        kolonne_id=k.id,
        data=KolonneMitgliedAddRequest(user_id=user_id, rolle="mitglied"),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result.user_id == user_id
    assert result.name == "Max"  # Name aus dem Mitarbeiter-Join
    kwargs = repo.add_mitglied.await_args.kwargs
    assert kwargs["rolle"] == "mitglied"
    assert kwargs["ist_haupt"] is False
    assert h.audit.log.await_args.kwargs["entitaet_typ"] == "kolonne_mitglied"
    h.db.commit.assert_awaited_once()


async def test_add_member_duplicate_409(monkeypatch):
    repo = fake_repo()
    k = kolonne_obj()
    repo.get = AsyncMock(return_value=k)
    user_id = uuid4()
    repo.get_mitarbeiter = AsyncMock(
        return_value=SimpleNamespace(id=user_id, name="Max", kolonne_id=None)
    )
    repo.add_mitglied = AsyncMock(side_effect=MitgliedschaftExistiertError("dup"))
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await kolonnen_mod.add_kolonne_member(
            request=make_request("POST"),
            kolonne_id=k.id,
            data=KolonneMitgliedAddRequest(user_id=user_id),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 409
    h.db.rollback.assert_awaited_once()
    h.db.commit.assert_not_awaited()


async def test_add_member_user_fremder_tenant_400(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=kolonne_obj())
    repo.get_mitarbeiter = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await kolonnen_mod.add_kolonne_member(
            request=make_request("POST"),
            kolonne_id=uuid4(),
            data=KolonneMitgliedAddRequest(user_id=uuid4()),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 400


async def test_remove_member_mit_audit(monkeypatch):
    repo = fake_repo()
    k = kolonne_obj()
    m = mitglied_obj(kolonne_id=k.id)
    repo.get = AsyncMock(return_value=k)
    repo.get_mitgliedschaft = AsyncMock(return_value=m)
    repo.remove_mitglied = AsyncMock(return_value=(m, True))
    h = Harness(monkeypatch, repo)

    result = await kolonnen_mod.remove_kolonne_member(
        request=make_request("DELETE"),
        kolonne_id=k.id,
        user_id=m.user_id,
        current_user=ADMIN,
        tenant_id=TENANT,
        db=h.db,
    )
    assert result is None  # 204
    kwargs = repo.remove_mitglied.await_args.kwargs
    assert kwargs["kolonne_id"] == k.id and kwargs["user_id"] == m.user_id
    assert h.audit.log.await_args.kwargs["aktion"] == "remove_kolonne_member"
    # das Audit nennt den Zustand davor: die Alt-Spalte wurde geleert
    assert h.audit.log.await_args.kwargs["alt_wert"]["haupt_kolonne_geleert"] is True
    h.db.commit.assert_awaited_once()


async def test_remove_member_not_found_404(monkeypatch):
    repo = fake_repo()
    repo.get = AsyncMock(return_value=kolonne_obj())
    repo.get_mitgliedschaft = AsyncMock(return_value=None)
    h = Harness(monkeypatch, repo)

    with pytest.raises(HTTPException) as exc:
        await kolonnen_mod.remove_kolonne_member(
            request=make_request("DELETE"),
            kolonne_id=uuid4(),
            user_id=uuid4(),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404


# === Repo: Tenant-Scoping + Legacy-Sync (ORG-014) ======================     


def mock_result(scalar=None):
    res = MagicMock()
    res.scalar_one_or_none.return_value = scalar
    return res


async def test_repo_queries_filtern_tenant():
    session = AsyncMock()
    session.execute = AsyncMock(return_value=mock_result())

    repo = KolonneRepo(session)
    await repo.list(tenant_id=TENANT)
    await repo.get(tenant_id=TENANT, kolonne_id=uuid4())
    await repo.list_mitglieder(tenant_id=TENANT, kolonne_id=uuid4())

    for call in session.execute.await_args_list:
        assert "tenant_id" in str(call.args[0])
    # Jede Query adressiert die Kolonne-Tabellen
    stmts = [str(c.args[0]) for c in session.execute.await_args_list]
    assert all("kolonne" in s.lower() for s in stmts)


async def test_repo_add_mitglied_haupt_syncs_legacy_kolonne_id():
    session = AsyncMock()
    session.add = MagicMock()
    mitarbeiter = SimpleNamespace(id=uuid4(), kolonne_id=None)
    kolonne_id = uuid4()

    # Reihenfolge: get_mitgliedschaft(None) -> update(vorherige Haupt) ->
    # get_mitarbeiter(mitarbeiter)
    session.execute = AsyncMock(
        side_effect=[mock_result(None), MagicMock(), mock_result(mitarbeiter)]
    )

    repo = KolonneRepo(session)
    entry = await repo.add_mitglied(
        tenant_id=TENANT,
        kolonne_id=kolonne_id,
        user_id=mitarbeiter.id,
        rolle="fuehrer",
        ist_haupt=True,
    )

    assert entry.ist_haupt is True
    # Legacy-Spalte wurde synchronisiert
    assert mitarbeiter.kolonne_id == kolonne_id
    session.add.assert_called_once()


async def test_repo_add_mitglied_duplicate_raises():
    session = AsyncMock()
    session.execute = AsyncMock(
        return_value=mock_result(mitglied_obj())  # Mitgliedschaft existiert
    )

    repo = KolonneRepo(session)
    with pytest.raises(MitgliedschaftExistiertError):
        await repo.add_mitglied(
            tenant_id=TENANT,
            kolonne_id=uuid4(),
            user_id=uuid4(),
        )
    session.add.assert_not_called()


async def test_repo_remove_mitglied_cleart_legacy():
    session = AsyncMock()
    kolonne_id = uuid4()
    mitarbeiter = SimpleNamespace(id=uuid4(), kolonne_id=kolonne_id)
    m = mitglied_obj(kolonne_id=kolonne_id, user_id=mitarbeiter.id, ist_haupt=True)

    # get_mitgliedschaft(m) -> remove -> get_mitarbeiter(mitarbeiter)
    session.execute = AsyncMock(
        side_effect=[mock_result(m), mock_result(mitarbeiter)]
    )

    repo = KolonneRepo(session)
    removed, geleert = await repo.remove_mitglied(
        tenant_id=TENANT, kolonne_id=kolonne_id, user_id=mitarbeiter.id
    )
    assert removed.ist_haupt is True
    assert geleert is True
    assert mitarbeiter.kolonne_id is None  # Legacy mitgeleert
    session.delete.assert_awaited_once()
