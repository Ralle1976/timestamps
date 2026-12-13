"""
TimeStamps Backend - Kunden-Stundennachweis als PDF (MS 13)

Pure function: approved time-sheet rows of one order become a printable
evidence document for the customer - header with tenant, order, customer and
period, one line per employee and day, sums per employee, signature lines, a
document number and a SHA-256 checksum of the content. Deterministic (invariant
PDF, no compression), so the same rows always produce the same bytes.
"""
import hashlib
import io
from datetime import date, datetime
from decimal import Decimal
from typing import Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.stundenzettel_service import KundennachweisDaten
from app.utils.schichtpaarung import LOKALE_ZEITZONE, aware

_RAND = 42
_ZEILEN_HOEHE = 15
_SEITENGROESSE = A4
_ZEILEN_PRO_SEITE = 34
_WOCHENTAGE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")

_ZEILEN_SPALTEN = (
    ("Mitarbeiter", 210, False),
    ("Datum", 90, False),
    ("Tag", 40, False),
    ("Stunden", 70, True),
)
_SUMMEN_SPALTEN = (
    ("Mitarbeiter", 340, False),
    ("Stunden", 70, True),
)


def _text(wert: object) -> str:
    """Helvetica is latin-1; characters outside it become '?'."""
    roh = str(wert if wert is not None else "").replace("\r", " ").replace("\n", " ")
    return roh.encode("latin-1", "replace").decode("latin-1")


def _stunden(wert: Decimal) -> str:
    return f"{Decimal(str(wert)).quantize(Decimal('0.01')):.2f}".replace(".", ",")


def _datums_text(wert: date) -> str:
    return wert.strftime("%d.%m.%Y")


def belegnummer(daten: KundennachweisDaten) -> str:
    """SN-<auftrag_nummer>-<von>-<bis>; without an order number its short id."""
    nummer = daten.auftrag_nummer or daten.auftrag_id.hex[:8]
    return f"SN-{nummer}-{daten.von.isoformat()}-{daten.bis.isoformat()}"


def inhalt_hash(zeilen: Sequence) -> str:
    """SHA-256 over the canonical rows, independent of their order in memory."""
    kanonisch = "\n".join(
        f"{zeile.mitarbeiter_name}|{zeile.datum.isoformat()}|{_stunden(zeile.stunden)}"
        for zeile in sorted(zeilen, key=lambda z: (z.mitarbeiter_name, z.datum))
    )
    return hashlib.sha256(kanonisch.encode("utf-8")).hexdigest()


def _tabellenkopf(c: canvas.Canvas, y: float, spalten) -> float:
    breite = sum(spalte[1] for spalte in spalten)
    c.setFillColor(colors.HexColor("#e5e7eb"))
    c.rect(_RAND, y - 4, breite, 16, stroke=0, fill=1)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 8)
    x = _RAND
    for titel, spaltenbreite, rechts in spalten:
        if rechts:
            c.drawRightString(x + spaltenbreite - 2, y, _text(titel))
        else:
            c.drawString(x + 2, y, _text(titel))
        x += spaltenbreite
    return y - _ZEILEN_HOEHE


def _werte_zeile(c: canvas.Canvas, y: float, spalten, werte, fett: bool = False) -> None:
    c.setFont("Helvetica-Bold" if fett else "Helvetica", 8)
    x = _RAND
    for (_, spaltenbreite, rechts), wert in zip(spalten, werte):
        if rechts:
            c.drawRightString(x + spaltenbreite - 2, y, _text(wert))
        else:
            c.drawString(x + 2, y, _text(wert))
        x += spaltenbreite


def _seitenkopf(c: canvas.Canvas, daten: KundennachweisDaten, beleg: str, hoehe: float) -> float:
    breite = _SEITENGROESSE[0]
    c.setFont("Helvetica-Bold", 15)
    c.drawString(_RAND, hoehe - 55, _text("Stundennachweis"))
    c.setFont("Helvetica", 9)
    c.drawString(_RAND, hoehe - 72, _text(f"Mandant: {daten.mandant or '-'}"))
    c.drawRightString(breite - _RAND, hoehe - 55, _text(beleg))
    c.drawRightString(
        breite - _RAND, hoehe - 72,
        _text(f"Zeitraum: {_datums_text(daten.von)} - {_datums_text(daten.bis)}"),
    )
    c.drawString(
        _RAND, hoehe - 90,
        _text(f"Auftrag: {daten.auftrag_nummer or '-'} {daten.auftrag_name}"),
    )
    c.drawString(_RAND, hoehe - 104, _text(f"Kunde: {daten.kunde or '-'}"))
    c.setStrokeColor(colors.HexColor("#9ca3af"))
    c.line(_RAND, hoehe - 114, breite - _RAND, hoehe - 114)
    return hoehe - 136


