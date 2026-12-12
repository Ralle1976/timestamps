"""
TimeStamps Backend - Controlling-Export (MS 4)

CSV/PDF der Soll-Ist-Nachkalkulation. CSV Excel-kompatibel wie
report_csv (Semikolon, UTF-8 mit BOM, CRLF, Dezimalkomma, Formula-
Injection-Schutz fuer Textfelder). PDF offline und deterministisch mit
reportlab (pageCompression=0, invariant=1) wie report_pdf - kein
Cloud-Dienst, keine externen Assets.
"""
import csv
import io
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from app.schemas.nachkalkulation import NachkalkulationResponse
from app.services.export_generators import sanitize_csv_value
from app.utils.download_headers import dezimal_de

CSV_SPALTEN = (
    "Auftrag", "Kolonne", "Tag", "Mitarbeiter", "Qualifikation",
    "Stunden", "Satz-Basis", "Lohnsatz EUR", "Kostensatz EUR",
    "Zuschlaege EUR", "Lohn EUR", "Kosten EUR", "Verrechnung EUR",
    "Deckungsbeitrag EUR",
)


def _text(wert) -> str:
    return sanitize_csv_value(str(wert)) if wert is not None else ""


def _zuschlag_text(zeile) -> str:
    return "; ".join(
        f"{z.typ} {dezimal_de(z.stunden)} Std ({z.quelle})"
        for z in zeile.zuschlaege
    )


def nachkalkulation_csv(antwort: NachkalkulationResponse) -> bytes:
    """Controlling-CSV: eine Zeile je Mitarbeiter-Buchungstag je Gruppe."""
    ausgabe = io.StringIO(newline="")
    writer = csv.writer(
        ausgabe, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n"
    )
    writer.writerow(CSV_SPALTEN)
    for gruppe in antwort.gruppen:
        auftrag = gruppe.auftrag_name or "ohne Auftrag"
        kolonne = gruppe.kolonne_name or "ohne Kolonne"
        for z in gruppe.zeilen:
            zuschlag_summe = sum(
                (Decimal(z.betrag_eur) for z in z.zuschlaege), Decimal("0.00")
            )
            writer.writerow([
                _text(auftrag),
                _text(kolonne),
                _text(z.tag or "-"),
                _text(z.mitarbeiter_name),
                _text(z.qualifikation_name or "-"),
                dezimal_de(z.stunden),
                _text(z.satz_basis),
                dezimal_de(z.lohnsatz_eur) if z.lohnsatz_eur else "",
                dezimal_de(z.kostensatz_eur) if z.kostensatz_eur else "",
                dezimal_de(zuschlag_summe),
                dezimal_de(z.lohn_eur),
                dezimal_de(z.kosten_eur),
                dezimal_de(z.verrechnung_eur),
                dezimal_de(z.deckungsbeitrag_eur),
            ])
    if antwort.warnungen:
        writer.writerow([])
        for w in antwort.warnungen:
            writer.writerow([_text(f"WARNUNG: {w}")])
    return ausgabe.getvalue().encode("utf-8-sig")


_SEITE = landscape(A4)
_RAND = 36
_ZEILEN_H = 15

# (Titel, Breite, rechtsbuendig?)
_SPALTEN = (
    ("Auftrag", 105, False), ("Kolonne", 85, False), ("Tag", 52, False),
    ("Mitarbeiter", 115, False), ("Stunden", 45, True), ("Basis", 55, False),
    ("Lohn", 55, True), ("Kosten", 55, True), ("Zuschl.", 55, True),
    ("Verrechnung", 62, True), ("DB", 60, True),
)


def nachkalkulation_pdf(antwort: NachkalkulationResponse) -> bytes:
    """Deterministisches Controlling-PDF (offline, reportlab-Canvas)."""
    puffer = io.BytesIO()
    doc = canvas.Canvas(
        puffer, pagesize=_SEITE, pageCompression=0, invariant=1
    )
    breite, hoehe = _SEITE
    x0 = _RAND
    y = hoehe - _RAND
    titel = f"Soll-Ist-Nachkalkulation {antwort.zeitraum_von} - {antwort.zeitraum_bis}"
    doc.setFont("Helvetica-Bold", 12)
    doc.drawString(x0, y, titel)
    y -= 18
    doc.setFont("Helvetica", 8)
    y = _tabelle_kopf(doc, x0, y)
    for gruppe in antwort.gruppen:
        g_label = f"{gruppe.auftrag_name or 'ohne Auftrag'} / {gruppe.kolonne_name or 'ohne Kolonne'}"
        doc.setFont("Helvetica-Bold", 8)
        if y < _RAND + 40:
            doc.showPage()
            y = hoehe - _RAND
            doc.setFont("Helvetica-Bold", 8)
            y = _tabelle_kopf(doc, x0, y)
        doc.drawString(x0, y, _zeile_text(g_label))
        y -= _ZEILEN_H
        y = _zeilen_zeichnen(doc, x0, y, gruppe, hoehe)
    y = _summen_zeichnen(doc, x0, y, antwort, hoehe)
    doc.save()
    return puffer.getvalue()


