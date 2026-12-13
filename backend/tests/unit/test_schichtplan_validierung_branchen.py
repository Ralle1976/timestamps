"""Unit-Tests fuer Schichtplan-Mustervalidierung, Vorschau, Blocker und Branchen-Pflichtregeln."""
from datetime import date, time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.schichtplan as sp_mod
from app.models.schichtplan_schemas import ZyklusValidierenRequest
from app.services.branchen_presets import PRESET_IDS, katalog, pflichtregeln_fuer_preset
from app.services.schichtplan_service import SchichtplanService
from app.services.schichtzyklus_engine import (
    SchichtZyklusFehler,
    baue_zyklus,
    resolve_plan,
    validiere_und_vorschau,
)

TENANT = uuid4()
ADMIN = SimpleNamespace(user_id=uuid4())


def make_request(method="POST", path="/api/v1/schichtplan/zyklen/validieren"):
    return Request({
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    })


def test_validiere_und_vorschau_ok_mit_definitionen():
    defs = {
        "F": SimpleNamespace(code="F", start_zeit=time(6, 0), ende_zeit=time(14, 30), kurzpausen_unbezahlt_min=30),
        "S": SimpleNamespace(code="S", start_zeit=time(14, 0), ende_zeit=time(22, 30), kurzpausen_unbezahlt_min=30),
        "N": SimpleNamespace(code="N", start_zeit=time(22, 0), ende_zeit=time(6, 30), kurzpausen_unbezahlt_min=30),
    }
    res = validiere_und_vorschau(
        muster="2F-2S-2N-4FREI",
        zyklus_startdatum=date(2026, 12, 1),
        gruppen_offset=0,
        vorschau_tage=14,
        definitionen_je_code=defs,
    )
    assert res["status"] == "ok"
    assert res["normalisiert"] == "2F-2S-2N-4FREI"
    assert res["laenge"] == 10
    assert len(res["segmente"]) == 4
    assert len(res["vorschau"]) == 14
    assert res["vorschau"][0]["code"] == "F"
    assert res["vorschau"][0]["von"] == "06:00"
    assert res["vorschau"][0]["netto_stunden"] == 8.0
    assert res["befunde"] == []


def test_validiere_und_vorschau_erkennt_ruhezeit_verstoss_und_syntaxfehler():
    defs = {
        "F": SimpleNamespace(code="F", start_zeit=time(6, 0), ende_zeit=time(14, 0), kurzpausen_unbezahlt_min=0),
        "N": SimpleNamespace(code="N", start_zeit=time(22, 0), ende_zeit=time(6, 0), kurzpausen_unbezahlt_min=0),
    }
    # Nacht (ende 06:00 am Folgetag) direkt gefolgt von Frueh (06:00) = 0h Ruhezeit!
    res = validiere_und_vorschau(
        muster="1N-1F-2FREI",
        zyklus_startdatum=date(2026, 12, 1),
        definitionen_je_code=defs,
    )
    assert res["status"] == "fehler"
    assert any(b["code"] == "RUHEZEIT_UNTER_11H" for b in res["befunde"])

    bad = validiere_und_vorschau(
        muster="2X-2FREI",
        zyklus_startdatum=date(2026, 12, 1),
    )
    assert bad["status"] == "fehler"
    assert bad["befunde"][0]["code"] == "MUSTER_TOKEN"
    assert bad["befunde"][0]["beispiel"] == "2F-2S-2N-4FREI"


def test_validiere_und_vorschau_warnt_bei_mehr_als_6_arbeitstagen():
    res = validiere_und_vorschau(
        muster="7F-2FREI",
        zyklus_startdatum=date(2026, 12, 1),
    )
    assert res["status"] == "warnung"
    assert any(b["code"] == "SERIE_UEBER_6_TAGE" for b in res["befunde"])


