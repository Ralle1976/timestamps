"""
TimeStamps Backend - PDF-Monatsbericht (Analytics)

Erzeugt offline und deterministisch ein PDF mit reportlab (kein Cloud-
Dienst, keine externen Assets): Kopf, Tabelle je Mitarbeiter mit Soll/Ist/
Saldo, Zuschlagsstunden, ArbZG-Verstoessen und Ampel, Summenzeile.

Determinismus fuer Tests: pageCompression=0 (Text bleibt lesbar) und
invariant=1 (feste PDF-ID/Zeitstempel). Der Erstellungszeitpunkt steht
als Text im Dokument und wird vom Aufrufer uebergeben.
"""
import io
from datetime import date, datetime
from typing import Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from app.services.analytics_auswertung import (
    MitarbeiterKennzahlen,
    SummenKennzahlen,
)
from app.utils.download_headers import dezimal_de

_SEITENGROESSE = landscape(A4)
_RAND = 36
_ZEILEN_HOEHE = 16
_KOPF_HOEHE = 18

# (Titel, Breite, rechtsbuendig?)
_SPALTEN = (
    ("Mitarbeiter", 150, False),
    ("Pers.-Nr.", 60, False),
    ("Soll", 46, True),
    ("Ist", 46, True),
    ("Saldo", 50, True),
    ("Kumuliert", 58, True),
    ("Nacht", 44, True),
    ("Sonntag", 48, True),
    ("Feiertag", 52, True),
    ("§4", 26, True),
    ("§3", 26, True),
    ("§5", 26, True),
    ("Ampel", 48, False),
)

_STATUS_FARBE = {
    "gruen": colors.HexColor("#15803d"),
    "gelb": colors.HexColor("#b45309"),
    "rot": colors.HexColor("#b91c1c"),
    "keine_daten": colors.HexColor("#6b7280"),
}
_STATUS_TEXT = {
    "gruen": "gruen",
    "gelb": "gelb",
    "rot": "rot",
    "keine_daten": "-",
}


def _pdf_text(wert: object) -> str:
    """Helvetica ist latin-1-kodiert; nicht darstellbare Zeichen -> '?'."""
    text = str(wert if wert is not None else "").replace("\r", " ").replace("\n", " ")
    return text.encode("latin-1", "replace").decode("latin-1")


def _draw_text(
    c: canvas.Canvas,
    x: float,
    y: float,
    text: str,
    *,
    font: str = "Helvetica",
    size: int = 8,
    rechts: bool = False,
) -> None:
    c.setFont(font, size)
    if rechts:
        c.drawRightString(x, y, _pdf_text(text))
    else:
        c.drawString(x, y, _pdf_text(text))


def _tabellenkopf(c: canvas.Canvas, y: float) -> None:
    breite = sum(spalte[1] for spalte in _SPALTEN)
    c.setFillColor(colors.HexColor("#e5e7eb"))
    c.rect(_RAND, y - 4, breite, _KOPF_HOEHE, stroke=0, fill=1)
    c.setFillColor(colors.black)
    x = _RAND
    for titel, spaltenbreite, rechts in _SPALTEN:
        if rechts:
            _draw_text(c, x + spaltenbreite - 2, y, titel, font="Helvetica-Bold", rechts=True)
        else:
            _draw_text(c, x + 2, y, titel, font="Helvetica-Bold")
        x += spaltenbreite


def _zeile(c: canvas.Canvas, y: float, k: MitarbeiterKennzahlen, fett: bool = False) -> None:
    font = "Helvetica-Bold" if fett else "Helvetica"
    werte = (
        k.name,
        k.personalnummer or "-",
        dezimal_de(k.soll_stunden),
        dezimal_de(k.ist_stunden),
        dezimal_de(k.saldo_stunden),
        dezimal_de(k.kumulativ_saldo_stunden),
        dezimal_de(k.nacht_stunden),
        dezimal_de(k.sonntag_stunden),
        dezimal_de(k.feiertag_stunden),
        str(k.pausen_verstoesse),
        str(k.tages_verstoesse),
        str(k.ruhezeit_verstoesse),
        _STATUS_TEXT.get(k.compliance_status, k.compliance_status),
    )
    x = _RAND
    for (titel, spaltenbreite, rechts), wert in zip(_SPALTEN, werte):
        if titel == "Ampel":
            c.setFillColor(_STATUS_FARBE.get(k.compliance_status, colors.black))
            _draw_text(c, x + 2, y, wert, font=font)
            c.setFillColor(colors.black)
        elif rechts:
            _draw_text(c, x + spaltenbreite - 2, y, wert, font=font, rechts=True)
        else:
            _draw_text(c, x + 2, y, wert, font=font)
        x += spaltenbreite


