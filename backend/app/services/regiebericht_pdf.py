"""TimeStamps Backend - Kunden-Regiebericht als gebrandetes PDF (MS 14).

ReportLab offline + deterministisch (pageCompression=0, invariant=1,
Muster report_pdf.py): Kopf mit Mandanten-Firma, Positionen-Tabelle,
Material-/Foto-Notiz und Signatur-Block mit Unterzeichner, serverseitigem
Zeitstempel und Hash-Nachweis. Kein Cloud-Dienst, keine externen Assets.
"""
import base64
import io
from datetime import datetime
from decimal import Decimal
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.models.regiebericht import Regiebericht
from app.utils.download_headers import dezimal_de

_RAND = 40
_BREITE_TABELLE = 515
# (Titel, Breite, rechtsbuendig?)
_SPALTEN = (
    ("Pos", 25, False),
    ("Beschreibung", 215, False),
    ("Menge", 55, True),
    ("Einheit", 55, False),
    ("Einzelpreis", 80, True),
    ("Gesamt", 80, True),
)
_GRAU = colors.HexColor("#e5e7eb")
_DUNKEL = colors.HexColor("#111827")
_PNG_PREFIX = "data:image/png;base64,"


def _text(wert: object) -> str:
    """Helvetica ist latin-1-kodiert; nicht darstellbare Zeichen -> '?'."""
    roh = str(wert if wert is not None else "")
    roh = roh.replace("\r", " ").replace("\n", " ")
    return roh.encode("latin-1", "replace").decode("latin-1")


def _draw_text(
    c: canvas.Canvas,
    x: float,
    y: float,
    text: str,
    *,
    font: str = "Helvetica",
    size: int = 9,
    rechts: bool = False,
) -> None:
    c.setFont(font, size)
    if rechts:
        c.drawRightString(x, y, _text(text))
    else:
        c.drawString(x, y, _text(text))


def _signatur_png(bericht: Regiebericht) -> Optional[bytes]:
    """PNG-Bytes aus der data-URL oder None (Validierung im Schema)."""
    raw = bericht.unterschrift_png or ""
    if not raw.startswith(_PNG_PREFIX):
        return None
    try:
        return base64.b64decode(raw[len(_PNG_PREFIX):], validate=True)
    except ValueError:
        return None


def _positionen(bericht: Regiebericht) -> list:
    return [p for p in (bericht.positionen or []) if isinstance(p, dict)]


def _pos_wert(wert) -> str:
    if wert is None:
        return "-"
    if isinstance(wert, (int, float, Decimal)):
        return dezimal_de(Decimal(str(wert)))
    return str(wert)


def _pos_zahl(wert) -> str:
    if wert is None:
        return "-"
    if isinstance(wert, (int, float, Decimal)):
        return dezimal_de(Decimal(str(wert)))
    try:
        return dezimal_de(Decimal(str(wert)))
    except Exception:
        return str(wert)


