"""Unit-Tests Wave 10B: BMF-Pauschalen-Registry (Standard, Dokument, Pruefsumme, Bewertung je Tag)."""
from dataclasses import replace
from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.services import vma
from app.services.bmf_bewertung import bewerte_aktualitaet, version_fuer_datum
from app.services.bmf_registry import (
    GEWAHRLEISTUNGSHINWEIS,
    STANDARD_KENNUNG,
    Bestaetigung,
    dokument_pruefen,
    pruefsumme_berechnen,
    standard_version,
)
from tests.unit.bmf_fixtures import STANDARD, bestaetigt, dokument, version

# 1. Mitgelieferter Standard ----------------------------------------------------


def test_standard_ist_die_tabelle_aus_vma():
    assert STANDARD.kennung == STANDARD_KENNUNG
    assert STANDARD.quelle_typ == "fixture"
    assert len(STANDARD.pauschalen) == len(vma.AUSLANDS_PAUSCHALEN_BMF)
    at, ch = STANDARD.pauschalen[1], STANDARD.pauschalen[3]
    assert (at["code"], at["vma_24h_eur"], at["vma_8h_eur"], at["uebernachtung_eur"]) == (
        "AT", "50.00", "33.00", "117.00",
    )
    assert (ch["code"], ch["land"], ch["stadt"], ch["uebernachtung_eur"]) == (
        "CH-BERN", "Schweiz", "Bern", "195.00",
    )
    assert STANDARD.gueltig_ab == date.fromisoformat(vma.BMF_GUELTIG_AB)
    assert STANDARD.stand_datum == date.fromisoformat(vma.BMF_SCHREIBEN_DATUM)
    assert standard_version() is STANDARD


# 2. Dokument-Pruefung ----------------------------------------------------------


def test_dokument_wird_normalisiert():
    dokument_objekt, saetze = dokument_pruefen(dokument())
    assert dokument_objekt.kennung == "bmf-ausland-2027"
    assert [satz["code"] for satz in saetze] == ["DE", "AT", "FR-PARIS"]
    assert saetze[0] == dict(STANDARD.pauschalen[0])
    assert saetze[1]["vma_24h_eur"] == "52.00"
    assert (saetze[2]["vma_24h_eur"], saetze[2]["vma_8h_eur"], saetze[2]["uebernachtung_eur"]) == (
        "60.00", "40.50", "165.00",
    )
    assert saetze[2]["stadt"] == "Paris" and saetze[1]["stadt"] is None
    assert saetze[1]["waehrung"] == "EUR"


def test_dokument_mit_eigener_inlandzeile_bleibt():
    _, saetze = dokument_pruefen(dokument(pauschalen=[
        {"code": "DE", "land": "Deutschland", "vma_24h_eur": "30.00", "vma_8h_eur": "15.00", "uebernachtung_eur": "20.00"},
        dokument()["pauschalen"][0],
    ]))
    assert [satz["code"] for satz in saetze] == ["DE", "AT"]
    assert saetze[0]["vma_24h_eur"] == "30.00"


def test_inlandzeile_kommt_aus_dem_standard():
    # unabhaengig davon, an welcher Stelle der Standard die Inland-Zeile fuehrt
    _, saetze = dokument_pruefen(dokument())
    inland = next(p for p in vma.AUSLANDS_PAUSCHALEN_BMF if p.code == "DE")
    assert saetze[0]["code"] == "DE" and saetze[0]["land"] == inland.land
    assert saetze[0]["vma_24h_eur"] == f"{inland.vma_24h_eur:.2f}"