def _summenzeile(
    c: canvas.Canvas, y: float, summe: SummenKennzahlen
) -> None:
    font = "Helvetica-Bold"
    werte = (
        f"Summe ({summe.mitarbeiter})",
        "",
        dezimal_de(summe.soll_stunden),
        dezimal_de(summe.ist_stunden),
        dezimal_de(summe.saldo_stunden),
        dezimal_de(summe.kumulativ_saldo_stunden),
        dezimal_de(summe.nacht_stunden),
        dezimal_de(summe.sonntag_stunden),
        dezimal_de(summe.feiertag_stunden),
        str(summe.pausen_verstoesse),
        str(summe.tages_verstoesse),
        str(summe.ruhezeit_verstoesse),
        _STATUS_TEXT.get(summe.compliance_status, summe.compliance_status),
    )
    c.setStrokeColor(colors.HexColor("#111827"))
    c.line(_RAND, y + _ZEILEN_HOEHE - 3, _RAND + sum(s[1] for s in _SPALTEN), y + _ZEILEN_HOEHE - 3)
    x = _RAND
    for (titel, spaltenbreite, rechts), wert in zip(_SPALTEN, werte):
        if titel == "Ampel":
            c.setFillColor(_STATUS_FARBE.get(summe.compliance_status, colors.black))
            _draw_text(c, x + 2, y, wert, font=font)
            c.setFillColor(colors.black)
        elif rechts:
            _draw_text(c, x + spaltenbreite - 2, y, wert, font=font, rechts=True)
        else:
            _draw_text(c, x + 2, y, wert, font=font)
        x += spaltenbreite


def monatsbericht_pdf(
    *,
    titel: str,
    zeitraum_label: str,
    von: date,
    bis: date,
    mandant: str,
    kennzahlen: Sequence[MitarbeiterKennzahlen],
    summe: SummenKennzahlen,
    erstellt_am: datetime,
) -> bytes:
    """Monats-/Wochenbericht als PDF-Bytes (offline, deterministisch)."""
    puffer = io.BytesIO()
    c = canvas.Canvas(
        puffer,
        pagesize=_SEITENGROESSE,
        pageCompression=0,
        invariant=1,
    )
    breite, hoehe = _SEITENGROESSE
    c.setTitle(_pdf_text(titel))
    c.setAuthor("TimeStamps")
    c.setSubject(_pdf_text(f"{zeitraum_label} ({von.isoformat()} bis {bis.isoformat()})"))

    seite = 1
    y = hoehe - 50
    _draw_text(c, _RAND, y, titel, font="Helvetica-Bold", size=16)
    _draw_text(
        c, _RAND, y - 18,
        f"Mandant: {mandant}   Zeitraum: {zeitraum_label} "
        f"({von.strftime('%d.%m.%Y')} - {bis.strftime('%d.%m.%Y')})",
        size=9,
    )
    _draw_text(
        c, _RAND, y - 32,
        f"Erstellt: {erstellt_am.strftime('%d.%m.%Y %H:%M')} UTC   "
        f"Mitarbeiter: {len(kennzahlen)}",
        size=9,
    )

    y = hoehe - 110
    _tabellenkopf(c, y)
    y -= _ZEILEN_HOEHE

    for k in kennzahlen:
        if y < 70:
            _draw_text(c, breite - _RAND, 24, f"Seite {seite}", rechts=True)
            c.showPage()
            seite += 1
            y = hoehe - 60
            _tabellenkopf(c, y)
            y -= _ZEILEN_HOEHE
        _zeile(c, y, k)
        y -= _ZEILEN_HOEHE

    if y < 90:
        _draw_text(c, breite - _RAND, 24, f"Seite {seite}", rechts=True)
        c.showPage()
        seite += 1
        y = hoehe - 60
    _summenzeile(c, y, summe)
    y -= _ZEILEN_HOEHE + 6

    if (
        summe.pausen_verstoesse
        or summe.tages_verstoesse
        or summe.ruhezeit_verstoesse
    ):
        _draw_text(
            c, _RAND, y,
            f"ArbZG-Auffaelligkeiten: {summe.pausen_verstoesse} Pausen- (§4), "
            f"{summe.tages_verstoesse} Tageszeit- (§3), "
            f"{summe.ruhezeit_verstoesse} Ruhezeit- (§5) Verstoesse.",
            size=8,
        )
        y -= 12
    schutz_mitarbeiter = sum(1 for k in kennzahlen if k.schutz_warnungen)
    if schutz_mitarbeiter:
        _draw_text(
            c, _RAND, y,
            f"JArbSchG/MuSchG-Hinweise: {schutz_mitarbeiter} Mitarbeiter "
            f"(Details in der App unter Auswertung).",
            size=8,
        )
        y -= 12
    _draw_text(
        c, _RAND, y,
        "Zuschlagsstunden sind netto (Pausen innerhalb des Zuschlagsfensters "
        "abgezogen). Ampel: rot = ArbZG-Verstoss, gelb = Sonn-/Feiertagsarbeit.",
        size=7,
    )

    _draw_text(c, breite - _RAND, 24, f"Seite {seite}", rechts=True)
    c.showPage()
    c.save()
    return puffer.getvalue()
