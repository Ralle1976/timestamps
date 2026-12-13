"""DATEV LuG: feste Satzlaenge, Centbetraege, Standard.ini, Validator."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.services.datev_lug import (
    DATEI_NAME_BEWEGUNGEN,
    SATZLAENGE,
    SUMME_SATZART,
    LugKopf,
    bewegungsdaten_ascii,
    betrag_cent,
    standard_ini,
    validiere_bewegungsdaten,
)
from app.services.lohn_positionen import LohnartPosition

KOPF = LugKopf(
    mandantennummer="98765",
    beraternummer="1234567",
    zeitraum_von=date(2026, 11, 1),
    zeitraum_bis=date(2026, 11, 30),
    erstellt_am=date(2026, 12, 8),
)


def position(**overrides) -> LohnartPosition:
    basis = dict(
        mitarbeiter_id=uuid4(),
        personalnummer="0042",
        mitarbeiter_name="Max Mustermann",
        lohnart="1000",
        bezeichnung="Normalstunden",
        wert=Decimal("170.00"),
        einheit="STD",
        kostenstelle="KOST1",
        zeitraum_von=date(2026, 11, 1),
        zeitraum_bis=date(2026, 11, 30),
    )
    basis.update(overrides)
    return LohnartPosition(**basis)


def _zeilen(inhalt: bytes):
    return inhalt.decode("cp1252").split("\r\n")[:-1]


def test_betrag_cent_ist_elfstellig_mit_vorzeichen():
    assert betrag_cent(Decimal("170.00")) == "00000017000"
    assert betrag_cent(Decimal("-7.50")) == "-0000000750"
    assert betrag_cent(Decimal("0.00")) == "00000000000"


def test_alle_saetze_haben_die_feste_laenge():
    zeilen = _zeilen(bewegungsdaten_ascii([position()], KOPF))

    assert [len(z) for z in zeilen] == [SATZLAENGE, SATZLAENGE, SATZLAENGE]


def test_kopf_enthaelt_mandant_berater_und_monate():
    kopf = _zeilen(bewegungsdaten_ascii([], KOPF))[0]

    assert kopf[:2] == "10"
    assert kopf[2:12].strip() == "98765"
    assert kopf[12:22].strip() == "1234567"
    assert kopf[22:30] == "20261208"
    assert kopf[30:36] == "202611"
    assert kopf[36:42] == "202611"


def test_bewegungssatz_felder_an_den_dokumentierten_positionen():
    zeile = _zeilen(bewegungsdaten_ascii([position()], KOPF))[1]

    assert zeile[:2] == "11"
    assert zeile[2:12].strip() == "0042"
    assert zeile[12:18].strip() == "1000"
    assert zeile[18:29].strip() == "00000017000"
    assert zeile[29] == "V"
    assert zeile[30:40].strip() == "KOST1"
    assert zeile[40:50].strip() == ""
    assert zeile[50:80].strip() == "Normalstunden"


def test_summe_zaehlt_zeilen_und_betraege():
    zeilen = _zeilen(
        bewegungsdaten_ascii(
            [position(), position(lohnart="1001", wert=Decimal("10.00"))], KOPF
        )
    )

    summe = zeilen[-1]
    assert summe[:2] == SUMME_SATZART
    assert summe[2:10] == "00000002"
    assert summe[10:21].strip() == "00000018000"


def test_negative_werte_bleiben_negativ():
    zeilen = _zeilen(
        bewegungsdaten_ascii([position(wert=Decimal("-7.50"), korrektur_typ="STORNO")], KOPF)
    )

    assert zeilen[1][18:29].strip() == "-0000000750"
    assert "Storno" in zeilen[1]


def test_validator_akzeptiert_erzeugte_datei():
    inhalt = bewegungsdaten_ascii([position()], KOPF)

    assert validiere_bewegungsdaten(inhalt.decode("cp1252")) == []


def test_validator_meldet_falsche_satzlaenge():
    text = bewegungsdaten_ascii([], KOPF).decode("cp1252") + "11;zu-kurz\r\n"

    meldungen = [f.feld for f in validiere_bewegungsdaten(text)]

    assert "Satzlaenge" in meldungen


def test_validator_meldet_fehlenden_summensatz():
    zeilen = bewegungsdaten_ascii([position()], KOPF).decode("cp1252").split("\r\n")
    text = "\r\n".join(zeilen[:-2]) + "\r\n"

    meldungen = [f.meldung for f in validiere_bewegungsdaten(text)]

    assert any("Summensatz 12" in m for m in meldungen)


def test_standard_ini_beschreibt_datei_und_zeitraum():
    ini = standard_ini(KOPF).decode("cp1252")

    assert "[Allgemein]" in ini
    assert "[Daten]" in ini
    assert f"Bewegungsdaten={DATEI_NAME_BEWEGUNGEN}" in ini
    assert f"Satzlaenge={SATZLAENGE}" in ini
    assert "Zeichensatz=CP1252" in ini
    assert "Von=2026-11-01" in ini
    assert "Bis=2026-11-30" in ini


def test_standard_ini_ist_cp1252_und_crlf():
    inhalt = standard_ini(KOPF)

    assert b"\r\n" in inhalt
    assert not inhalt.startswith(b"\xef\xbb\xbf")


def test_unbekannte_kodierung_wird_abgelehnt():
    with pytest.raises(ValueError):
        bewegungsdaten_ascii([position()], KOPF, encoding="utf-8")


def test_lange_bezeichnung_wird_auf_das_feld_gekuerzt():
    zeile = _zeilen(
        bewegungsdaten_ascii([position(bezeichnung="X" * 100)], KOPF)
    )[1]

    assert zeile[50:80] == "X" * 30
    assert len(zeile) == SATZLAENGE
