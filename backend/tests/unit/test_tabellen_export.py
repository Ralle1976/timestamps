"""Fusshinweis des BMF-Zustands in den Tabellen-Exporten (CSV/XLSX/PDF) des Leistungsnachweises."""
import csv
import io
from datetime import date

from openpyxl import load_workbook
from reportlab.lib.pagesizes import A4, landscape

from app.services.bmf_bewertung import bewerte_zeitraum, export_fussnote
from app.services.bmf_registry import standard_version
from app.services.portfolio_leistungsnachweis import export_leistungsnachweis
from app.services.tabellen_export import _umbrechen, csv_bytes, pdf_bytes, xlsx_bytes

HEADERS = ["Nr.", "Auftrag", "VMA EUR"]
ROWS = [["1", "Neubau Kita", "50.0"]]
FUSSNOTE = (
    "BMF-Pauschalen 2026: mitgelieferter Standard vom 2025-12-05 "
    "(gültig ab 2026-01-01), nicht bestätigt - ohne Gewähr."
)


def _zeilen(inhalt: bytes) -> list:
    return list(csv.reader(io.StringIO(inhalt.decode("utf-8-sig")), delimiter=";"))


def _seiten(inhalt: bytes) -> int:
    return inhalt.count(b"/Type /Page\n")


def test_csv_ohne_fussnote_unveraendert():
    assert _zeilen(csv_bytes(HEADERS, ROWS)) == [HEADERS] + ROWS


def test_csv_fussnote_letzte_zeile_voller_breite():
    assert _zeilen(csv_bytes(HEADERS, ROWS, FUSSNOTE)) == [HEADERS] + ROWS + [[FUSSNOTE, "", ""]]


def test_xlsx_ohne_fussnote_unveraendert():
    ws = load_workbook(io.BytesIO(xlsx_bytes("Leistungsnachweis", HEADERS, ROWS))).active
    assert ws.max_row == 2 and ws.title == "Leistungsnachweis"


def test_xlsx_fussnote_ist_letzte_zeile():
    ws = load_workbook(io.BytesIO(xlsx_bytes("Leistungsnachweis", HEADERS, ROWS, FUSSNOTE))).active
    assert ws.max_row == 3
    assert ws.cell(row=3, column=1).value == FUSSNOTE
    assert all(ws.cell(row=3, column=i).value in (None, "") for i in (2, 3))


def test_pdf_ohne_fussnote():
    inhalt = pdf_bytes("Titel", "Untertitel", HEADERS, [40, 200, 60], ROWS)
    assert inhalt.startswith(b"%PDF")
    assert b"BMF-Pauschalen" not in inhalt


def test_pdf_fussnote_steht_auf_jeder_seite():
    rows = [[str(i), "Neubau Kita", 50.0] for i in range(120)]  # mehr als eine Seite

    inhalt = pdf_bytes("Titel", "Untertitel", HEADERS, [40, 200, 60], rows, FUSSNOTE)

    assert _seiten(inhalt) >= 2
    # reportlab schreibt Umlaute oktal-escapet, deshalb nur ASCII-Fragmente
    assert inhalt.count(b"(BMF-Pauschalen 2026: mitgelieferter Standard") == _seiten(inhalt)
    assert inhalt.count(b"ohne Gew\\344hr.) Tj") == _seiten(inhalt)


def test_pdf_lange_fussnote_wird_umbrochen():
    rows = [[str(i), "Neubau Kita", 50.0] for i in range(120)]
    fussnote = " ".join(
        f"BMF-Pauschalen {jahr}: Tabellenstand vom 01.01.{jahr} geprueft und bestaetigt."
        for jahr in range(2020, 2030)
    )

    inhalt = pdf_bytes("Titel", "Untertitel", HEADERS, [40, 200, 60], rows, fussnote)

    # jede umbrochene Zeile steht auf jeder Seite: am Ende geht nichts verloren
    assert len(_umbrechen(fussnote, landscape(A4)[0] - 64)) >= 3
    for zeile in _umbrechen(fussnote, landscape(A4)[0] - 64):
        assert inhalt.count(b"(" + zeile.encode() + b") Tj") == _seiten(inhalt), zeile


def test_leistungsnachweis_fussnote_alle_formate():
    aktualitaet = bewerte_zeitraum(date(2026, 12, 1), date(2026, 12, 13), [standard_version()], [])
    daten = {
        "zeitraum": {"von": "2026-12-01", "bis": "2026-12-13"},
        "bereich": "laufend",
        "auftraege": [],
        "bmf_aktualitaet": aktualitaet,
    }
    fussnote = export_fussnote(aktualitaet)
    assert fussnote.startswith("BMF-Pauschalen 2026:") and "ohne Gewähr" in fussnote

    zeilen = _zeilen(export_leistungsnachweis(daten, "csv"))
    assert zeilen[-1] == [fussnote] + [""] * 11
    ws = load_workbook(io.BytesIO(export_leistungsnachweis(daten, "xlsx"))).active
    assert ws.cell(row=ws.max_row, column=1).value == fussnote
    assert b"(BMF-Pauschalen 2026:" in export_leistungsnachweis(daten, "pdf")


def test_leistungsnachweis_nennt_den_fallback():
    aktualitaet = {**bewerte_zeitraum(date(2026, 12, 1), date(2026, 12, 13), [standard_version()], []), "fallback": True}
    daten = {
        "zeitraum": {"von": "2026-12-01", "bis": "2026-12-13"},
        "bereich": "laufend",
        "auftraege": [],
        "bmf_aktualitaet": aktualitaet,
    }
    letzte = _zeilen(export_leistungsnachweis(daten, "csv"))[-1]
    assert letzte[0].startswith("BMF-Pauschalen: Registry nicht lesbar")
    assert len(letzte) == 12
