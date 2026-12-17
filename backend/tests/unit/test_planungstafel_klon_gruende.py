"""
Woche kopieren (Planer 2.0, Slice 2) — die blockierenden Gründe je
Einsatz: Abwesenheit, Feiertag, Doppelbelegung, Maschine, Ruhezeit und
Bedienpflicht. Wegezeit bleibt ein Hinweis und blockiert nicht.
"""
from datetime import date, time, timedelta

import pytest

from app.services.planungstafel_zuweisung import pruefe_konflikte
from tests.unit.planungstafel_assistent_fixtures import (
    ANTRAG_GRUND, QUELLE, TAG, ZIEL, abwesenheit, auftrag, einsatz, kopieren,
    make_ass_repo, make_tafel_repo, maschinen_ressource, maschine,
    mitarbeiter_ressource, plan_qualifikation,
)
from tests.unit.planungstafel_zuweisung_fixtures import ma


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "typ", "label"),
    [("genehmigt", "urlaub", "Urlaub"), ("angezeigt", "krank", "Krank mit LFZ")],
)
async def test_abwesenheit_blockiert_ohne_antraggrund(status, typ, label):
    a = auftrag()
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[
            einsatz(mitarbeiter=anna, auftrag=a, datum=QUELLE + timedelta(days=t)) for t in range(3)
        ],
        mitarbeiter=[anna], auftraege=[a],
        abwesenheiten=[abwesenheit(anna, von=ZIEL, bis=ZIEL + timedelta(days=1), status=status, typ=typ)],
    )

    _, antwort = await kopieren(repo)

    assert [(u.typ, u.grund) for u in antwort.uebersprungen] == [(
        "abwesenheit",
        f"{label}: Anna ist vom {ZIEL:%d.%m.%Y} bis {ZIEL + timedelta(days=1):%d.%m.%Y} abwesend",
    )] * 2
    assert [e.datum for e in antwort.uebernommen] == [ZIEL + timedelta(days=2)]
    assert ANTRAG_GRUND not in antwort.model_dump_json()


@pytest.mark.asyncio
async def test_abwesenheit_ein_tag():
    a = auftrag()
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a)], mitarbeiter=[anna], auftraege=[a],
        abwesenheiten=[abwesenheit(anna, von=ZIEL, bis=ZIEL)],
    )

    _, antwort = await kopieren(repo)

    assert antwort.uebersprungen[0].grund == f"Urlaub: Anna ist am {TAG} abwesend"


@pytest.mark.asyncio
async def test_feiertag_blockiert_alle_zeilen():
    a = auftrag()
    anna, kran = ma("Anna"), maschinen_ressource("Kran")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a), einsatz(ressource=kran, auftrag=a, slot="frueh")],
        mitarbeiter=[anna], auftraege=[a], ressourcen=[kran],
    )
    ass = make_ass_repo(feiertage={ZIEL.isoformat(): "1. Weihnachtstag"})

    _, antwort = await kopieren(repo, ass)

    assert antwort.uebernommen == []
    assert [(u.name, u.typ, u.grund) for u in antwort.uebersprungen] == [
        ("Anna", "feiertag", f"Feiertag: 1. Weihnachtstag am {TAG}"),
        ("Kran", "feiertag", f"Feiertag: 1. Weihnachtstag am {TAG}"),
    ]


@pytest.mark.asyncio
async def test_doppelbelegung_gegen_den_bestand():
    a, c = auftrag("A"), auftrag("C")
    anna, ben = ma("Anna"), ma("Ben")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a), einsatz(mitarbeiter=ben, auftrag=a, slot="frueh")],
        bestand=[einsatz(mitarbeiter=anna, auftrag=c, datum=ZIEL)],
        mitarbeiter=[anna, ben], auftraege=[a, c],
    )

    _, antwort = await kopieren(repo)

    assert [(e.name, e.slot) for e in antwort.uebernommen] == [("Ben", "frueh")]
    uebersprungen = antwort.uebersprungen[0]
    assert (uebersprungen.name, uebersprungen.typ, uebersprungen.grund) == (
        "Anna", "doppelbelegung",
        f"Doppelbelegung: Anna ist am {TAG} zu dieser Zeit bereits eingeteilt",
    )
    assert (uebersprungen.datum, uebersprungen.slot, uebersprungen.auftrag_name) == (ZIEL, "tag", "A")


@pytest.mark.asyncio
async def test_doppelbelegung_zwischen_den_klonen():
    """Auch ein angenommener Klon belegt die Ressource fuer die naechsten."""
    a, b = auftrag("A"), auftrag("B")
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a), einsatz(mitarbeiter=anna, auftrag=b)],
        mitarbeiter=[anna], auftraege=[a, b],
    )

    _, antwort = await kopieren(repo)

    assert len(antwort.uebernommen) == 1
    assert antwort.uebersprungen[0].typ == "doppelbelegung"
    assert {antwort.uebernommen[0].auftrag_name, antwort.uebersprungen[0].auftrag_name} == {"A", "B"}


