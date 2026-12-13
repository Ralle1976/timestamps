"""Wave 3A: Druckfertige A4-Zeitkarte als PDF mit Modus-Stempel, Konten, Auftrags-Rohzeit & Unterschriftszeilen."""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

_RAND = 34
_SEITE = landscape(A4)


def _txt(wert: object) -> str:
    roh = str(wert if wert is not None else "").replace("\r", " ").replace("\n", " ")
    return roh.encode("latin-1", "replace").decode("latin-1")


def _draw(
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
        c.drawRightString(x, y, _txt(text))
    else:
        c.drawString(x, y, _txt(text))


def zeitkarte_pdf(
    daten: Dict[str, Any],
    *,
    mandant: str,
    modus: str = "bewertet",
    erstellt_am: datetime,
) -> bytes:
    """Erzeugt deterministisches A4-Querformat-PDF fuer D4/D5 inkl. zwei Unterschriftsfeldern."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=_SEITE, pageCompression=0, invariant=1)
    breite, hoehe = _SEITE
    ma = daten["mitarbeiter"]
    zr = daten["zeitraum"]
    zs = daten["zusammenfassung"]
    ist_roh = modus == "rohstempel"

    c.setTitle(_txt(f"Zeitkarte {ma['name']} {zr['label']}"))
    c.setAuthor(_txt(mandant))

    y = hoehe - 36
    _draw(c, _RAND, y, f"{mandant} — Arbeitszeitkarte", font="Helvetica-Bold", size=14)
    _draw(
        c,
        breite - _RAND,
        y,
        f"Modus: {'ROHSTEMPEL (GoBD Original)' if ist_roh else 'BEWERTET (Lohnvorbereitung)'}",
        font="Helvetica-Bold",
        size=9,
        rechts=True,
    )
    y -= 16
    pnr = f" (#{ma['personalnummer']})" if ma.get("personalnummer") else ""
    _draw(c, _RAND, y, f"Mitarbeiter: {ma['name']}{pnr} · Zeitraum: {zr['label']} ({zr['von']} bis {zr['bis']})", size=9)
    _draw(c, breite - _RAND, y, f"Erstellt: {erstellt_am.strftime('%d.%m.%Y %H:%M')} UTC", size=8, rechts=True)

    # Bedingte Konten-Zusammenfassung
    konten: List[dict] = daten.get("konten") or []
    y -= 18
    konto_summary = " | ".join(f"{k['label']}: {k['wert']}" for k in konten[:5]) or (
        f"Soll: {zs['soll_stunden']:.2f}h | Ist: {zs['ist_stunden']:.2f}h | Saldo: {zs['saldo_stunden']:+.2f}h"
    )
    _draw(c, _RAND, y, konto_summary, size=8, font="Helvetica-Bold")
    y -= 16

    cols = [
        ("Datum", 72, False),
        ("Status", 72, False),
        ("Kommen-Gehen", 86, False),
        ("Pause", 44, True),
        ("Soll", 44, True),
        ("Ist", 46, True),
        ("Saldo", 48, True),
        ("Auftr. Roh", 58, True),
        ("Lohn-Wertung / Hinweis", 290, False),
    ]
    c.setFillColor(colors.HexColor("#EFEBE3"))
    c.rect(_RAND, y - 4, sum(w for _, w, _ in cols), 15, stroke=0, fill=1)
    c.setFillColor(colors.black)
    x = _RAND
    for title, width, right in cols:
        if right:
            _draw(c, x + width - 3, y, title, font="Helvetica-Bold", rechts=True)
        else:
            _draw(c, x + 2, y, title, font="Helvetica-Bold")
        x += width
    y -= 16

    for tag in daten.get("tage") or []:
        if y < 95:
            c.showPage()
            y = hoehe - 40
        k_zeit = tag.get("roh_kommen") if ist_roh and tag.get("roh_kommen") else tag.get("kommen")
        g_zeit = tag.get("roh_gehen") if ist_roh and tag.get("roh_gehen") else tag.get("gehen")
        pause_val = tag.get("roh_pause_minuten", 0) if ist_roh else tag.get("pause_minuten", 0)
        ist_val = tag.get("roh_stunden", 0.0) if ist_roh else tag.get("ist_stunden", 0.0)
        kg = f"{k_zeit or '-'}-{g_zeit or '-'}" if (k_zeit or g_zeit) else "-"
        auftr = f"{tag.get('auftrag_roh_stunden', 0.0):.2f}" if tag.get("auftrag_roh_stunden", 0.0) > 0 else "-"
        if tag.get("auto_pause_konflikt_offen"):
            auftr += " [!]"
        hinw = tag.get("lohn_wertung", "")
        if ist_roh and tag.get("roh_hash_prefix"):
            hinw = f"Roh-Hash {tag['roh_hash_prefix']}"
        elif tag.get("bewertung_aenderungen"):
            hinw = f"{hinw} ({'; '.join(tag['bewertung_aenderungen'])})"

        vals = [
            f"{tag['wochentag']} {tag['datum']}",
            f"{tag['status_kuerzel']} {tag['status_label']}"[:14],
            kg,
            f"{pause_val}m" if pause_val else "-",
            f"{tag['soll_stunden']:.2f}" if tag["soll_stunden"] else "-",
            f"{ist_val:.2f}" if ist_val else "-",
            f"{tag['saldo_stunden']:+.2f}" if (tag["soll_stunden"] or ist_val) else "-",
            auftr,
            hinw[:58],
        ]
        x = _RAND
        for (__, width, right), val in zip(cols, vals):
            if right:
                _draw(c, x + width - 3, y, val, size=7, rechts=True)
            else:
                _draw(c, x + 2, y, val, size=7)
            x += width
        y -= 13

    # Retro-Deltas falls vorhanden
    retro = daten.get("retro_deltas") or []
    if retro:
        if y < 90:
            c.showPage()
            y = hoehe - 40
        y -= 6
        _draw(
            c,
            _RAND,
            y,
            "Nachberechnungs-Deltas (Vormonate): "
            + "; ".join(f"{r['ursprung_periode']} {r['stunden_delta']:+.2f}h ({r['grund']})" for r in retro[:4]),
            size=7,
            font="Helvetica-Bold",
        )
        y -= 14

    # Zwei Unterschriftslinien (Mitarbeiter & Arbeitgeber / Vorgesetzter)
    sig_y = min(max(y - 26, 42), 70)
    c.setStrokeColor(colors.HexColor("#1C1B18"))
    c.line(_RAND, sig_y, _RAND + 240, sig_y)
    _draw(c, _RAND, sig_y - 12, "Datum / Unterschrift Mitarbeiter", size=8)
    c.line(breite - _RAND - 240, sig_y, breite - _RAND, sig_y)
    _draw(c, breite - _RAND - 240, sig_y - 12, "Datum / Unterschrift Arbeitgeber / Vorgesetzter", size=8)

    c.showPage()
    c.save()
    return buf.getvalue()
