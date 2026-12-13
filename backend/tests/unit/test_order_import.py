"""CSV/Excel-Import: Kopf-Aliase, Validierung, Kodierung, XLSX-Dispatch."""
import io
from datetime import date

import pytest

from app.services import order_import


def csv_bytes(text: str, encoding: str = "utf-8-sig") -> bytes:
    return text.encode(encoding)


def test_erkennt_semikolon_kopfzeile_und_aliase():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Projektnummer;Kunde\nBaustelle A;P-1;Musterbau\n")
    )

    assert len(zeilen) == 1
    assert zeilen[0].zeilennummer == 2
    assert zeilen[0].name == "Baustelle A"
    assert zeilen[0].nummer == "P-1"
    assert zeilen[0].kunde == "Musterbau"
    assert zeilen[0].gueltig


def test_erkennt_komma_als_trennzeichen():
    zeilen = order_import.parse_csv(
        csv_bytes("Auftrag,Auftragsnummer\nBaustelle B,B-2\n")
    )

    assert zeilen[0].name == "Baustelle B"
    assert zeilen[0].nummer == "B-2"


def test_deutsche_datumsformate_werden_gelesen():
    zeilen = order_import.parse_csv(
        csv_bytes(
            "Name;Auftragsnummer;Startdatum;Endedatum\n"
            "A;1;01.11.2026;30.11.2026\n"
        )
    )

    assert zeilen[0].start_datum == date(2026, 11, 1)
    assert zeilen[0].ende_datum == date(2026, 11, 30)


def test_iso_und_kompaktes_datum_werden_gelesen():
    assert order_import.normalisiere_datum("2026-11-01") == date(2026, 11, 1)
    assert order_import.normalisiere_datum("20261101") == date(2026, 11, 1)
    assert order_import.normalisiere_datum("") is None
    assert order_import.normalisiere_datum("31.02.2026") is None


def test_fehlende_nummer_ist_ein_fehler():
    zeilen = order_import.parse_csv(csv_bytes("Name;Kunde\nOhne Nummer;X\n"))

    assert not zeilen[0].gueltig
    assert any("Auftragsnummer" in f for f in zeilen[0].fehler)


def test_fehlender_name_ist_ein_fehler():
    zeilen = order_import.parse_csv(csv_bytes("Name;Auftragsnummer\n;1\n"))

    assert any("Name fehlt" in f for f in zeilen[0].fehler)


def test_unbekannter_status_ist_ein_fehler():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Auftragsnummer;Status\nA;1;erledigt\n")
    )

    assert any("Status" in f for f in zeilen[0].fehler)


def test_ende_vor_start_ist_ein_fehler():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Auftragsnummer;Startdatum;Endedatum\nA;1;30.11.2026;01.11.2026\n")
    )

    assert any("vor dem Startdatum" in f for f in zeilen[0].fehler)


def test_unlesbares_datum_ist_ein_fehler():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Auftragsnummer;Startdatum\nA;1;naechste Woche\n")
    )

    assert any("nicht lesbar" in f for f in zeilen[0].fehler)


def test_leere_zeilen_werden_uebersprungen():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Auftragsnummer\nA;1\n;;\n")
    )

    assert len(zeilen) == 1


def test_kopfzeile_ohne_bekannte_spalte_wirft():
    with pytest.raises(ValueError):
        order_import.parse_csv(csv_bytes("Foo;Bar\n1;2\n"))


def test_cp1252_umlaut_wird_korrekt_gelesen():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Auftragsnummer\nBaustelle Müller;1\n", encoding="cp1252")
    )

    assert zeilen[0].name == "Baustelle Müller"


def test_utf8_ohne_bom_wird_gelesen():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Auftragsnummer\nBaustelle Öß;1\n", encoding="utf-8")
    )

    assert zeilen[0].name == "Baustelle Öß"


def test_excel_wird_an_der_zip_signatur_erkannt():
    from openpyxl import Workbook

    mappe = Workbook()
    blatt = mappe.active
    blatt.append(["Name", "Auftragsnummer"])
    blatt.append(["Baustelle XLSX", "X-1"])
    puffer = io.BytesIO()
    mappe.save(puffer)

    zeilen = order_import.parse_tabelle(puffer.getvalue(), "upload.bin")

    assert zeilen[0].name == "Baustelle XLSX"
    assert zeilen[0].nummer == "X-1"


def test_zu_grosse_datei_wird_abgelehnt():
    with pytest.raises(ValueError):
        order_import.parse_tabelle(b"x" * (order_import.MAX_BYTES + 1), "gross.csv")


def test_zu_viele_zeilen_werden_gedeckelt():
    kopf = "Name;Auftragsnummer\n"
    zeilen = "".join(f"A{i};{i}\n" for i in range(order_import.MAX_ZEILEN + 50))

    geparst = order_import.parse_csv(csv_bytes(kopf + zeilen))

    assert len(geparst) == order_import.MAX_ZEILEN


def test_vorlage_hat_die_erwarteten_spalten():
    text = order_import.csv_vorlage().decode("utf-8-sig")

    assert text.split("\r\n")[0] == (
        "Name;Auftragsnummer;Kunde;Adresse;Beschreibung;Startdatum;Endedatum;Status"
    )


def test_formel_bleibt_text_und_wird_nicht_ausgewertet():
    zeilen = order_import.parse_csv(
        csv_bytes("Name;Auftragsnummer\n=cmd|' /C calc'!A0;1\n")
    )

    assert zeilen[0].name.startswith("=cmd")