def _fuss(c: canvas.Canvas, seite: int, seiten: int, pruefsumme: str) -> None:
    breite = _SEITENGROESSE[0]
    c.setFont("Helvetica", 6)
    c.setFillColor(colors.HexColor("#4b5563"))
    c.drawString(_RAND, 30, _text(f"SHA-256: {pruefsumme}"))
    c.drawRightString(breite - _RAND, 30, _text(f"Seite {seite} von {seiten}"))
    c.setFillColor(colors.black)


def _summen(c: canvas.Canvas, y: float, zeilen: Sequence) -> float:
    je_mitarbeiter: dict = {}
    for zeile in zeilen:
        je_mitarbeiter[zeile.mitarbeiter_name] = (
            je_mitarbeiter.get(zeile.mitarbeiter_name, Decimal("0")) + Decimal(str(zeile.stunden))
        )
    c.setFont("Helvetica-Bold", 9)
    c.drawString(_RAND, y, _text("Summen je Mitarbeiter"))
    y = _tabellenkopf(c, y - 14, _SUMMEN_SPALTEN)
    for name in sorted(je_mitarbeiter):
        _werte_zeile(c, y, _SUMMEN_SPALTEN, (name, _stunden(je_mitarbeiter[name])))
        y -= _ZEILEN_HOEHE - 2
    gesamt = sum(je_mitarbeiter.values(), Decimal("0"))
    c.setStrokeColor(colors.HexColor("#111827"))
    c.line(_RAND, y + 9, _RAND + sum(spalte[1] for spalte in _SUMMEN_SPALTEN), y + 9)
    _werte_zeile(c, y, _SUMMEN_SPALTEN, ("Gesamt", _stunden(gesamt)), fett=True)
    return y - 30


def _unterschriften(c: canvas.Canvas, y: float) -> None:
    breite = _SEITENGROESSE[0]
    c.setFont("Helvetica", 8)
    c.line(_RAND, y, _RAND + 180, y)
    c.drawString(_RAND, y - 12, _text("Ort, Datum Auftragnehmer"))
    c.line(breite - _RAND - 180, y, breite - _RAND, y)
    c.drawString(breite - _RAND - 180, y - 12, _text("Ort, Datum Auftraggeber"))


def _seitenzahl(zeilen: int) -> int:
    return max(1, (zeilen + _ZEILEN_PRO_SEITE - 1) // _ZEILEN_PRO_SEITE)


def erzeuge_kundennachweis_pdf(daten: KundennachweisDaten, *, erstellt_am: datetime) -> bytes:
    """The evidence document as bytes (offline, deterministic)."""
    beleg = belegnummer(daten)
    pruefsumme = inhalt_hash(daten.zeilen)
    zeilen = sorted(daten.zeilen, key=lambda z: (z.mitarbeiter_name, z.datum))
    seiten = _seitenzahl(len(zeilen))
    puffer = io.BytesIO()
    c = canvas.Canvas(puffer, pagesize=_SEITENGROESSE, pageCompression=0, invariant=1)
    c.setTitle(_text(f"Stundennachweis {beleg}"))
    c.setAuthor("TimeStamps")
    hoehe = _SEITENGROESSE[1]

    for seite in range(1, seiten + 1):
        if seite == 1:
            y = _seitenkopf(c, daten, beleg, hoehe)
        else:
            c.setFont("Helvetica-Bold", 10)
            c.drawString(_RAND, hoehe - 50, _text(f"Stundennachweis {beleg} - Fortsetzung"))
            y = hoehe - 72
        y = _tabellenkopf(c, y, _ZEILEN_SPALTEN)
        for zeile in zeilen[(seite - 1) * _ZEILEN_PRO_SEITE: seite * _ZEILEN_PRO_SEITE]:
            _werte_zeile(
                c, y, _ZEILEN_SPALTEN,
                (zeile.mitarbeiter_name, _datums_text(zeile.datum),
                 _WOCHENTAGE[zeile.datum.weekday()], _stunden(zeile.stunden)),
            )
            y -= _ZEILEN_HOEHE
        if seite == seiten:
            y = _summen(c, y - 8, zeilen)
            erstellt = aware(erstellt_am).astimezone(LOKALE_ZEITZONE)
            c.setFont("Helvetica", 7)
            c.drawString(
                _RAND, y,
                _text(f"Erstellt am {erstellt:%d.%m.%Y %H:%M} (Ortszeit). "
                      "Stunden aus freigegebenen Stundenzetteln."),
            )
            _unterschriften(c, y - 34)
        _fuss(c, seite, seiten, pruefsumme)
        c.showPage()

    c.save()
    return puffer.getvalue()
