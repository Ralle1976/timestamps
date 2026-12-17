"""
Unit-Tests Planungstafel-Service (MS 10). Kern: DSGVO-Leak-Test am
Monitor-Payload — ein kranker Mitarbeiter mit Diagnose-Text im Antrag
darf im Monitor-JSON NIE erscheinen (kein 'krank', kein 'grund', keine
Diagnose, kein Lohn). Dazu Board-Konflikte, Sick-Guard, Filter,
Zeitraum-Limit.
"""
import json
from datetime import date, time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

import app.services.planungstafel_service as ps_mod
from app.models.planungstafel_schemas import EinsatzRequest
from app.services.planungstafel_service import (
    BoardFilter, PlanungstafelFehler, PlanungstafelService,
    apply_filter,
)

TENANT = uuid4()
VON = date(2026, 12, 7)
BIS = date(2026, 12, 11)


def make_repo(monkeypatch, *, mitarbeiter, einsaetze, antraege,
              auftraege=(), maschinen=(), kolonnen=(), qualifikationen=(),
              ressourcen=(), standorte=None):
    """Ersetzt PlanungstafelRepo im Service-Modul durch Stub-Daten."""
    repo = SimpleNamespace(
        list_mitarbeiter=AsyncMock(return_value=list(mitarbeiter)),
        list_einsaetze=AsyncMock(return_value=list(einsaetze)),
        list_abwesenheiten=AsyncMock(return_value=list(antraege)),
        list_auftraege=AsyncMock(return_value=list(auftraege)),
        list_maschinen=AsyncMock(return_value=list(maschinen)),
        list_kolonnen=AsyncMock(return_value=list(kolonnen)),
        list_qualifikationen=AsyncMock(return_value=list(qualifikationen)),
        list_planbare_ressourcen=AsyncMock(return_value=list(ressourcen)),
        list_primare_standorte=AsyncMock(return_value=standorte or {}),
        get_mitarbeiter=AsyncMock(return_value=None),
        get_einsatz=AsyncMock(return_value=None),
        has_approved_absence=AsyncMock(return_value=None),
        update_einsatz=AsyncMock(return_value=None),
    )
    monkeypatch.setattr(ps_mod, "PlanungstafelRepo", lambda session: repo)
    return repo


def ma(name="Anna Schmitt", abteilung="Montage", **kw):
    return SimpleNamespace(
        id=uuid4(), name=name, abteilung=abteilung,
        kolonne_id=None, qualifikation_id=None, is_active=True, **kw,
    )


def einsatz(mitarbeiter_id, *, datum=VON, slot="tag", auftrag_id=None,
            maschine_id=None, status="geplant", start_zeit=None, end_zeit=None):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=mitarbeiter_id, datum=datum, slot=slot,
        start_zeit=start_zeit, end_zeit=end_zeit, status=status, notiz=None,
        auftrag_id=auftrag_id, kolonne_id=None, maschine_id=maschine_id,
        is_storniert=False,
    )


def antrag(user_id, *, typ="krank", grund="Influenza, AU-Diagnose A09.1", status="genehmigt"):
    return SimpleNamespace(
        id=uuid4(), user_id=user_id, typ=typ, von_datum=VON, bis_datum=BIS,
        grund=grund, status=status, ablehnungsgrund=None,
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


@pytest.mark.asyncio
async def test_board_markiert_nicht_genehmigte_abwesenheit(monkeypatch):
    """Nur genehmigte Abwesenheiten blockieren — 'angezeigt' ist beantragt."""
    a = ma("Dana Klein")
    offen = antrag(a.id, typ="urlaub")
    offen.status = "angezeigt"
    make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[], antraege=[antrag(a.id), offen])
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter())
    assert [abw.genehmigt for abw in resp.zeilen[0].abwesenheiten] == [True, False]


@pytest.mark.asyncio
async def test_board_zaehlt_alle_aktiven_kolonnen_mitglieder(monkeypatch):
    """Die Kolonnen-Option traegt die Zahl aller aktiven Mitglieder — auch
    derer, die der Tafel-Filter ausblendet (mit ihnen rechnet der Batch)."""
    kolonne = SimpleNamespace(id=uuid4(), name="Kolonne A")
    a = SimpleNamespace(
        id=uuid4(), name="Nina Roth", abteilung="Montage",
        kolonne_id=kolonne.id, qualifikation_id=None, is_active=True,
    )
    repo = make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[], antraege=[], kolonnen=[kolonne])
    repo.kolonne_mitglieder_zaehler = AsyncMock(return_value={kolonne.id: 4})
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter())
    assert resp.optionen.kolonnen == [
        {"id": str(kolonne.id), "name": "Kolonne A", "mitglieder_zaehler": 4},
    ]
    repo.kolonne_mitglieder_zaehler.assert_awaited_once_with(tenant_id=TENANT)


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