@pytest.mark.parametrize(
    "aenderung",
    [
        {"kennung": "BMF 2027"},
        {"kennung": "ab"},
        # der Namensraum der mitgelieferten Staende ist gesperrt: ein Import darunter verdraengte den Standard
        {"kennung": STANDARD_KENNUNG},
        {"kennung": "bmf-standard-2027-kopie"},
        {"gueltig_ab": "1999-01-01"},
        {"stand_datum": "2101-01-01"},
        {"quelle_hinweis": "x"},
        {"quelle_url": "ftp://example.com/tabelle"},
        {"pauschalen": []},
        {"pauschalen": [
            {"code": "AT", "land": "Österreich", "vma_24h_eur": "50.00", "vma_8h_eur": "33.00", "uebernachtung_eur": "117.00"},
            {"code": "AT", "land": "Oesterreich", "vma_24h_eur": "50.00", "vma_8h_eur": "33.00", "uebernachtung_eur": "117.00"},
        ]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"vma_24h_eur": "-5.00"}]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"vma_24h_eur": "52.001"}]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"vma_24h_eur": "abc"}]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"vma_8h_eur": "60.00"}]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"code": "1A"}]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"waehrung": "USD"}]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"land": ""}]},
        {"pauschalen": [dokument()["pauschalen"][0] | {"bemerkung": "unbekanntes Feld"}]},
        {"unbekannt": "extra-Feld"},
    ],
)
def test_unzulaessiges_dokument(aenderung):
    with pytest.raises(ValidationError):
        dokument_pruefen(dokument(**aenderung))


# 3. Pruefsumme -----------------------------------------------------------------


def test_pruefsumme_unabhaengig_von_reihenfolge():
    _, saetze = dokument_pruefen(dokument())
    assert pruefsumme_berechnen(saetze) == pruefsumme_berechnen(list(reversed(saetze)))
    assert len(STANDARD.pruefsumme) == 64
    geaendert = [dict(satz) for satz in saetze]
    geaendert[1]["vma_24h_eur"] = "53.00"
    assert pruefsumme_berechnen(geaendert) != pruefsumme_berechnen(saetze)


# 4. Bewertung je Tag ------------------------------------------------------------


def test_standard_ohne_bestaetigung():
    eintrag = bewerte_aktualitaet(date(2026, 6, 15), [STANDARD], [])
    assert eintrag["status"] == "standard"
    assert eintrag["bestaetigt"] is False and eintrag["veraltet"] is True
    assert eintrag["geladen"] is False
    assert (eintrag["stand_jahr"], eintrag["kennung"]) == (2026, STANDARD_KENNUNG)
    assert GEWAHRLEISTUNGSHINWEIS in eintrag["warnung"] and "2026" in eintrag["warnung"]
    assert "mitgelieferter Standard" in eintrag["hinweis"]


def test_passende_bestaetigung():
    eintrag = bewerte_aktualitaet(date(2026, 6, 15), [STANDARD], [bestaetigt(2026, STANDARD)])
    assert eintrag["status"] == "bestaetigt"
    assert eintrag["warnung"] == "" and eintrag["veraltet"] is False
    assert eintrag["bestaetigt_am"] == "2026-12-10T09:30:00+00:00"
    assert "geprüft und bestätigt" in eintrag["hinweis"]


def test_bestaetigungsdatum_steht_in_berliner_zeit():
    # 23:30 UTC ist in Berlin schon der Folgetag
    stand = version()
    spaet = replace(
        bestaetigt(2027, stand), bestaetigt_am=datetime(2027, 1, 5, 23, 30, tzinfo=timezone.utc)
    )
    eintrag = bewerte_aktualitaet(date(2027, 1, 10), [STANDARD, stand], [spaet])
    assert eintrag["bestaetigt_am"] == "2027-01-05T23:30:00+00:00"
    assert eintrag["hinweis"] == (
        "BMF-Pauschalen 2027: Tabellenstand vom 2026-12-04 (gültig ab 2027-01-01) "
        "am 2027-01-06 geprüft und bestätigt."
    )


@pytest.mark.parametrize("abweichung", [{"jahr": 2027}, {"kennung": "anderer-stand"}, {"pruefsumme": "0" * 64}])
def test_bestaetigung_gilt_nur_exakt(abweichung):
    bestaetigung = Bestaetigung(**{**bestaetigt(2026, STANDARD).__dict__, **abweichung})
    eintrag = bewerte_aktualitaet(date(2026, 6, 15), [STANDARD], [bestaetigung])
    assert eintrag["status"] == "standard"