@pytest.mark.asyncio
async def test_ueberlappende_zeiten_blockieren():
    """frueh (06-14) und tag (08-17) sind verschiedene Slots, ueberlappen aber."""
    a, b = auftrag("A"), auftrag("B")
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a, slot="frueh"), einsatz(mitarbeiter=anna, auftrag=b)],
        mitarbeiter=[anna], auftraege=[a, b],
    )

    _, antwort = await kopieren(repo)

    assert [(e.slot, e.auftrag_name) for e in antwort.uebernommen] == [("frueh", "A")]
    assert (antwort.uebersprungen[0].typ, antwort.uebersprungen[0].auftrag_name) == (
        "doppelbelegung", "B",
    )


@pytest.mark.asyncio
async def test_maschinenkonflikt():
    a, c, m = auftrag("A"), auftrag("C"), maschine()
    anna, ben = ma("Anna"), ma("Ben")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a, maschine=m)],
        bestand=[einsatz(mitarbeiter=ben, auftrag=c, maschine=m, datum=ZIEL)],
        mitarbeiter=[anna, ben], auftraege=[a, c], maschinen=[m],
    )

    _, antwort = await kopieren(repo)

    assert antwort.uebernommen == []
    assert (antwort.uebersprungen[0].typ, antwort.uebersprungen[0].grund) == (
        "maschinenkonflikt", f"Maschinenkonflikt: die Maschine ist am {TAG} zu dieser Zeit bereits belegt",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("slot", "verletzt"), [("tag", True), ("spaet", True), ("frueh", True), ("nacht", False)],
)
async def test_ruhezeit_durch_den_vortag_im_bestand(slot, verletzt):
    a, c = auftrag("A"), auftrag("C")
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a, slot=slot)],
        bestand=[einsatz(
            mitarbeiter=anna, auftrag=c, datum=ZIEL - timedelta(days=1), slot="nacht",
            start=time(22, 0), end=time(6, 0),
        )],
        mitarbeiter=[anna], auftraege=[a, c],
    )

    _, antwort = await kopieren(repo)

    if verletzt:
        assert antwort.uebernommen == []
        assert (antwort.uebersprungen[0].typ, antwort.uebersprungen[0].grund) == (
            "ruhezeit", f"Ruhezeit: weniger als 11 h vor dem Einsatz am {TAG} für Anna",
        )
    else:
        assert [e.slot for e in antwort.uebernommen] == ["nacht"]
        assert antwort.uebersprungen == []


@pytest.mark.asyncio
async def test_ruhezeit_innerhalb_der_kopie():
    """Nachtschicht am Montag, frueh am Dienstag — der Klon der Nacht zaehlt."""
    a, b = auftrag("A"), auftrag("B")
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[
            einsatz(mitarbeiter=anna, auftrag=a, slot="nacht", start=time(22, 0), end=time(6, 0)),
            einsatz(mitarbeiter=anna, auftrag=b, datum=QUELLE + timedelta(days=1), slot="frueh"),
        ],
        mitarbeiter=[anna], auftraege=[a, b],
    )

    _, antwort = await kopieren(repo)

    assert [(e.datum, e.slot) for e in antwort.uebernommen] == [(ZIEL, "nacht")]
    uebersprungen = antwort.uebersprungen[0]
    assert (uebersprungen.typ, uebersprungen.datum) == ("ruhezeit", ZIEL + timedelta(days=1))


@pytest.mark.asyncio
async def test_wegezeit_ist_nur_hinweis():
    """frueh und spaet am selben Tag ohne Pause: das Board warnt, die Kopie nimmt beide."""
    a, b = auftrag("A"), auftrag("B")
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[
            einsatz(mitarbeiter=anna, auftrag=a, slot="frueh"),
            einsatz(mitarbeiter=anna, auftrag=b, slot="spaet"),
        ],
        mitarbeiter=[anna], auftraege=[a, b],
    )
    hinweis = pruefe_konflikte(
        ziel_typ="mitarbeiter", objekt=anna, datum=ZIEL, slot="spaet", auftrag_id=b.id,
        maschine_id=None,
        andere=[einsatz(mitarbeiter=anna, auftrag=a, datum=ZIEL, slot="frueh")],
        maschinen_belegung=set(), standorte={},
    )

    _, antwort = await kopieren(repo)

    assert [(k.typ, k.hart) for k in hinweis] == [("wegezeit", False)]
    assert [(e.slot, e.auftrag_name) for e in antwort.uebernommen] == [("frueh", "A"), ("spaet", "B")]
    assert antwort.uebersprungen == []


