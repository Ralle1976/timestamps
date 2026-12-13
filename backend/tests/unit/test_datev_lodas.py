"""DATEV LODAS ASCII: Satzarten, Feldregeln, Validator, Encoding."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.services.datev_lodas import (
    BEWEGUNG_SATZART,
    KOPF_SATZART,
    LodasKopf,
    lodas_ascii,
    validiere_lodas_ascii,
)
from app.services.lohn_positionen import LohnartPosition

KOPF = LodasKopf(
    beraternummer="1234567",
    mandantennummer="98765",
    wirtschaftsjahr_beginn=date(2026, 1, 1),
    zeitraum_von=date(2026, 11, 1),
    zeitraum_bis=date(2026, 11, 30),
    erstellt_am=date(2026, 12, 8),
    mandant="Musterbau GmbH",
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


def _text(inhalt: bytes) -> str:
    return inhalt.decode("cp1252")


def test_kopf_ist_erste_zeile_mit_satzart_100():
    zeilen = _text(lodas_ascii([position()], KOPF)).split("\r\n")

    assert zeilen[0] == "100;1234567;98765;2026-01-01;2026-11-01;2026-11-30;2026-12-08;Musterbau GmbH"


def test_bewegung_hat_satzart_200_und_dezimalkomma():
    zeilen = _text(lodas_ascii([position()], KOPF)).split("\r\n")

    assert zeilen[1] == (
        "200;0042;1000;Normalstunden;170,00;STD;KOST1;2026-11-01;2026-11-30;NEU"
    )


def test_letzte_zeile_hat_crlf_und_kein_bom():
    inhalt = lodas_ascii([position()], KOPF)

    assert inhalt.endswith(b"\r\n")
    assert not inhalt.startswith(b"\xef\xbb\xbf")


def test_negative_korrektur_bleibt_zahl():
    zeilen = _text(
        lodas_ascii([position(wert=Decimal("-7.50"), korrektur_typ="KORREKTUR")], KOPF)
    ).split("\r\n")

    assert ";−7,50;".replace("−", "-") in zeilen[1]
    assert "'-" not in zeilen[1]


def test_kopf_ohne_positionen_liefert_nur_kopfzeile():
    zeilen = [z for z in _text(lodas_ascii([], KOPF)).split("\r\n") if z]

    assert len(zeilen) == 1
    assert zeilen[0].startswith(KOPF_SATZART)


def test_validator_akzeptiert_erzeugte_datei():
    inhalt = lodas_ascii([position(), position(lohnart="1001", wert=Decimal("5.00"))], KOPF)

    assert validiere_lodas_ascii(_text(inhalt)) == []


def test_validator_meldet_fehlenden_kopfsatz():
    text = "200;0042;1000;Normalstunden;170,00;STD;KOST1;2026-11-01;2026-11-30;NEU\r\n"

    meldungen = [f.meldung for f in validiere_lodas_ascii(text)]

    assert any("Kopfsatz 100 fehlt" in m for m in meldungen)


def test_validator_meldet_unbekannte_satzart():
    text = _text(lodas_ascii([], KOPF))
    text += "300;irgendwas\r\n"

    meldungen = [f"{f.feld}:{f.meldung}" for f in validiere_lodas_ascii(text)]

    assert any("Unbekannte Satzart" in m for m in meldungen)


def test_validator_meldet_falsche_spaltenzahl():
    zeile = "200;0042;1000;zu kurz\r\n"
    text = _text(lodas_ascii([], KOPF)) + zeile

    meldungen = [f.meldung for f in validiere_lodas_ascii(text)]

    assert any("Spalten" in m for m in meldungen)


def test_validator_meldet_nichtnumerische_lohnart():
    inhalt = lodas_ascii([position(lohnart="AB12")], KOPF)

    meldungen = [f.meldung for f in validiere_lodas_ascii(_text(inhalt))]

    assert any("numerisch" in m for m in meldungen)


def test_validator_meldet_zu_lange_personalnummer():
    inhalt = lodas_ascii([position(personalnummer="12345678901")], KOPF)

    meldungen = [f"{f.feld}: {f.meldung}" for f in validiere_lodas_ascii(_text(inhalt))]

    assert any(f.startswith("Personalnummer") for f in meldungen)


def test_validator_meldet_unbekanntes_korrektur_kennzeichen():
    inhalt = lodas_ascii([position(korrektur_typ="IRGENDWAS")], KOPF)

    meldungen = [f.meldung for f in validiere_lodas_ascii(_text(inhalt))]

    assert any("Korrektur" in m for m in meldungen)


def test_validator_meldet_kaputtes_datum():
    text = _text(lodas_ascii([], KOPF)).replace("2026-11-01", "01.11.2026")

    meldungen = [f"{f.feld}: {f.meldung}" for f in validiere_lodas_ascii(text)]

    assert any("kein ISO-Datum" in m for m in meldungen)


def test_unbekannte_kodierung_wird_abgelehnt():
    with pytest.raises(ValueError):
        lodas_ascii([position()], KOPF, encoding="utf-16")


def test_formel_in_personalnummer_wird_entschaerft():
    inhalt = lodas_ascii([position(personalnummer="=cmd|' /C calc'!A0")], KOPF)
    text = _text(inhalt)

    assert ";'=cmd|' /C calc'!A0;" in text
    assert ";=cmd" not in text


def test_personalnummer_mit_umlaut_in_cp1252():
    inhalt = lodas_ascii([position(personalnummer="Müller")], KOPF)

    assert b"M\xfcller" in inhalt
