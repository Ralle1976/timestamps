"""
Unit-Tests Planungstafel-Service (MS 10). Kern: DSGVO-Leak-Test am
Monitor-Payload — ein kranker Mitarbeiter mit Diagnose-Text im Antrag
darf im Monitor-JSON NIE erscheinen (kein 'krank', kein 'grund', keine
Diagnose, kein Lohn). Dazu Board-Konflikte, Filter, Zeitraum-Limit.
"""
import json
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest

import app.services.planungstafel_service as ps_mod
from app.services.planungstafel_service import (
    BoardFilter, PlanungstafelFehler, PlanungstafelService,
    apply_filter,
)

TENANT = uuid4()
VON = date(2026, 12, 7)
BIS = date(2026, 12, 11)


def make_repo(monkeypatch, *, mitarbeiter, einsaetze, antraege,
              auftraege=(), maschinen=(), kolonnen=(), qualifikationen=()):
    """Ersetzt PlanungstafelRepo im Service-Modul durch Stub-Daten."""
    repo = SimpleNamespace(
        list_mitarbeiter=AsyncMock(return_value=list(mitarbeiter)),
        list_einsaetze=AsyncMock(return_value=list(einsaetze)),
        list_abwesenheiten=AsyncMock(return_value=list(antraege)),
        list_auftraege=AsyncMock(return_value=list(auftraege)),
        list_maschinen=AsyncMock(return_value=list(maschinen)),
        list_kolonnen=AsyncMock(return_value=list(kolonnen)),
        list_qualifikationen=AsyncMock(return_value=list(qualifikationen)),
    )
    monkeypatch.setattr(ps_mod, "PlanungstafelRepo", lambda session: repo)
    return repo


def ma(name="Anna Schmitt", abteilung="Montage", **kw):
    return SimpleNamespace(
        id=uuid4(), name=name, abteilung=abteilung,
        kolonne_id=None, qualifikation_id=None, is_active=True, **kw,
    )


def einsatz(mitarbeiter_id, *, datum=VON, slot="tag", auftrag_id=None,
            maschine_id=None, status="geplant"):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=mitarbeiter_id, datum=datum, slot=slot,
        start_zeit=None, end_zeit=None, status=status, notiz=None,
        auftrag_id=auftrag_id, kolonne_id=None, maschine_id=maschine_id,
        is_storniert=False,
    )


def antrag(user_id, *, typ="krank", grund="Influenza, AU-Diagnose A09.1"):
    return SimpleNamespace(
        id=uuid4(), user_id=user_id, typ=typ, von_datum=VON, bis_datum=BIS,
        grund=grund, status="genehmigt", ablehnungsgrund=None,
    )


# === DSGVO-Leak-Test (Kernstueck des MS 10 Monitors) =======================

VERBOTEN = ["krank", "krankheit", "influenza", "au-", "diagnose", "grund",
            "lohn", "stundenlohn", "satz", "urlaub", "typ_label"]


@pytest.mark.asyncio
async def test_monitor_board_leakt_keine_gesundheitsdaten(monkeypatch):
    """Kranker Mitarbeiter mit Diagnose-Text: der Monitor-Payload darf
    weder den Typ noch den Grund noch den Namen der Krankheit enthalten —
    nur 'Abwesend' (DSGVO-Werksauslage, Art. 6/9 DSGVO)."""
    a = ma("Anna Schmitt")
    make_repo(
        monkeypatch, mitarbeiter=[a], einsaetze=[einsatz(a.id)],
        antraege=[antrag(a.id)],  # typ='krank', grund=Diagnose-Text
    )
    service = PlanungstafelService(AsyncMock())
    resp = await service.monitor_board(tenant_id=TENANT, von=VON, bis=BIS)

    s = json.dumps(resp.model_dump(mode="json"), ensure_ascii=False).lower()
    for banned in VERBOTEN:
        assert banned not in s, f"Monitor-Payload leakt '{banned}'"

    abw = resp.zeilen[0].abwesenheiten
    assert len(abw) == 1
    assert abw[0].label == "Abwesend"


@pytest.mark.asyncio
async def test_monitor_board_whitelist_keys_strikt(monkeypatch):
    """Nur die Whitelist-Felder — kein mitarbeiter_id, keine IDs, kein
    notiz-Feld im Monitor-Payload."""
    a = ma("Ben Weber")
    make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[einsatz(a.id)], antraege=[antrag(a.id)])
    service = PlanungstafelService(AsyncMock())
    resp = await service.monitor_board(tenant_id=TENANT, von=VON, bis=BIS)

    zeile = resp.model_dump(mode="json")["zeilen"][0]
    assert set(zeile.keys()) == {"name", "kolonne_name", "abteilung", "einsaetze", "abwesenheiten"}
    assert set(zeile["einsaetze"][0].keys()) == {
        "datum", "slot", "status", "auftrag_name", "maschine_name",
    }
    assert set(zeile["abwesenheiten"][0].keys()) == {"von_datum", "bis_datum", "label"}


@pytest.mark.asyncio
async def test_monitor_board_urlaub_wird_auch_maskiert(monkeypatch):
    """Auch Urlaub/Sonderurlaub ist fuer den Monitor neutral 'Abwesend'."""
    a = ma("Cem Yilmaz")
    make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[],
              antraege=[antrag(a.id, typ="urlaub", grund="Familienfeier")])
    service = PlanungstafelService(AsyncMock())
    resp = await service.monitor_board(tenant_id=TENANT, von=VON, bis=BIS)
    s = json.dumps(resp.model_dump(mode="json"), ensure_ascii=False).lower()
    assert "urlaub" not in s and "familienfeier" not in s
    assert resp.zeilen[0].abwesenheiten[0].label == "Abwesend"


