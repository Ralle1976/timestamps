"""
Unit-Tests BuchungService Teil 2 (MS 2, Schicht B): Beenden, Storno
(GoBD), Notiz-Korrektur und Zugriffsrecht auf fremde Buchungen
(eigene immer; admin/kolonnenfuehrer alle im Mandanten, sonst 404).

Repo/DB gemockt (AsyncMock, kein Postgres) — Muster test_auftraege_crud.py.
"""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

import app.services.buchung_service as bs_mod
from app.services.buchung_service import BuchungError, BuchungService

TENANT = uuid4()
USER = uuid4()
START = datetime(2026, 12, 8, 7, 0, tzinfo=timezone.utc)

MITARBEITER = SimpleNamespace(
    user_id=USER, mitarbeiter=SimpleNamespace(rolle="mitarbeiter")
)
ADMIN = SimpleNamespace(user_id=uuid4(), mitarbeiter=SimpleNamespace(rolle="admin"))
FUEHRER = SimpleNamespace(
    user_id=uuid4(), mitarbeiter=SimpleNamespace(rolle="kolonnenführer")
)


def buchung_obj(**overrides):
    base = dict(
        id=uuid4(), tenant_id=TENANT, user_id=USER,
        auftrag_id=uuid4(), auftrag_leistung_id=None,
        zeiteintrag_id=None, kolonne_id=None,
        start_zeit=START, end_zeit=None,
        notiz=None, is_storniert=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def patch_repo(monkeypatch, **methods):
    defaults = {"get": AsyncMock(return_value=None)}
    inst = SimpleNamespace(**{**defaults, **methods})
    monkeypatch.setattr(bs_mod, "ZeitbuchungRepo", MagicMock(return_value=inst))
    return inst


# === Beenden ============================================================


async def test_beenden_happy(monkeypatch):
    b = buchung_obj()
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=b))
    repo.beenden = AsyncMock(
        return_value=buchung_obj(end_zeit=datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc))
    )
    svc = BuchungService(AsyncMock())
    result = await svc.beenden_buchung(
        current_user=MITARBEITER, tenant_id=TENANT, buchung_id=b.id, end=None
    )
    assert result.end_zeit is not None
    repo.beenden.assert_awaited_once()


async def test_beenden_ende_vor_start_422(monkeypatch):
    b = buchung_obj()
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=b))
    repo.beenden = AsyncMock()
    svc = BuchungService(AsyncMock())
    with pytest.raises(BuchungError) as exc:
        await svc.beenden_buchung(
            current_user=MITARBEITER, tenant_id=TENANT, buchung_id=b.id,
            end=datetime(2026, 12, 8, 6, 0, tzinfo=timezone.utc),
        )
    assert exc.value.status_code == 422
    repo.beenden.assert_not_awaited()


async def test_beenden_bereits_beendet_409(monkeypatch):
    b = buchung_obj(end_zeit=START)  # end_zeit gesetzt
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=b))
    repo.beenden = AsyncMock()
    svc = BuchungService(AsyncMock())
    with pytest.raises(BuchungError) as exc:
        await svc.beenden_buchung(
            current_user=MITARBEITER, tenant_id=TENANT, buchung_id=b.id, end=None
        )
    assert exc.value.status_code == 409
    repo.beenden.assert_not_awaited()


async def test_beenden_storniert_409(monkeypatch):
    b = buchung_obj(is_storniert=True)
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=b))
    repo.beenden = AsyncMock()
    svc = BuchungService(AsyncMock())
    with pytest.raises(BuchungError) as exc:
        await svc.beenden_buchung(
            current_user=MITARBEITER, tenant_id=TENANT, buchung_id=b.id, end=None
        )
    assert exc.value.status_code == 409
    repo.beenden.assert_not_awaited()


# === Storno (GoBD) ======================================================


async def test_storno_happy(monkeypatch):
    b = buchung_obj()
    repo = patch_repo(
        monkeypatch,
        get=AsyncMock(return_value=b),
        storno=AsyncMock(return_value=buchung_obj(is_storniert=True)),
    )
    svc = BuchungService(AsyncMock())
    result = await svc.storno_buchung(
        current_user=ADMIN, tenant_id=TENANT, buchung_id=b.id,
        grund="Falsch gebucht, Korrektur folgt",
    )
    assert result.is_storniert is True
    kwargs = repo.storno.await_args.kwargs
    assert kwargs["storniert_von"] == ADMIN.user_id