def test_vor_erstem_beginn_fehlt_der_stand():
    eintrag = bewerte_aktualitaet(date(2025, 6, 15), [STANDARD], [])
    assert eintrag["status"] == "fehlt" and eintrag["geladen"] is False
    for feld in ("stand_jahr", "bmf_schreiben_datum", "gueltig_ab", "kennung", "quelle_url", "bestaetigt_am"):
        assert eintrag[feld] is None, feld
    assert "Für das Jahr 2025 sind keine BMF-Auslandspauschalen geladen" in eintrag["warnung"]


def test_import_gilt_ab_seinem_beginn():
    stand = version()
    versionen = [STANDARD, stand]
    assert version_fuer_datum(versionen, date(2026, 12, 31)) is STANDARD
    assert version_fuer_datum(versionen, date(2027, 1, 1)) is stand

    ohne = bewerte_aktualitaet(date(2027, 1, 10), versionen, [])
    assert ohne["status"] == "standard" and ohne["geladen"] is True
    assert ohne["kennung"] == "bmf-ausland-2027" and "2027" in ohne["warnung"]

    mit = bewerte_aktualitaet(date(2027, 1, 10), versionen, [bestaetigt(2027, stand)])
    assert mit["status"] == "bestaetigt" and mit["geladen"] is True


def test_gleicher_beginn_import_vor_standard():
    import_alt = version(gueltig_ab=date(2026, 1, 1), stand_datum=date(2026, 6, 1), kennung="alt")
    import_neu = version(gueltig_ab=date(2026, 1, 1), stand_datum=date(2026, 11, 1), kennung="neu")
    versionen = [STANDARD, import_alt, import_neu]
    assert version_fuer_datum(versionen, date(2026, 6, 15)) is import_neu
    assert version_fuer_datum([STANDARD, import_alt], date(2026, 6, 15)) is import_alt


def test_standard_enthaelt_amtliche_bmf_quelle_und_dach_fr_saetze():
    assert STANDARD.quelle_url == vma.BMF_QUELLE_URL
    assert STANDARD.quelle_url.startswith("https://www.bundesfinanzministerium.de/")
    by_code = {satz["code"]: satz for satz in STANDARD.pauschalen}
    assert (by_code["DE"]["vma_24h_eur"], by_code["DE"]["vma_8h_eur"]) == ("28.00", "14.00")
    assert (by_code["AT"]["vma_24h_eur"], by_code["AT"]["vma_8h_eur"], by_code["AT"]["uebernachtung_eur"]) == (
        "50.00", "33.00", "117.00",
    )
    assert (by_code["CH"]["vma_24h_eur"], by_code["CH"]["vma_8h_eur"], by_code["CH"]["uebernachtung_eur"]) == (
        "70.00", "47.00", "195.00",
    )
    assert (by_code["FR"]["vma_24h_eur"], by_code["FR"]["vma_8h_eur"], by_code["FR"]["uebernachtung_eur"]) == (
        "53.00", "36.00", "105.00",
    )
    assert (by_code["FR-PARIS"]["vma_24h_eur"], by_code["FR-PARIS"]["vma_8h_eur"], by_code["FR-PARIS"]["uebernachtung_eur"]) == (
        "58.00", "39.00", "159.00",
    )


def test_letzte_pruefung_spiegelt_bestaetigung():
    unbestaetigt = bewerte_aktualitaet(date(2026, 6, 15), [STANDARD], [])
    assert unbestaetigt["letzte_pruefung"] is None
    assert unbestaetigt["quelle_url"] == vma.BMF_QUELLE_URL

    best = bewerte_aktualitaet(date(2026, 6, 15), [STANDARD], [bestaetigt(2026, STANDARD)])
    assert best["letzte_pruefung"] == best["bestaetigt_am"] == "2026-12-10T09:30:00+00:00"
