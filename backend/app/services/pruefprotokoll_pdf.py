"""Deterministische ReportLab-PDF-Erzeugung für Handwerker-Prüfprotokolle."""
from __future__ import annotations

import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.pruefprotokoll_vorlagen import PdfExportStruktur

_RAND = 40
_SPERR_ROT = colors.HexColor("#b91c1c")
_SPERR_BG = colors.HexColor("#fee2e2")
_GRAU_BG = colors.HexColor("#f3f4f6")
_DUNKEL = colors.HexColor("#111827")


def _txt(wert: object) -> str:
    roh = str(wert if wert is not None else "").replace("\r", " ").replace("\n", " ")
    return roh.encode("latin-1", "replace").decode("latin-1")


def render_pruefprotokoll_pdf(struktur: PdfExportStruktur) -> bytes:
    """Erzeugt ein deterministisches A4-Prüfprotokoll-PDF ohne externe Assets."""
    puffer = io.BytesIO()
    c = canvas.Canvas(puffer, pagesize=A4, pageCompression=0, invariant=1)
    breite, hoehe = A4
    c.setTitle(_txt(struktur.dokument_titel))
    c.setAuthor(_txt(struktur.mandant))

    seite = 1
    y = hoehe - 48

    def _neue_seite() -> float:
        nonlocal seite
        c.setFont("Helvetica", 8)
        c.drawRightString(breite - _RAND, 24, f"Seite {seite}")
        c.showPage()
        seite += 1
        return hoehe - 48

    # Kopfzeile
    c.setFont("Helvetica-Bold", 14)
    c.drawString(_RAND, y, _txt(struktur.dokument_titel[:72]))
    c.setFont("Helvetica", 8)
    c.drawRightString(breite - _RAND, y, _txt(struktur.mandant))
    y -= 16
    c.setFont("Helvetica", 9)
    c.drawString(_RAND, y, _txt(f"Auftrag / Objekt: {struktur.auftrag_bezeichnung}"))
    c.drawRightString(breite - _RAND, y, _txt(f"Status: {struktur.freigabe_status.upper()}"))
    y -= 14
    c.setFont("Helvetica", 8)
    c.drawString(_RAND, y, _txt(f"Rechtsgrundlage: {struktur.rechtsgrundlage}"))
    c.drawRightString(breite - _RAND, y, _txt(f"Erstellt: {struktur.erstellt_am_utc[:19]} UTC"))
    y -= 20

    # Sperrvermerk-Banner
    if struktur.sperrvermerk_aktiv and struktur.sperrvermerk_banner:
        c.setFillColor(_SPERR_BG)
        c.setStrokeColor(_SPERR_ROT)
        c.rect(_RAND, y - 24, breite - 2 * _RAND, 30, stroke=1, fill=1)
        c.setFillColor(_SPERR_ROT)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(_RAND + 6, y - 8, _txt("SPERRVERMERK AKTIV:"))
        c.setFont("Helvetica", 8)
        c.drawString(_RAND + 6, y - 20, _txt(struktur.sperrvermerk_banner[:105]))
        c.setFillColor(colors.black)
        y -= 36

    # Metadaten
    for abschnitt in struktur.abschnitte:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(_RAND, y, _txt(abschnitt.titel))
        y -= 14
        for zeile in abschnitt.zeilen:
            if y < 70:
                y = _neue_seite()
            c.setFont("Helvetica-Bold", 8)
            c.drawString(_RAND, y, _txt(f"{zeile['label']}:"))
            c.setFont("Helvetica", 8)
            c.drawString(_RAND + 190, y, _txt(zeile["wert"][:65]))
            y -= 12
        y -= 8

    # Prüfpunkte-Tabelle
    if y < 110:
        y = _neue_seite()
    c.setFillColor(_GRAU_BG)
    c.rect(_RAND, y - 4, breite - 2 * _RAND, 16, stroke=0, fill=1)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(_RAND + 2, y, "Nr")
    c.drawString(_RAND + 24, y, "Prüfpunkt")
    c.drawString(_RAND + 310, y, "Status")
    c.drawString(_RAND + 375, y, "Notiz / Messwert")
    y -= 16

    for row in struktur.pruefpunkt_tabelle:
        if y < 60:
            y = _neue_seite()
        c.setFont("Helvetica", 8)
        c.drawString(_RAND + 2, y, _txt(row.get("nr", "")))
        c.drawString(_RAND + 24, y, _txt(row.get("titel", "")[:56]))
        c.setFont("Helvetica-Bold", 8)
        c.drawString(_RAND + 310, y, _txt(row.get("status_label", "")))
        c.setFont("Helvetica", 8)
        c.drawString(_RAND + 375, y, _txt(row.get("notiz", "-")[:28]))
        y -= 13

    # Signaturen & Hash
    y -= 12
    if y < 80:
        y = _neue_seite()
    c.setStrokeColor(_DUNKEL)
    c.line(_RAND, y, breite - _RAND, y)
    y -= 14
    c.setFont("Helvetica-Bold", 9)
    c.drawString(_RAND, y, "Signaturen & Integritätsnachweis")
    y -= 14
    for sig in struktur.signaturen:
        c.setFont("Helvetica", 8)
        c.drawString(
            _RAND,
            y,
            _txt(f"{sig.get('rolle_titel', sig.get('rolle_id', ''))}: {sig.get('name', '-')} ({sig.get('signiert_am_utc', '')[:19]})"),
        )
        y -= 12
    c.setFont("Helvetica", 7)
    c.drawString(_RAND, y - 4, _txt(f"SHA-256: {struktur.pruefsumme_sha256}"))
    c.setFont("Helvetica", 8)
    c.drawRightString(breite - _RAND, 24, f"Seite {seite}")
    c.showPage()
    c.save()
    return puffer.getvalue()