BERLIN = (52.52, 13.405)
MUENCHEN = (48.137, 11.575)
NACHBAR = (52.54, 13.43)


def einsatzpaar(mitarbeiter_id, auftrag_1, auftrag_2, luecke_min):
    """Fruehschicht 07-15 Uhr, danach ein anderer Auftrag ab 15 Uhr + Luecke."""
    return [
        einsatz(mitarbeiter_id, slot="frueh", auftrag_id=auftrag_1,
                start_zeit=time(7, 0), end_zeit=time(15, 0)),
        einsatz(mitarbeiter_id, slot="spaet", auftrag_id=auftrag_2,
                start_zeit=time(15, luecke_min), end_zeit=time(23, 0)),
    ]


@pytest.mark.asyncio
async def test_board_verlangt_wegzeit_nach_entfernung(monkeypatch):
    """45 Min. Luecke reichen fuer den Puffer - aber nicht fuer die Fahrt
    Berlin -> Muenchen (rund 504 km, bei 45 km/h ca. 672 Min.): Hinweis am
    Folgeeinsatz."""
    a = ma("Oskar Lange")
    a1, a2 = uuid4(), uuid4()
    make_repo(monkeypatch, mitarbeiter=[a], einsaetze=einsatzpaar(a.id, a1, a2, 45), antraege=[],
              standorte={a1: BERLIN, a2: MUENCHEN})
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter())

    wegezeit = [k for k in resp.zeilen[0].konflikte if k.typ == "wegezeit"]
    assert len(wegezeit) == 1
    assert (wegezeit[0].mitarbeiter_id, wegezeit[0].datum, wegezeit[0].slot) == (a.id, VON, "spaet")
    assert wegezeit[0].hart is False
    assert "nur 45 min" in wegezeit[0].text and "Fahrt ca." in wegezeit[0].text


@pytest.mark.asyncio
async def test_board_laedt_die_standorte_einmal_fuer_alle_auftraege(monkeypatch):
    a = ma("Paula Frank")
    a1, a2 = uuid4(), uuid4()
    einsaetze = einsatzpaar(a.id, a1, a2, 45)
    repo = make_repo(monkeypatch, mitarbeiter=[a], einsaetze=einsaetze, antraege=[])
    service = PlanungstafelService(AsyncMock())
    resp = await service.board(tenant_id=TENANT, von=VON, bis=BIS, filter=BoardFilter())

    # Ohne Standort-Pins gilt weiter nur der Puffer: 45 Min. sind dann in Ordnung.
    assert [k for k in resp.zeilen[0].konflikte if k.typ == "wegezeit"] == []
    repo.list_primare_standorte.assert_awaited_once_with(
        tenant_id=TENANT, auftrag_ids=[a1, a2],
    )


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


# === Sick-Guard (§ 5 EFZG: angezeigte Krankmeldung blockiert) ================


@pytest.mark.asyncio
async def test_create_einsatz_blockiert_bei_angezeigter_krankmeldung(monkeypatch):
    """Eine nur angezeigte Krankmeldung blockiert wie ein genehmigter
    Antrag - serverseitig, unabhaengig von der Client-Vorschau."""
    a = ma("Jana Vogel")
    repo = make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[], antraege=[])
    repo.get_mitarbeiter.return_value = a
    repo.has_approved_absence.return_value = antrag(a.id, status="angezeigt")
    service = PlanungstafelService(AsyncMock())

    with pytest.raises(PlanungstafelFehler) as exc:
        await service.create_einsatz(
            tenant_id=TENANT, user_id=uuid4(),
            data=EinsatzRequest(mitarbeiter_id=a.id, datum=VON, slot="tag"),
        )
    assert exc.value.status_code == 422
    assert "angezeigte Abwesenheit (Krank mit LFZ)" in exc.value.text
    repo.has_approved_absence.assert_awaited_once_with(
        tenant_id=TENANT, mitarbeiter_id=a.id, datum=VON,
    )