@pytest.mark.asyncio
async def test_board_planer_sicht_darf_typ_sehen(monkeypatch):
    """Planer-Sicht (Board, nicht Monitor): Typ mit Label ist erlaubt —
    die Tafel im Bueroraeume zeigt Urlaub/Krankheit als Planungsinfo."""
    a = ma("Dana Klein")
    make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[], antraege=[antrag(a.id)])
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter())
    abw = resp.zeilen[0].abwesenheiten[0]
    assert abw.typ == "krank"
    assert abw.typ_label == "Krank mit LFZ"


# === Board-Konflikte =========================================================


@pytest.mark.asyncio
async def test_board_erkennt_doppelbelegung_und_auftrag_inaktiv(monkeypatch):
    a = ma("Eva Braun")
    auftrag = SimpleNamespace(
        id=uuid4(), name="Baustelle Nord", status="pausiert", is_active=True,
    )
    e1 = einsatz(a.id, auftrag_id=auftrag.id)
    e2 = einsatz(a.id, auftrag_id=auftrag.id)  # gleicher Slot -> Doppelbelegung
    make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[e1, e2],
              antraege=[], auftraege=[auftrag])
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter())

    typen = {k.typ for k in resp.zeilen[0].konflikte}
    assert typen == {"doppelbelegung", "auftrag_inaktiv"}


@pytest.mark.asyncio
async def test_board_erkennt_abwesenheits_kollision_und_maschinenkonflikt(monkeypatch):
    a = ma("Frank Otto")
    b = ma("Gustav Brandt")
    mach = SimpleNamespace(id=uuid4(), name="Bagger 1", nummer="BG-01", is_active=True)
    auftrag = SimpleNamespace(id=uuid4(), name="Baustelle Sued", status="aktiv", is_active=True)
    # zwei VERSCHIEDENE Mitarbeiter auf derselben Maschine, gleicher Slot:
    # kein Doppelbelegungs-Flag, aber Maschinen-Kollision
    e1 = einsatz(a.id, auftrag_id=auftrag.id, maschine_id=mach.id)
    e2 = einsatz(b.id, auftrag_id=auftrag.id, maschine_id=mach.id)
    make_repo(monkeypatch, mitarbeiter=[a, b], einsaetze=[e1, e2],
              antraege=[antrag(a.id)], auftraege=[auftrag], maschinen=[mach])
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter())

    typen = {k.typ for k in resp.zeilen[0].konflikte}
    assert "abwesenheit" in typen
    assert "maschinenkonflikt" in typen
    assert "doppelbelegung" not in typen


@pytest.mark.asyncio
async def test_board_fuellt_kolonne_und_qualifikationsnamen(monkeypatch):
    """ZeileOut traegt Kolonne-/Qualifikationsname fuer Anzeige und
    Qualifikations-Farbmodus (vorher immer None)."""
    kolonne = SimpleNamespace(id=uuid4(), name="Kolonne A")
    quali = SimpleNamespace(id=uuid4(), name="Kranfuehrer")
    a = SimpleNamespace(
        id=uuid4(), name="Nina Roth", abteilung="Montage",
        kolonne_id=kolonne.id, qualifikation_id=quali.id, is_active=True,
    )
    make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[], antraege=[],
              kolonnen=[kolonne], qualifikationen=[quali])
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(
        tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter(),
    )
    zeile = resp.zeilen[0]
    assert zeile.kolonne_name == "Kolonne A"
    assert zeile.qualifikation_name == "Kranfuehrer"


@pytest.mark.asyncio
async def test_board_zeitraum_limit_422(monkeypatch):
    make_repo(monkeypatch, mitarbeiter=[], einsaetze=[], antraege=[])
    service = PlanungstafelService(AsyncMock())
    with pytest.raises(PlanungstafelFehler) as exc:
        await service.board(tenant_id=TENANT,
                            von=date(2026, 1, 1), bis=date(2027, 2, 1),
                            filter=BoardFilter())
    assert exc.value.status_code == 422


# === Filter ==================================================================


def zeile(**kw):
    """Stub-Zeile fuer apply_filter (Attribute wie ZeileOut)."""
    base = dict(
        mitarbeiter_id=uuid4(), name="X", abteilung=None,
        kolonne_id=None, kolonne_name=None, qualifikation_id=None,
        qualifikation_name=None, abwesenheiten=[], einsaetze=[],
        konflikte=[],
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_apply_filter_abteilung_und_status_abwesend():
    z1 = zeile(abteilung="Montage", abwesenheiten=["A"])
    z2 = zeile(abteilung="Verwaltung", einsaetze=[SimpleNamespace(status="geplant")])
    out = apply_filter([z1, z2], BoardFilter(abteilung="Montage"))
    assert [z.name for z in out] == ["X"]  # beide Stub-Namen X, Menge entscheidet
    out = apply_filter([z1, z2], BoardFilter(status="abwesend"))
    assert out == [z1]
    out = apply_filter([z1, z2], BoardFilter(status="geplant"))
    assert out == [z2]


def test_apply_filter_nur_konflikte_und_maschine():
    mach_id = uuid4()
    z1 = zeile(konflikte=["K"], einsaetze=[SimpleNamespace(maschine_id=mach_id)])
    z2 = zeile(einsaetze=[])
    out = apply_filter([z1, z2], BoardFilter(nur_konflikte=True))
    assert out == [z1]
    out = apply_filter([z1, z2], BoardFilter(maschine_id=mach_id))
    assert out == [z1]