def _kran_woche(a, anna, kran):
    """Anna und der Kran am selben Auftrag — der Klon der Anna ist der Bediener."""
    return make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a), einsatz(ressource=kran, auftrag=a, slot="frueh")],
        mitarbeiter=[anna], auftraege=[a], ressourcen=[kran],
    )


@pytest.mark.asyncio
async def test_bedienpflicht_ohne_nachweis_blockiert_die_maschine():
    kran = maschinen_ressource("Kran", pflicht=plan_qualifikation())
    a, anna = auftrag(), ma("Anna")
    ass = make_ass_repo(mitarbeiter_ressourcen=[mitarbeiter_ressource(anna)])

    _, antwort = await kopieren(_kran_woche(a, anna, kran), ass)

    assert [(e.name, e.slot) for e in antwort.uebernommen] == [("Anna", "tag")]
    uebersprungen = antwort.uebersprungen[0]
    assert (uebersprungen.name, uebersprungen.typ) == ("Kran", "qualifikation")
    assert uebersprungen.grund == (
        f"Bedienpflicht: Kein qualifizierter Bediener für Kran am {TAG} (erforderlich: KRAN)"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("gueltig_bis", "uebernommen"),
    [(None, True), (date(2027, 12, 31), True), (ZIEL, True), (ZIEL - timedelta(days=1), False)],
)
async def test_bedienpflicht_zaehlt_nur_gueltige_nachweise(gueltig_bis, uebernommen):
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    a, anna = auftrag(), ma("Anna")
    ass = make_ass_repo(mitarbeiter_ressourcen=[mitarbeiter_ressource(anna, (pflicht, gueltig_bis))])

    _, antwort = await kopieren(_kran_woche(a, anna, kran), ass)

    if uebernommen:
        assert [e.name for e in antwort.uebernommen] == ["Anna", "Kran"]
        assert antwort.uebersprungen == []
    else:
        assert [e.name for e in antwort.uebernommen] == ["Anna"]
        assert [u.typ for u in antwort.uebersprungen] == ["qualifikation"]


@pytest.mark.asyncio
async def test_bedienpflicht_durch_bediener_im_bestand():
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    a, ben = auftrag(), ma("Ben")
    repo = make_tafel_repo(
        quelle=[einsatz(ressource=kran, auftrag=a)],
        bestand=[einsatz(mitarbeiter=ben, auftrag=a, datum=ZIEL)],
        mitarbeiter=[ben], auftraege=[a], ressourcen=[kran],
    )
    ass = make_ass_repo(mitarbeiter_ressourcen=[mitarbeiter_ressource(ben, (pflicht, None))])

    _, antwort = await kopieren(repo, ass)

    assert [e.name for e in antwort.uebernommen] == ["Kran"]
    assert antwort.uebersprungen == []


@pytest.mark.asyncio
async def test_bedienpflicht_zaehlt_nur_denselben_tag():
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    a, anna = auftrag(), ma("Anna")
    repo = make_tafel_repo(
        quelle=[
            einsatz(ressource=kran, auftrag=a),
            einsatz(mitarbeiter=anna, auftrag=a, datum=QUELLE + timedelta(days=1)),
        ],
        mitarbeiter=[anna], auftraege=[a], ressourcen=[kran],
    )
    ass = make_ass_repo(mitarbeiter_ressourcen=[mitarbeiter_ressource(anna, (pflicht, None))])

    _, antwort = await kopieren(repo, ass)

    assert [e.name for e in antwort.uebernommen] == ["Anna"]
    assert [u.typ for u in antwort.uebersprungen] == ["qualifikation"]


@pytest.mark.asyncio
async def test_ruhezeit_mit_fruehem_eigenem_start():
    """Der fruehe Start des Klons zaehlt: mit dem Slot-Standard waere es
    genau 11 h, mit dem eigenen Start nur 10 h — das blockiert."""
    a, c = auftrag("A"), auftrag("C")
    anna = ma("Anna")
    repo = make_tafel_repo(
        quelle=[einsatz(mitarbeiter=anna, auftrag=a, slot="tag", start=time(7, 0))],
        bestand=[einsatz(
            mitarbeiter=anna, auftrag=c, datum=ZIEL - timedelta(days=1), slot="spaet",
            start=time(14, 0), end=time(21, 0),
        )],
        mitarbeiter=[anna], auftraege=[a, c],
    )

    _, antwort = await kopieren(repo)

    assert antwort.uebernommen == []
    assert (antwort.uebersprungen[0].typ, antwort.uebersprungen[0].grund) == (
        "ruhezeit", f"Ruhezeit: weniger als 11 h vor dem Einsatz am {TAG} für Anna",
    )
