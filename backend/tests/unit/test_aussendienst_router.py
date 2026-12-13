"""Unit-Tests Aussendienst-Router (MS 14): Feature-Flag-Gate (403), VMA-
Vorschlag, Felder-GET/PUT mit Audit + Commit. Router-Funktionen werden
DIREKT aufgerufen (Muster test_zeitbuchungen_router.py)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.aussendienst as ad_mod
from app.schemas.aussendienst import (
    AussendienstBuchungPutRequest,
    AussendienstBuchungResponse,
    VorschlagResponse,
)
from app.services.aussendienst_service import AussendienstError

TENANT = uuid4()
USER = uuid4()
ZEITBUCHUNG = uuid4()


def make_request(method="GET"):
    scope = {
        "type": "http",
        "method": method,
        "path": "/api/v1/aussendienst",
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def exec_one(wert):
    res = MagicMock()
    res.scalar_one_or_none.return_value = wert
    return res


def patch_service(monkeypatch, **methoden):
    fake = SimpleNamespace(**{k: AsyncMock(return_value=v) for k, v in methoden.items()})
    monkeypatch.setattr(ad_mod, "AussendienstService", MagicMock(return_value=fake))
    return fake


def patch_gate(monkeypatch, error=None):
    if error is None:
        monkeypatch.setattr(ad_mod, "sicherstelle_aktiv", AsyncMock(return_value=None))
    else:
        monkeypatch.setattr(ad_mod, "sicherstelle_aktiv", AsyncMock(side_effect=error))


def patch_audit(monkeypatch):
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(ad_mod, "AuditRepo", MagicMock(return_value=audit))
    return audit


FELDER = AussendienstBuchungResponse(
    zeitbuchung_id=ZEITBUCHUNG,
    auftrag_id=uuid4(),
    fahrtzeit_minuten=45,
    fahrtzeit_bezahlt=True,
    kilometer="120.5",
    vma_typ="8h",
    vma_eur="14.00",
    ausloese_eur="6.00",
    material_notiz="Fliesen 5 Kartons, Fotos #12-#15",
)


async def test_status_offen_fuer_alle(monkeypatch):
    import app.services.aussendienst_service as svc_mod
    monkeypatch.setattr(svc_mod, "ist_aktiv", AsyncMock(return_value=False))
    result = await ad_mod.aussendienst_status(
        request=make_request(), current_user=SimpleNamespace(user_id=USER),
        tenant_id=TENANT, db=AsyncMock(),
    )
    assert result.aktiv is False
    assert result.vma_8h_eur == "14.00"
    assert result.vma_24h_eur == "28.00"


async def test_gate_403_wenn_modul_aus(monkeypatch):
    gate = AussendienstError("nicht aktiviert", status_code=403)
    patch_gate(monkeypatch, error=gate)
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await ad_mod.speichere_aussendienst_felder(
            request=make_request("PUT"),
            zeitbuchung_id=ZEITBUCHUNG,
            data=AussendienstBuchungPutRequest(kilometer="10.0"),
            current_user=SimpleNamespace(user_id=USER),
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 403
    assert db.rollback.await_count == 1


async def test_vorschlag_leitet_weiter(monkeypatch):
    patch_gate(monkeypatch)
    v = VorschlagResponse(dauer_minuten=520, vma_typ="8h", vma_eur="14.00")
    fake = patch_service(monkeypatch, vorschlag=v)
    result = await ad_mod.vma_vorschlag(
        request=make_request(),
        zeitbuchung_id=ZEITBUCHUNG,
        current_user=SimpleNamespace(user_id=USER),
        tenant_id=TENANT,
        db=AsyncMock(),
    )
    assert result.vma_typ == "8h"
    fake.vorschlag.assert_awaited_once_with(TENANT, ZEITBUCHUNG)


async def test_vorschlag_gate_403_wenn_modul_aus(monkeypatch):
    """Regression: das Gate lag ausserhalb des try-Blocks, der 403 wurde
    vom globalen Handler zu einem 500."""
    patch_gate(monkeypatch, error=AussendienstError("nicht aktiviert", status_code=403))
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await ad_mod.vma_vorschlag(
            request=make_request(),
            zeitbuchung_id=ZEITBUCHUNG,
            current_user=SimpleNamespace(user_id=USER),
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 403
    assert db.rollback.await_count == 1


async def test_felder_get_leer(monkeypatch):
    patch_gate(monkeypatch)
    patch_service(monkeypatch, lese_felder=None)
    db = AsyncMock()
    result = await ad_mod.lese_aussendienst_felder(
        request=make_request(),
        zeitbuchung_id=ZEITBUCHUNG,
        current_user=SimpleNamespace(user_id=USER),
        tenant_id=TENANT,
        db=db,
    )
    assert result is None


async def test_felder_put_commit_und_audit(monkeypatch):
    patch_gate(monkeypatch)
    fake = patch_service(monkeypatch, speichere_felder=FELDER)
    audit = patch_audit(monkeypatch)
    db = AsyncMock()
    data = AussendienstBuchungPutRequest(
        fahrtzeit_minuten=45,
        fahrtzeit_bezahlt=True,
        kilometer="120.5",
        vorschlag=True,
        ausloese_eur="6.00",
        material_notiz="Fliesen 5 Kartons",
    )
    result = await ad_mod.speichere_aussendienst_felder(
        request=make_request("PUT"),
        zeitbuchung_id=ZEITBUCHUNG,
        data=data,
        current_user=SimpleNamespace(user_id=USER),
        tenant_id=TENANT,
        db=db,
    )
    assert result.vma_typ == "8h"
    assert db.commit.await_count == 1
    assert audit.log.await_count == 1
    kwargs = fake.speichere_felder.await_args.kwargs
    assert kwargs["zeitbuchung_id"] == ZEITBUCHUNG


async def test_felder_put_service_error_422(monkeypatch):
    patch_gate(monkeypatch)
    fake = SimpleNamespace(
        speichere_felder=AsyncMock(
            side_effect=AussendienstError("Buchung nicht gefunden", status_code=404)
        )
    )
    monkeypatch.setattr(ad_mod, "AussendienstService", MagicMock(return_value=fake))
    patch_audit(monkeypatch)
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await ad_mod.speichere_aussendienst_felder(
            request=make_request("PUT"),
            zeitbuchung_id=ZEITBUCHUNG,
            data=AussendienstBuchungPutRequest(kilometer="10.0"),
            current_user=SimpleNamespace(user_id=USER),
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 404
    assert db.commit.await_count == 0