def regiebericht_pdf(
    *,
    bericht: Regiebericht,
    mandant: str,
    auftrag_name: str,
    erstellt_am: datetime,
) -> bytes:
    """Gebrandetes Kunden-PDF (offline, deterministisch)."""
    puffer = io.BytesIO()
    c = canvas.Canvas(puffer, pagesize=A4, pageCompression=0, invariant=1)
    breite, hoehe = A4
    c.setTitle(_text(f"Regiebericht {bericht.bericht_nummer}"))
    c.setAuthor(_text(mandant))
    seite = 1

    y = hoehe - 50
    _draw_text(c, _RAND, y, mandant, font="Helvetica-Bold", size=16)
    _draw_text(c, _RAND, y - 18, "Kunden-Regiebericht", size=10)
    _draw_text(
        c, breite - _RAND, y,
        f"Bericht-Nr.: {bericht.bericht_nummer}", rechts=True,
    )
    _draw_text(
        c, breite - _RAND, y - 18,
        _text(auftrag_name), rechts=True, size=10,
    )
    y -= 40
    _draw_text(
        c, _RAND, y,
        f"Erstellt: {erstellt_am.strftime('%d.%m.%Y %H:%M')} UTC", size=8,
    )
    if bericht.titel:
        y -= 22
        _draw_text(c, _RAND, y, bericht.titel, font="Helvetica-Bold", size=12)
    y -= 24

    positionen = _positionen(bericht)
    summe = Decimal("0")
    hat_preise = False
    if positionen:
        c.setFillColor(_GRAU)
        c.rect(_RAND, y - 4, _BREITE_TABELLE, 18, stroke=0, fill=1)
        c.setFillColor(colors.black)
        x = _RAND
        for titel, spaltenbreite, rechts in _SPALTEN:
            if rechts:
                _draw_text(
                    c, x + spaltenbreite - 2, y, titel,
                    font="Helvetica-Bold", rechts=True,
                )
            else:
                _draw_text(c, x + 2, y, titel, font="Helvetica-Bold")
            x += spaltenbreite
        y -= 24
        for nr, position in enumerate(positionen, start=1):
            if y < 170:
                _draw_text(
                    c, breite - _RAND, 24, f"Seite {seite}",
                    rechts=True,
                )
                c.showPage()
                seite += 1
                y = hoehe - 60
            gesamt = None
            if position.get("menge") is not None and position.get("einzelpreis") is not None:
                gesamt = (
                    Decimal(str(position["menge"]))
                    * Decimal(str(position["einzelpreis"]))
                )
                summe += gesamt
                hat_preise = True
            werte = (
                str(nr),
                _pos_wert(position.get("beschreibung")),
                _pos_zahl(position.get("menge")),
                position.get("einheit") or "-",
                _pos_zahl(position.get("einzelpreis")),
                "-" if gesamt is None else dezimal_de(gesamt),
            )
            x = _RAND
            for (titel, spaltenbreite, rechts), wert in zip(_SPALTEN, werte):
                if rechts:
                    _draw_text(c, x + spaltenbreite - 2, y, wert, rechts=True)
                else:
                    _draw_text(c, x + 2, y, wert)
                x += spaltenbreite
            y -= 18

    if hat_preise:
        c.setStrokeColor(_DUNKEL)
        c.line(_RAND, y + 12, _RAND + _BREITE_TABELLE, y + 12)
        _draw_text(
            c, _RAND + _BREITE_TABELLE - 2, y,
            dezimal_de(summe), font="Helvetica-Bold", rechts=True,
        )
        _draw_text(
            c, _RAND + _BREITE_TABELLE - 80, y,
            "Gesamtbetrag:", font="Helvetica-Bold",
        )
        y -= 24

    # Strikt nur freigegebene Kundennotiz (material_notiz/intern_notiz bleiben intern!)
    kunden_notiz = (getattr(bericht, "kunden_notiz", None) or "").strip()
    if kunden_notiz:
        _draw_text(c, _RAND, y, "Leistungsbeschreibung (Kunde):", font="Helvetica-Bold", size=9)
        y -= 13
        _draw_text(c, _RAND, y, kunden_notiz[:120], size=9)
        y -= 18

    # Signatur-Block (Signaturlinie + PNG + Unterzeichner + Zeitstempel)
    if y < 150:
        _draw_text(c, breite - _RAND, 24, f"Seite {seite}", rechts=True)
        c.showPage()
        seite += 1
        y = hoehe - 60
    y = max(y, 150)
    y -= 30
    png = _signatur_png(bericht)
    if png is not None:
        c.drawImage(
            ImageReader(io.BytesIO(png)),
            _RAND, y, width=180, height=60,
            preserveAspectRatio=True, mask="auto",
        )
    c.setStrokeColor(_DUNKEL)
    c.line(_RAND, y - 6, _RAND + 180, y - 6)
    _draw_text(
        c, _RAND, y - 18,
        bericht.unterzeichner_name or "Noch nicht signiert",
    )
    if bericht.unterschrift_zeitpunkt is not None:
        _draw_text(
            c, _RAND, y - 32,
            f"Digital signiert am {bericht.unterschrift_zeitpunkt.strftime('%d.%m.%Y %H:%M')} UTC",
            size=8,
        )
    _draw_text(
        c, breite - _RAND, y - 18,
        f"Nachweis-Hash: {str(bericht.unterschrift_hash or '-')[:16]}",
        size=8, rechts=True,
    )
    _draw_text(
        c, breite - _RAND, 24,
        f"Seite {seite}", rechts=True,
    )
    c.showPage()
    c.save()
    return puffer.getvalue()
