"""TimeStamps Backend - Arbeitsunfall als Melde-PDF (MS 15).

ReportLab offline + deterministisch (pageCompression=0, invariant=1,
Muster regiebericht_pdf.py): Kopf mit Mandanten-Firma, Dokument-Nr,
SGB-VII-Block mit Meldepflicht und Frist, Hergang umgebrochen, Erste
Hilfe, Zeugen und BG-Meldung. Kein Cloud-Dienst, keine externen Assets.
"""
import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.arbeitsunfall_regeln import frist_status, ist_meldepflichtig

_RAND = 40
_BREITE = 515
_GRAU = colors.HexColor("#e5e7eb")
_DUNKEL = colors.HexColor("#111827")


def _text(wert) -> str:
    """Helvetica ist latin-1-kodiert; nicht darstellbare Zeichen -> '?'."""
    roh = str(wert if wert is not None else "")
    roh = roh.replace("\r", " ")
    return roh.encode("latin-1", "replace").decode("latin-1")


def _draw(c, x, y, text, *, font="Helvetica", size=9, rechts=False):
    c.setFont(font, size)
    if rechts:
        c.drawRightString(x, y, _text(text))
    else:
        c.drawString(x, y, _text(text))


def _umbruch(text, laenge=95):
    """Harten Hergang-Text auf feste Zeilenbreite umbrechen."""
    worte = str(text or "").replace("\r", " ").split()
    zeilen, aktuell = [], ""
    for wort in worte:
        if aktuell and len(aktuell) + 1 + len(wort) > laenge:
            zeilen.append(aktuell)
            aktuell = wort
        else:
            aktuell = (aktuell + " " + wort).strip()
    if aktuell:
        zeilen.append(aktuell)
    return zeilen


def _datum(wert) -> str:
    if wert is None:
        return "-"
    return wert.strftime("%d.%m.%Y")


def arbeitsunfall_pdf(unfall, tenant_firma: str) -> bytes:
    """Melde-PDF (Unfallanzeige bzw. Erste-Hilfe-Nachweis) als Bytes."""
    puffer = io.BytesIO()
    c = canvas.Canvas(puffer, pagesize=A4, pageCompression=0, invariant=1)
    breite, hoehe = A4

    # Kopf
    c.setFillColor(_DUNKEL)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(_RAND, hoehe - 55, _text("Unfallanzeige / Erste-Hilfe-Nachweis"))
    c.setFont("Helvetica", 10)
    c.drawString(_RAND, hoehe - 70, _text(tenant_firma or ""))
    c.setFillColor(_DUNKEL)
    c.setStrokeColor(_GRAU)
    c.setLineWidth(1)
    c.line(_RAND, hoehe - 80, breite - _RAND, hoehe - 80)

    y = hoehe - 105

    def abschnitt(titel, zeilen_paare):
        nonlocal y
        c.setFont("Helvetica-Bold", 11)
        c.setFillColor(_DUNKEL)
        c.drawString(_RAND, y, _text(titel))
        y -= 16
        for label, wert in zeilen_paare:
            if y < 70:
                c.showPage()
                y = hoehe - 60
            c.setFont("Helvetica", 9)
            c.setFillColor(colors.HexColor("#6b7280"))
            c.drawString(_RAND, y, _text(label))
            c.setFillColor(_DUNKEL)
            c.drawString(_RAND + 180, y, _text(wert))
            y -= 14

    abschnitt("Dokument", [
        ("Unfall-Nr.", unfall.unfall_nummer),
        ("Status", unfall.status),
        ("Erfasst am", _datum(unfall.created_at.date()
                               if hasattr(unfall.created_at, "date")
                               else None)),
    ])

    abschnitt("Betroffene Person", [
        ("Name", unfall.betroffener_name),
        ("Einsatzort", unfall.ort),
    ])

    zeit = unfall.ereignis_zeitpunkt
    abschnitt("Ereignis", [
        ("Exakter Zeitpunkt",
         zeit.strftime("%d.%m.%Y %H:%M Uhr") if zeit else "-"),
        ("Hergang", ""),
    ])
    for zeile in _umbruch(unfall.unfallhergang):
        if y < 70:
            c.showPage()
            y = hoehe - 60
        c.setFont("Helvetica", 9)
        c.setFillColor(_DUNKEL)
        c.drawString(_RAND, y, _text(zeile))
        y -= 13
    y -= 6

    ausfall = (str(unfall.arbeitsunfaehig_tage) + " Tage"
               if unfall.arbeitsunfaehig_tage is not None else "unbekannt")
    if unfall.toedlich:
        schwere = "Toedlicher Arbeitsunfall"
    elif unfall.arbeitsunfaehig_tage is not None:
        schwere = "Ausfall: " + ausfall
    else:
        schwere = "Ausfalldauer unbekannt"
    melde = ("Meldepflichtig (§193 SGB VII)"
             if ist_meldepflichtig(unfall)
             else "Nicht meldepflichtig (Erste-Hilfe-Fall)")
    abschnitt("Schwere & Meldepflicht", [
        ("Schwere", schwere),
        ("Verletzungsart", unfall.verletzungsart),
        ("Koerperstelle", unfall.koerperstelle or "-"),
        ("Meldepflicht", melde),
        ("Frist-Status", frist_status(unfall, datetime.now(timezone.utc).date())),
        ("Meldefrist bis", _datum(unfall.meldefrist_bis)),
    ])

    abschnitt("BG-Meldung", [
        ("Gemeldet am", _datum(unfall.bg_gemeldet_am)),
        ("Aktenzeichen", unfall.bg_aktenzeichen or "-"),
    ])

    zeugen = unfall.zeugen or []
    namen = ", ".join(z.get("name", "") for z in zeugen if isinstance(z, dict))
    abschnitt("Erste Hilfe & Zeugen", [
        ("Erste Hilfe", unfall.erste_hilfe or "-"),
        ("Durch", unfall.erste_hilfe_durch or "-"),
        ("Zeugen", namen or "-"),
    ])

    if unfall.status == "storniert":
        abschnitt("Storno (GoBD)", [
            ("Grund", unfall.storno_grund or "-"),
            ("Storniert am", _datum(unfall.storniert_am.date()
                                    if unfall.storniert_am else None)),
        ])

    if y < 90:
        c.showPage()
        y = hoehe - 60
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#6b7280"))
    c.drawString(
        _RAND, 50,
        _text("Serverseitig erzeugt, intern dokumentiert (GoBD) - "
              + datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")),
    )

    c.save()
    return puffer.getvalue()
