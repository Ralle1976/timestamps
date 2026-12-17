"""Tabellen-Export (CSV/XLSX/PDF) fuer die Auswertungs-Portfolio-Berichte.

Ein Fusshinweis steht in allen drei Formaten an fester Stelle: CSV/XLSX als
letzte Zeile ueber die volle Breite, PDF als Fusszeile auf jeder Seite. Die
Struktur ist damit unabhaengig vom Inhalt - Auswerter finden die Zeile immer.

Ein optionaler Kopf (`kopf`) steht vor der Tabelle: CSV als mit "#" beginnende
Zeilen, XLSX als erste Zeilen, PDF unter dem Untertitel auf jeder Seite.
"""
import csv
from decimal import Decimal
import io
from typing import Any, List, Sequence

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.services.export_generators import sanitize_csv_value

_FUSS_FONT = "Helvetica"
_FUSS_GROESSE = 7
_FUSS_ZEILENHOCH = 9


def _zelle(cell: Any) -> Any:
    if cell is None:
        return ""
    if isinstance(cell, bool):
        return "ja" if cell else "nein"
    if isinstance(cell, (int, float)):
        return cell
    if isinstance(cell, Decimal):
        return float(cell)
    return sanitize_csv_value(str(cell))


def _fusszeile(headers: Sequence[str], fussnote: str) -> List[Any]:
    # Text in der ersten Spalte, dahinter Leerezellen: eine Zeile ueber die volle Breite
    return [sanitize_csv_value(fussnote)] + [""] * (len(headers) - 1)


def csv_bytes(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    fussnote: str = "",
    kopf: Sequence[str] = (),
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    for zeile in kopf:
        writer.writerow([f"# {sanitize_csv_value(zeile)}"])
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_zelle(cell) for cell in row])
    if fussnote:
        writer.writerow(_fusszeile(headers, fussnote))
    return buf.getvalue().encode("utf-8-sig")


def xlsx_bytes(
    sheet_title: str,
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    fussnote: str = "",
    kopf: Sequence[str] = (),
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]
    for zeile in kopf:
        ws.append([sanitize_csv_value(zeile)])
    ws.append([str(h) for h in headers])
    for row in rows:
        ws.append([_zelle(cell) for cell in row])
    if fussnote:
        ws.append(_fusszeile(headers, fussnote))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _umbrechen(text: str, max_breite: float) -> List[str]:
    """Woerterumbruch fuer die Fusszeile (ein einzelnes ueberlanges Wort bleibt stehen)."""
    zeilen: List[str] = []
    for wort in text.split():
        kandidat = f"{zeilen[-1]} {wort}" if zeilen else wort
        if zeilen and stringWidth(kandidat, _FUSS_FONT, _FUSS_GROESSE) <= max_breite:
            zeilen[-1] = kandidat
        else:
            zeilen.append(wort)
    return zeilen


def _latein(text: str) -> str:
    # Helvetica kennt kein Euro- oder Pfeilzeichen; fehlende Zeichen werden ersetzt
    return text.encode("latin-1", "replace").decode("latin-1")


def pdf_bytes(
    titel: str,
    untertitel: str,
    headers: Sequence[str],
    widths: Sequence[int],
    rows: Sequence[Sequence[Any]],
    fussnote: str = "",
    kopf: Sequence[str] = (),
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4), pageCompression=0, invariant=1)
    page_w, page_h = landscape(A4)
    rand = 32
    fusszeilen = [
        _latein(zeile) for zeile in _umbrechen(fussnote, page_w - 2 * rand)
    ]
    # jede Kopfzeile faengt auf einer eigenen Zeile an
    kopfzeilen = [
        _latein(zeile) for eintrag in kopf for zeile in _umbrechen(eintrag, page_w - 2 * rand)
    ]
    # ohne Fusszeile gilt wie bisher 38; mit Fusszeile bleibt die Tabelle ueber ihr
    tabelle_unten = max(38, 14 + len(fusszeilen) * _FUSS_ZEILENHOCH + 14)

    def _draw_header(y_start: float) -> float:
        c.setFont("Helvetica-Bold", 13)
        c.drawString(rand, y_start, _latein(titel))
        c.setFont("Helvetica", 8.5)
        c.drawString(rand, y_start - 14, _latein(untertitel))
        y = y_start - 32
        for zeile in kopfzeilen:
            c.drawString(rand, y, zeile)
            y -= _FUSS_ZEILENHOCH
        c.setFillColor(colors.HexColor("#e5e7eb"))
        c.rect(rand, y - 4, sum(widths), 16, stroke=0, fill=1)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 8)
        x = rand
        for h, w in zip(headers, widths):
            c.drawString(x + 2, y, _latein(str(h)[:22]))
            x += w
        return y - 16

    def _draw_fusszeile() -> None:
        if not fusszeilen:
            return
        c.setFont(_FUSS_FONT, _FUSS_GROESSE)
        c.setFillColor(colors.HexColor("#4b5563"))
        for i, zeile in enumerate(fusszeilen):
            c.drawString(rand, 14 + (len(fusszeilen) - 1 - i) * _FUSS_ZEILENHOCH, zeile)
        c.setFillColor(colors.black)

    y = _draw_header(page_h - 40)
    c.setFont("Helvetica", 7.8)
    for row in rows:
        if y < tabelle_unten:
            _draw_fusszeile()
            c.showPage()
            y = _draw_header(page_h - 40)
            c.setFont("Helvetica", 7.8)
        x = rand
        for cell, w in zip(row, widths):
            txt = ("" if cell is None else str(cell))[:34]
            c.drawString(x + 2, y, txt.encode("latin-1", "replace").decode("latin-1"))
            x += w
        y -= 14
    _draw_fusszeile()
    c.save()
    return buf.getvalue()
