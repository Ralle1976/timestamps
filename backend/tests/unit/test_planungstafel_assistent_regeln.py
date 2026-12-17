"""
Die Regel-Bausteine des Planungstafel-Assistenten (Planer 2.0, Slice 2):
die Uebersetzung der MS-9-Bedienpflicht auf Tafel-Einsaetze und die
Satzbausteine der Gruende.
"""
from datetime import date

import pytest

from app.services.planung_konflikt import BLOCKIERT, BEDIENER_FEHLT
from tests.unit.planungstafel_assistent_fixtures import (
    ANTRAG_GRUND, TAG, TENANT, ZIEL, abwesenheit, auftrag, einsatz,
    maschinen_ressource, mitarbeiter_ressource, plan_qualifikation,
)
from app.services.planungstafel_bedienpflicht import (
    bediener_konflikte, index_je_auftrag_tag, pflichten_index, pruefung,
)
from app.services.planungstafel_gruende import abwesenheit_text, konflikt_text
from tests.unit.planungstafel_zuweisung_fixtures import ma


def test_pruefung_uebersetzt_die_ressource():
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    anna = ma("Anna")
    ressource = mitarbeiter_ressource(anna, (pflicht, None))

    pruefung_kran, pruefung_anna = pruefung(kran), pruefung(ressource)

    assert (pruefung_kran.ressource_id, pruefung_kran.name, pruefung_kran.typ) == (kran.id, "Kran", "maschine")
    assert pruefung_kran.benoetigte_qualifikation == (pflicht.id, "KRAN")
    assert pruefung_anna.benoetigte_qualifikation is None
    assert [(n.qualifikation_id, n.code, n.gueltig_bis) for n in pruefung_anna.qualifikationen] == [
        (pflicht.id, "KRAN", None),
    ]


def test_pflichten_index_nur_maschinen_mit_pflicht():
    kran = maschinen_ressource("Kran", pflicht=plan_qualifikation())
    ohne = maschinen_ressource("Bagger")
    anna = ma("Anna")

    index = pflichten_index([kran, ohne, mitarbeiter_ressource(anna, (plan_qualifikation(), None))])

    assert list(index) == [kran.id]


def test_index_je_auftrag_tag():
    a, b = auftrag(), auftrag("B")
    erster = einsatz(auftrag=a, datum=ZIEL)
    anderer_tag = einsatz(auftrag=a, datum=ZIEL.replace(day=15))
    zweiter_auftrag = einsatz(auftrag=b, datum=ZIEL)
    ohne_auftrag = einsatz(datum=ZIEL)

    index = index_je_auftrag_tag([erster, anderer_tag, ohne_auftrag, zweiter_auftrag])

    assert index == {
        (a.id, ZIEL): [erster],
        (a.id, ZIEL.replace(day=15)): [anderer_tag],
        (b.id, ZIEL): [zweiter_auftrag],
    }


@pytest.mark.parametrize(
    ("gueltig_bis", "blockiert"),
    [(None, False), (ZIEL, False), (ZIEL.replace(year=2027), False), (ZIEL.replace(day=13), True)],
)
def test_bediener_konflikte_gueltigkeit(gueltig_bis, blockiert):
    """gueltig_bis am Stichtag zaehlt noch, einen Tag davor nicht mehr."""
    pflicht = plan_qualifikation()
    kran = maschinen_ressource("Kran", pflicht=pflicht)
    anna = ma("Anna")

    konflikte = bediener_konflikte([kran], [mitarbeiter_ressource(anna, (pflicht, gueltig_bis))], ZIEL)

    if not blockiert:
        assert konflikte == []
        return
    assert [(k.typ, k.grad, k.meldung, k.ressource_id) for k in konflikte] == [(
        BEDIENER_FEHLT, BLOCKIERT,
        f"Kein qualifizierter Bediener für Kran am {TAG} (erforderlich: KRAN)", kran.id,
    )]


def test_bediener_konflikte_ohne_pflicht():
    kran = maschinen_ressource("Kran")

    assert bediener_konflikte([kran], [], ZIEL) == []


def test_konflikt_text_mit_datum():
    assert konflikt_text("ruhezeit", name="Anna", tag=ZIEL) == (
        f"Ruhezeit: weniger als 11 h vor dem Einsatz am {TAG} für Anna"
    )
    with pytest.raises(KeyError):
        konflikt_text("wegezeit", name="Anna", tag=ZIEL)


def test_abwesenheit_text_ohne_antraggrund():
    anna = ma("Anna")

    ein_tag = abwesenheit_text(abwesenheit(anna, von=ZIEL, bis=ZIEL), "Anna")
    zeitraum = abwesenheit_text(
        abwesenheit(anna, von=ZIEL, bis=ZIEL.replace(day=16), typ="fortbildung"), "Anna",
    )

    assert ein_tag == f"Urlaub: Anna ist am {TAG} abwesend"
    assert zeitraum == "Fortbildung: Anna ist vom 14.12.2026 bis 16.12.2026 abwesend"
    assert ANTRAG_GRUND not in ein_tag + zeitraum