async def test_storno_doppelt_409(monkeypatch):
    b = buchung_obj(is_storniert=True)
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=b))
    repo.storno = AsyncMock()
    svc = BuchungService(AsyncMock())
    with pytest.raises(BuchungError) as exc:
        await svc.storno_buchung(
            current_user=ADMIN, tenant_id=TENANT, buchung_id=b.id,
            grund="Zweites Storno ist unzulaessig",
        )
    assert exc.value.status_code == 409
    repo.storno.assert_not_awaited()


# === Notiz ==============================================================


async def test_notiz_happy(monkeypatch):
    b = buchung_obj(notiz="alt")
    repo = patch_repo(
        monkeypatch,
        get=AsyncMock(return_value=b),
        set_notiz=AsyncMock(return_value=buchung_obj(notiz="neu")),
    )
    svc = BuchungService(AsyncMock())
    result = await svc.aktualisiere_notiz(
        current_user=MITARBEITER, tenant_id=TENANT, buchung_id=b.id, notiz="neu"
    )
    assert result.notiz == "neu"
    assert repo.set_notiz.await_args.args[1] == "neu"


async def test_notiz_storniert_409(monkeypatch):
    b = buchung_obj(is_storniert=True)
    repo = patch_repo(
        monkeypatch,
        get=AsyncMock(return_value=b),
        set_notiz=AsyncMock(),
    )
    svc = BuchungService(AsyncMock())
    with pytest.raises(BuchungError) as exc:
        await svc.aktualisiere_notiz(
            current_user=MITARBEITER, tenant_id=TENANT, buchung_id=b.id, notiz="x"
        )
    assert exc.value.status_code == 409
    repo.set_notiz.assert_not_awaited()


# === Zugriffsrecht ======================================================


async def test_fremde_buchung_ohne_admin_404(monkeypatch):
    """Fremde Buchung + Rolle mitarbeiter -> 404 (kein Existenz-Leak)."""
    fremde = buchung_obj(user_id=uuid4())
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=fremde))
    repo.beenden = AsyncMock()
    svc = BuchungService(AsyncMock())
    with pytest.raises(BuchungError) as exc:
        await svc.beenden_buchung(
            current_user=MITARBEITER, tenant_id=TENANT,
            buchung_id=fremde.id, end=None,
        )
    assert exc.value.status_code == 404
    repo.beenden.assert_not_awaited()


async def test_admin_darf_fremde_buchung_beenden(monkeypatch):
    fremde = buchung_obj(user_id=uuid4())
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=fremde))
    repo.beenden = AsyncMock(return_value=buchung_obj(end_zeit=START))
    svc = BuchungService(AsyncMock())
    result = await svc.beenden_buchung(
        current_user=ADMIN, tenant_id=TENANT, buchung_id=fremde.id, end=None
    )
    repo.beenden.assert_awaited_once()
    assert result.end_zeit is not None


async def test_fuehrer_darf_fremde_buchung_stornieren(monkeypatch):
    """kolonnenfuehrer-Rolle gehoert zu den Korrektur-Rollen."""
    fremde = buchung_obj(user_id=uuid4())
    repo = patch_repo(
        monkeypatch,
        get=AsyncMock(return_value=fremde),
        storno=AsyncMock(return_value=buchung_obj(is_storniert=True)),
    )
    svc = BuchungService(AsyncMock())
    result = await svc.storno_buchung(
        current_user=FUEHRER, tenant_id=TENANT, buchung_id=fremde.id,
        grund="Korrektur im Backoffice",
    )
    assert result.is_storniert is True


async def test_buchung_nicht_gefunden_404(monkeypatch):
    repo = patch_repo(monkeypatch, get=AsyncMock(return_value=None))
    repo.beenden = AsyncMock()
    svc = BuchungService(AsyncMock())
    with pytest.raises(BuchungError) as exc:
        await svc.beenden_buchung(
            current_user=MITARBEITER, tenant_id=TENANT,
            buchung_id=uuid4(), end=None,
        )
    assert exc.value.status_code == 404