@pytest.mark.asyncio
async def test_create_einsatz_ohne_abwesenheit_wird_angelegt(monkeypatch):
    a = ma("Kai Winkler")
    repo = make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[], antraege=[])
    repo.get_mitarbeiter.return_value = a
    session = AsyncMock()
    session.add = Mock()  # add() ist synchron; AsyncMock macht daraus eine Koroutine
    service = PlanungstafelService(session)

    einsatz_neu = await service.create_einsatz(
        tenant_id=TENANT, user_id=uuid4(),
        data=EinsatzRequest(mitarbeiter_id=a.id, datum=VON, slot="tag"),
    )
    assert einsatz_neu.mitarbeiter_id == a.id
    session.add.assert_called_once()
    repo.has_approved_absence.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_einsatz_ohne_mitarbeiter_id_umgeht_den_guard_nicht(monkeypatch):
    """Ein reines Verschieben ohne mitarbeiter_id im Payload prueft den
    gespeicherten Mitarbeiter - vorher sprang der Guard darueber hinweg."""
    a = ma("Lena Hahn")
    gespeichert = einsatz(a.id, datum=date(2026, 12, 8), slot="tag")
    repo = make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[gespeichert], antraege=[])
    repo.get_einsatz.return_value = gespeichert
    repo.get_mitarbeiter.return_value = a
    repo.has_approved_absence.return_value = antrag(a.id, status="angezeigt")
    service = PlanungstafelService(AsyncMock())

    with pytest.raises(PlanungstafelFehler) as exc:
        await service.update_einsatz(
            tenant_id=TENANT, einsatz_id=gespeichert.id,
            data=EinsatzRequest(datum=VON),  # VON = Tag der Krankmeldung
        )
    assert exc.value.status_code == 422
    repo.get_mitarbeiter.assert_awaited_once_with(tenant_id=TENANT, mitarbeiter_id=a.id)
    repo.has_approved_absence.assert_awaited_once_with(
        tenant_id=TENANT, mitarbeiter_id=a.id, datum=VON,
    )
    repo.update_einsatz.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_einsatz_absagen_trotz_krankmeldung_erlaubt(monkeypatch):
    """Absagen bleibt immer moeglich: sonst liesse sich ein Einsatz am Tag
    einer nachtraeglich angezeigten Krankmeldung nicht mehr beseitigen."""
    a = ma("Milan Peters")
    gespeichert = einsatz(a.id, slot="tag")
    repo = make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[gespeichert], antraege=[])
    repo.get_einsatz.return_value = gespeichert
    repo.get_mitarbeiter.return_value = a
    repo.has_approved_absence.return_value = antrag(a.id, status="angezeigt")
    repo.update_einsatz.return_value = gespeichert
    service = PlanungstafelService(AsyncMock())

    await service.update_einsatz(
        tenant_id=TENANT, einsatz_id=gespeichert.id,
        data=EinsatzRequest(datum=VON, status="abgesagt"),
    )
    repo.has_approved_absence.assert_not_awaited()
    assert repo.update_einsatz.await_args.kwargs["fields"]["status"] == "abgesagt"


@pytest.mark.asyncio
async def test_update_einsatz_ohne_abwesenheit_wird_gespeichert(monkeypatch):
    a = ma("Nora Bien")
    gespeichert = einsatz(a.id, slot="tag")
    repo = make_repo(monkeypatch, mitarbeiter=[a], einsaetze=[gespeichert], antraege=[])
    repo.get_einsatz.return_value = gespeichert
    repo.get_mitarbeiter.return_value = a
    repo.update_einsatz.return_value = gespeichert
    service = PlanungstafelService(AsyncMock())

    await service.update_einsatz(
        tenant_id=TENANT, einsatz_id=gespeichert.id, data=EinsatzRequest(datum=VON),
    )
    repo.update_einsatz.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_einsatz_mitarbeiter_nicht_im_mandant_404(monkeypatch):
    gespeichert = einsatz(uuid4(), slot="tag")
    repo = make_repo(monkeypatch, mitarbeiter=[], einsaetze=[gespeichert], antraege=[])
    repo.get_einsatz.return_value = gespeichert
    service = PlanungstafelService(AsyncMock())

    with pytest.raises(PlanungstafelFehler) as exc:
        await service.update_einsatz(
            tenant_id=TENANT, einsatz_id=gespeichert.id, data=EinsatzRequest(datum=VON),
        )
    assert exc.value.status_code == 404
    repo.has_approved_absence.assert_not_awaited()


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


def test_apply_filter_abteilung_und_status():
    z1 = zeile(abteilung="Montage", abwesenheiten=["A"])
    z2 = zeile(abteilung="Verwaltung", einsaetze=[SimpleNamespace(status="geplant")])
    assert apply_filter([z1, z2], BoardFilter(abteilung="Montage")) == [z1]
    assert apply_filter([z1, z2], BoardFilter(status="geplant")) == [z2]
    # 'abwesend' ist kein Einsatz-Status mehr: eine Zeile, die nur eine
    # Abwesenheit traegt, trifft den Statusfilter nicht.
    assert apply_filter([z1, z2], BoardFilter(status="abwesend")) == []


def test_apply_filter_nur_konflikte_und_maschine():
    mach_id = uuid4()
    z1 = zeile(konflikte=["K"], einsaetze=[SimpleNamespace(maschine_id=mach_id)])
    z2 = zeile(einsaetze=[])
    out = apply_filter([z1, z2], BoardFilter(nur_konflikte=True))
    assert out == [z1]
    out = apply_filter([z1, z2], BoardFilter(maschine_id=mach_id))
    assert out == [z1]