def test_resolve_plan_vor_startdatum_kein_crash():
    zyklus_id = uuid4()
    z = baue_zyklus("2F-2FREI", date(2026, 12, 10))
    gruppe = SimpleNamespace(name="A", zyklus_id=zyklus_id, gruppen_offset=0)
    zeilen = resolve_plan(
        von=date(2026, 12, 8),
        bis=date(2026, 12, 11),
        zyklen={zyklus_id: z},
        gruppen=[gruppe],
    )
    assert len(zeilen) == 4
    assert zeilen[0]["gruppen"][0]["quelle"] == "vor_start"
    assert zeilen[0]["gruppen"][0]["code"] is None
    assert zeilen[2]["gruppen"][0]["quelle"] == "zyklus"
    assert zeilen[2]["gruppen"][0]["code"] == "F"


@pytest.mark.asyncio
async def test_service_plan_liefert_blocker_bei_kaputtem_altzyklus():
    zyklus_id = uuid4()
    service = SchichtplanService(AsyncMock())
    service.repo = SimpleNamespace(
        list_definitionen=AsyncMock(return_value=[]),
        list_zyklen=AsyncMock(
            return_value=[
                SimpleNamespace(
                    id=zyklus_id,
                    name="Defekter Alt-Zyklus",
                    muster="KAPUTT",
                    zyklus_startdatum=date(2026, 12, 1),
                )
            ]
        ),
        list_gruppen=AsyncMock(
            return_value=[SimpleNamespace(name="A", zyklus_id=zyklus_id, gruppen_offset=0)]
        ),
        list_zuordnungen=AsyncMock(return_value=[]),
    )
    result = await service.plan(tenant_id=TENANT, von=date(2026, 12, 1), bis=date(2026, 12, 3))
    assert result["status"] == "unvollstaendig"
    assert len(result["blocker"]) == 1
    assert result["blocker"][0]["name"] == "Defekter Alt-Zyklus"


@pytest.mark.asyncio
async def test_router_validiere_zyklus_und_zuschlaege_422_statt_500(monkeypatch):
    service = AsyncMock()
    service.validiere_zyklus_muster = AsyncMock(
        return_value={
            "status": "ok",
            "normalisiert": "2F-2S-2N-4FREI",
            "laenge": 10,
            "segmente": [{"anzahl": 2, "token": "F"}],
            "vorschau": [],
            "befunde": [],
        }
    )
    monkeypatch.setattr(sp_mod, "SchichtplanService", lambda db: service)
    res = await sp_mod.validiere_zyklus(
        make_request(),
        ZyklusValidierenRequest(muster="2F-2S-2N-4FREI", zyklus_startdatum=date(2026, 12, 1)),
        current_user=ADMIN,
        tenant_id=TENANT,
        db=AsyncMock(),
    )
    assert res["status"] == "ok"

    # Zuschlaege mit SchichtZyklusFehler -> 422 statt 500
    zuschlag_svc = AsyncMock()
    zuschlag_svc.zeilen = AsyncMock(side_effect=SchichtZyklusFehler("Datum vor start"))
    monkeypatch.setattr(sp_mod, "ZuschlagService", lambda db: zuschlag_svc)
    monkeypatch.setattr(
        sp_mod,
        "TenantSettingsRepo",
        lambda db: SimpleNamespace(get_or_create=AsyncMock(return_value=SimpleNamespace())),
    )
    with pytest.raises(HTTPException) as exc:
        await sp_mod.get_zuschlaege(
            make_request("GET", "/api/v1/schichtplan/zuschlaege"),
            von=date(2026, 12, 1),
            bis=date(2026, 12, 7),
            current_user=ADMIN,
            tenant_id=TENANT,
            db=AsyncMock(),
        )
    assert exc.value.status_code == 422


def test_branchen_presets_enthalten_alle_legal_pflichtregeln():
    kat = katalog()
    assert len(kat.presets) == len(PRESET_IDS)
    for preset_id in PRESET_IDS:
        regeln = pflichtregeln_fuer_preset(preset_id)
        legal_ids = {r.id for r in regeln if r.klasse == "L"}
        assert {"R-02", "R-03", "R-04", "R-05"} <= legal_ids
        assert any(r.klasse == "B" for r in regeln)