def _zeile_text(*teile) -> str:
    return " ".join(str(t) for t in teile if t not in (None, ""))


def _tabellenspalten() -> list:
    x = _RAND
    koordinaten = []
    for titel, breite, rechts in _SPALTEN:
        koordinaten.append((titel, x, breite, rechts))
        x += breite
    return koordinaten


def _tabelle_kopf(doc, x0, y) -> float:
    """Tabellenkopf zeichnen, gibt das neue y zurueck."""
    doc.setFont("Helvetica-Bold", 7)
    for titel, x, breite, rechts in _tabellenspalten():
        if rechts:
            doc.drawRightString(x + breite - 3, y, titel)
        else:
            doc.drawString(x, y, titel)
    doc.setLineWidth(0.4)
    doc.line(x0, y - 3, x0 + sum(s[1] for s in _SPALTEN), y - 3)
    return y - _ZEILEN_H


def _zeilen_zeichnen(doc, x0, y, gruppe, hoehe) -> float:
    """Alle Buchungszeilen einer Gruppe inkl. Gruppensumme."""
    doc.setFont("Helvetica", 7)
    for z in gruppe.zeilen:
        if y < _RAND + 30:
            doc.showPage()
            y = hoehe - _RAND
            doc.setFont("Helvetica-Bold", 7)
            y = _tabelle_kopf(doc, x0, y)
            doc.setFont("Helvetica", 7)
        werte = (
            gruppe.auftrag_name or "ohne Auftrag",
            gruppe.kolonne_name or "ohne Kolonne",
            z.tag, z.mitarbeiter_name, dezimal_de(z.stunden),
            z.satz_basis,
            dezimal_de(z.lohn_eur), dezimal_de(z.kosten_eur),
            dezimal_de(_zuschlag_eur(z)), dezimal_de(z.verrechnung_eur),
            dezimal_de(z.deckungsbeitrag_eur),
        )
        for wert, (titel, x, breite, rechts) in zip(werte, _tabellenspalten()):
            text = _zeile_text(wert)
            if rechts:
                doc.drawRightString(x + breite - 3, y, text)
            else:
                doc.drawString(x, y, text)
        y -= _ZEILEN_H
    return y


def _zuschlag_eur(zeile) -> str:
    """Zuschlagssumme einer Zeile als String (fuer PDF/CSV)."""
    return str(sum(
        (Decimal(z.betrag_eur) for z in zeile.zuschlaege), Decimal("0.00")
    ))


def _summen_zeichnen(doc, x0, y, antwort, hoehe) -> float:
    """Gesamtsummen + Warnungen am Ende."""
    if y < _RAND + 60:
        doc.showPage()
        y = hoehe - _RAND
    s = antwort.summen
    doc.setFont("Helvetica-Bold", 8)
    werte = (
        "SUMME gesamt", "", "", "", dezimal_de(s.stunden), "",
        dezimal_de(s.lohn_eur), dezimal_de(s.kosten_eur),
        dezimal_de(s.zuschlag_eur), dezimal_de(s.verrechnung_eur),
        dezimal_de(s.deckungsbeitrag_eur),
    )
    y -= 4
    for wert, (titel, x, breite, rechts) in zip(werte, _tabellenspalten()):
        text = _zeile_text(wert)
        if rechts:
            doc.drawRightString(x + breite - 3, y, text)
        else:
            doc.drawString(x, y, text)
    y -= _ZEILEN_H + 6
    if antwort.warnungen:
        doc.setFont("Helvetica-Bold", 8)
        doc.drawString(x0, y, f"Warnungen ({len(antwort.warnungen)})")
        y -= _ZEILEN_H
        doc.setFont("Helvetica", 7)
        for w in antwort.warnungen[:20]:
            doc.drawString(x0 + 10, y, w[:120])
            y -= _ZEILEN_H
    return y
