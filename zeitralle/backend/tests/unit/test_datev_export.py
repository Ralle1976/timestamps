"""DATEV-Lohnartenexport: Format, Kodierung, Injection-Schutz, Determinismus."""
from dataclasses import replace
from decimal import Decimal
from uuid import uuid4

import pytest

from app.services.analytics_auswertung import MitarbeiterKennzahlen
from app.services.datev_export import (
    LOHNART_FEIERTAGSSTUNDEN,
    LOHNART_NACHTSTUNDEN,
    LOHNART_NORMALSTUNDEN,
    LOHNART_SONNTAGSSTUNDEN,
    LOHNART_UEBERSTUNDEN,
    datev_lohnarten_csv,
)


def kennzahlen(**overrides) -> MitarbeiterKennzahlen:
    basis = dict(
        user_id=uuid4(),
        name="Max Mustermann",
        personalnummer="0042",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("170.00"),
        saldo_stunden=Decimal("10.00"),
        kumulativ_saldo_stunden=Decimal("10.00"),
        urlaub_stunden=Decimal("0.00"),
        krank_stunden=Decimal("0.00"),
        nacht_stunden=Decimal("4.00"),
        sonntag_stunden=Decimal("2.00"),
        feiertag_stunden=Decimal("1.00"),
        pausen_verstoesse=0,
        tages_verstoesse=0,
        ruhezeit_verstoesse=0,
        tage=20,
        compliance_status="gruen",
        warnungen=(),
    )
    basis.update(overrides)
    return MitarbeiterKennzahlen(**basis)


def _text(inhalt: bytes) -> str:
    return inhalt.decode("utf-8-sig")


def test_kopfzeile_und_semikolon_trennung():
    text = _text(datev_lohnarten_csv([kennzahlen()], "11/2026"))
    kopf = text.split("\r\n")[0]

    assert kopf == "Personalnummer;Lohnart;Bezeichnung;Wert;Einheit;Buchungstext"


def test_utf8_bom_ist_default():
    inhalt = datev_lohnarten_csv([kennzahlen()], "11/2026")

    assert inhalt.startswith(b"\xef\xbb\xbf")


def test_cp1252_ohne_bom_und_mit_umlaut_byte():
    inhalt = datev_lohnarten_csv(
        [kennzahlen(personalnummer="Müller")], "11/2026", encoding="cp1252"
    )

    assert not inhalt.startswith(b"\xef\xbb\xbf")
    assert b"M\xfcller;1000;" in inhalt


def test_dezimalkomma_und_lohnarten():
    text = _text(datev_lohnarten_csv([kennzahlen()], "11/2026"))
    zeilen = text.split("\r\n")

    # 170 Ist - 10 Ueberstunden (Saldo +10) = 160 Normalstunden (keine Doppelzaehlung!)
    assert "0042;1000;Normalstunden;160,00;STD;Normalstunden 11/2026" in zeilen
    assert "0042;1001;Ueberstunden;10,00;STD;Ueberstunden 11/2026" in zeilen
    assert "0042;1010;Nachtstunden;4,00;STD;Nachtstunden 11/2026" in zeilen
    assert "0042;1020;Sonntagsstunden;2,00;STD;Sonntagsstunden 11/2026" in zeilen
    assert "0042;1030;Feiertagsstunden;1,00;STD;Feiertagsstunden 11/2026" in zeilen


def test_normalstunden_sind_arbeitszeit_ohne_abwesenheitsgutschrift():
    k = kennzahlen(urlaub_stunden=Decimal("8.00"), krank_stunden=Decimal("4.00"))
    text = _text(datev_lohnarten_csv([k], "11/2026"))

    # 170 ist - 8 Urlaub - 4 Krank - 10 Ueberstunden = 148 Normalstunden
    assert "0042;1000;Normalstunden;148,00;STD" in text


def test_festgehalt_exportiert_keine_stundenlohn_normalstunden():
    k = kennzahlen(ist_festgehalt=True)
    text = _text(datev_lohnarten_csv([k], "11/2026"))
    assert f";{LOHNART_NORMALSTUNDEN};" not in text
    assert "0042;1001;Ueberstunden;10,00;STD" in text


def test_negative_ueberstunden_bleiben_zahlen_ohne_quote():
    k = kennzahlen(saldo_stunden=Decimal("-7.50"))
    text = _text(datev_lohnarten_csv([k], "11/2026"))

    assert "0042;1001;Ueberstunden;-7,50;STD" in text
    assert "';-7,50" not in text


def test_null_werte_werden_ausgelassen():
    k = kennzahlen(
        nacht_stunden=Decimal("0.00"),
        sonntag_stunden=Decimal("0.00"),
        feiertag_stunden=Decimal("0.00"),
        saldo_stunden=Decimal("0.00"),
    )
    text = _text(datev_lohnarten_csv([k], "11/2026"))

    assert LOHNART_NORMALSTUNDEN in text
    for lohnart in (
        LOHNART_UEBERSTUNDEN,
        LOHNART_NACHTSTUNDEN,
        LOHNART_SONNTAGSSTUNDEN,
        LOHNART_FEIERTAGSSTUNDEN,
    ):
        assert f";{lohnart};" not in text


def test_personalnummer_mit_formel_wird_entschaerft():
    k = kennzahlen(personalnummer="=cmd|' /C calc'!A0")
    text = _text(datev_lohnarten_csv([k], "11/2026"))

    assert "\r\n'=cmd|' /C calc'!A0;1000;" in text
    assert "\r\n=cmd" not in text


def test_fehlende_personalnummer_wird_deterministisch_ersetzt():
    k = kennzahlen(personalnummer=None)
    text = _text(datev_lohnarten_csv([k], "11/2026"))

    assert f"U{k.user_id.hex[:8].upper()};1000;" in text


def test_sortierung_nach_personalnummer_ist_deterministisch():
    k_b = kennzahlen(personalnummer="B-200")
    k_a = kennzahlen(personalnummer="A-100")
    text = _text(datev_lohnarten_csv([k_b, k_a], "11/2026"))
    zeilen = [z for z in text.split("\r\n") if z]

    assert zeilen[1].startswith("A-100;")
    assert zeilen[2].startswith("A-100;")
    assert zeilen[-1].startswith("B-200;")


def test_unbekannte_kodierung_wird_abgelehnt():
    with pytest.raises(ValueError):
        datev_lohnarten_csv([kennzahlen()], "11/2026", encoding="latin-9")


def test_leere_liste_liefert_nur_kopfzeile():
    text = _text(datev_lohnarten_csv([], "11/2026"))

    assert text.strip() == "Personalnummer;Lohnart;Bezeichnung;Wert;Einheit;Buchungstext"


def test_ersatz_personalnummer_aendert_sich_nicht_mit_dem_zeitraum():
    k = kennzahlen(personalnummer=None)
    november = _text(datev_lohnarten_csv([k], "11/2026"))
    dezember = _text(datev_lohnarten_csv([replace(k)], "12/2026"))

    ersatz = f"U{k.user_id.hex[:8].upper()}"
    assert ersatz in november
    assert ersatz in dezember
