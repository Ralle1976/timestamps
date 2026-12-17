"""
Unit-Tests fuer die Planer-2.0-Felder im Board: soll_pro_tag,
vortag_einsaetze (nur Vortag, ohne plan_stunden-Anzeige), Ruhezeit und
Wegezeit am ersten Sichttag durch die Vortags-Nachtschicht, weiche
Wegezeit-Konflikte und das Auftrags-Dock. SimpleNamespace-Stubs, kein DB.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

import app.services.planungstafel_service as ps_mod
from app.services.planungstafel_service import BoardFilter, PlanungstafelService

TENANT = uuid4()
VON = date(2026, 12, 8)
VORTAG = date(2026, 12, 7)
BIS = date(2026, 12, 10)


def ma(name="Anna Schmitt"):
    return SimpleNamespace(
        id=uuid4(), name=name, abteilung="Montage", kolonne_id=None,
        qualifikation_id=None, is_active=True,
    )


def einsatz(mitarbeiter_id, *, datum, slot="tag", auftrag_id=None, ressource_id=None):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=mitarbeiter_id, ressource_id=ressource_id,
        datum=datum, slot=slot, start_zeit=None, end_zeit=None,
        status="geplant", notiz=None, auftrag_id=auftrag_id,
        kolonne_id=None, maschine_id=None, is_storniert=False,
    )


def auftrag(name, *, status="aktiv"):
    return SimpleNamespace(
        id=uuid4(), name=name, nummer=None, status=status, is_active=True,
        typ="kunde", budget_stunden=None, adresse=None, kunde=None,
        start_datum=None, ende_datum=None,
    )


def make_repo(monkeypatch, *, mitarbeiter, einsaetze, auftraege=(),
              soll_pro_tag=None, ist_map=None, plan_map=None):
    async def _list_einsaetze(*, tenant_id, von, bis, mitarbeiter_ids=None):
        return [e for e in einsaetze if von <= e.datum <= bis]

    repo = SimpleNamespace(
        list_mitarbeiter=AsyncMock(return_value=list(mitarbeiter)),
        list_einsaetze=AsyncMock(side_effect=_list_einsaetze),
        list_abwesenheiten=AsyncMock(return_value=[]),
        list_auftraege=AsyncMock(return_value=list(auftraege)),
        list_maschinen=AsyncMock(return_value=[]),
        list_kolonnen=AsyncMock(return_value=[]),
        list_qualifikationen=AsyncMock(return_value=[]),
        list_planbare_ressourcen=AsyncMock(return_value=[]),
        soll_stunden_und_feiertage=AsyncMock(return_value=(
            {m.id: 24.0 for m in mitarbeiter},
            {},
            (soll_pro_tag if soll_pro_tag is not None else {}),
        )),
        auftrag_ist_stunden=AsyncMock(return_value=ist_map or {}),
        auftrag_plan_stunden=AsyncMock(return_value=plan_map or {}),
        auftrag_einsatz_ressourcen=AsyncMock(return_value=[]),
        auftrag_standort_namen=AsyncMock(return_value={}),
    )
    monkeypatch.setattr(ps_mod, "PlanungstafelRepo", lambda session: repo)
    return repo


async def board(monkeypatch, **kw):
    repo = make_repo(monkeypatch, **kw)
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(
        tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter(),
    )
    return repo, resp


@pytest.mark.asyncio
async def test_board_soll_pro_tag_je_mitarbeiter(monkeypatch):
    a = ma()
    soll_pro_tag = {a.id: {"2026-12-08": 8.0, "2026-12-09": 8.0}}
    _, resp = await board(
        monkeypatch, mitarbeiter=[a], einsaetze=[],
        soll_pro_tag=soll_pro_tag,
    )
    zeile = resp.zeilen[0]
    assert zeile.soll_pro_tag == {"2026-12-08": 8.0, "2026-12-09": 8.0}
    assert resp.ressourcen_zeilen == [] or resp.ressourcen_zeilen[0].soll_pro_tag == {}


@pytest.mark.asyncio
async def test_board_vortag_einsaetze_nur_vortag_ohne_planstunden(monkeypatch):
    a = ma()
    vortag_e = einsatz(a.id, datum=VORTAG)
    heute_e = einsatz(a.id, datum=VON)
    repo, resp = await board(
        monkeypatch, mitarbeiter=[a], einsaetze=[vortag_e, heute_e],
    )
    zeile = resp.zeilen[0]
    assert [e.datum for e in zeile.einsaetze] == [VON]
    assert [e.datum for e in zeile.vortag_einsaetze] == [VORTAG]
    assert zeile.plan_stunden == 8.0  # nur der sichtbare Einsatz
    # Vortag-Laden erfolgt mit von-1
    vortag_aufrufe = [
        call for call in repo.list_einsaetze.call_args_list
        if call.kwargs["von"] == VORTAG
    ]
    assert vortag_aufrufe and vortag_aufrufe[0].kwargs["bis"] == VORTAG


@pytest.mark.asyncio
async def test_board_vortags_nachtschicht_gibt_ruhezeit_am_ersten_tag(monkeypatch):
    a = ma()
    nacht_vortag = einsatz(a.id, datum=VORTAG, slot="nacht")
    frueh_heute = einsatz(a.id, datum=VON, slot="frueh")
    _, resp = await board(monkeypatch, mitarbeiter=[a], einsaetze=[nacht_vortag, frueh_heute])
    ruhezeit = [k for k in resp.zeilen[0].konflikte if k.typ == "ruhezeit"]
    assert len(ruhezeit) == 1
    assert ruhezeit[0].datum == VON
    assert ruhezeit[0].hart is True


@pytest.mark.asyncio
async def test_board_wegezeit_ueber_mitternacht_hart_false(monkeypatch):
    a = ma()
    auftrag_a, auftrag_b = auftrag("A"), auftrag("B")
    nacht_vortag = einsatz(a.id, datum=VORTAG, slot="nacht", auftrag_id=auftrag_a.id)
    frueh_heute = einsatz(a.id, datum=VON, slot="frueh", auftrag_id=auftrag_b.id)
    _, resp = await board(
        monkeypatch, mitarbeiter=[a], einsaetze=[nacht_vortag, frueh_heute],
        auftraege=[auftrag_a, auftrag_b],
    )
    wegezeit = [k for k in resp.zeilen[0].konflikte if k.typ == "wegezeit"]
    assert len(wegezeit) == 1
    assert wegezeit[0].datum == VON
    assert wegezeit[0].hart is False


@pytest.mark.asyncio
async def test_board_auftrags_dock_geliefert(monkeypatch):
    a = ma()
    offen = auftrag("Baustelle Nord")
    _, resp = await board(
        monkeypatch, mitarbeiter=[a], einsaetze=[],
        auftraege=[offen, auftrag("Zu", status="abgeschlossen")],
        ist_map={offen.id: 10.0}, plan_map={offen.id: 4.0},
    )
    assert [d.name for d in resp.auftrags_dock] == ["Baustelle Nord"]
    assert resp.auftrags_dock[0].ist_stunden == 10.0
    assert resp.auftrags_dock[0].plan_stunden == 4.0
