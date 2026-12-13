"""
TimeStamps Backend - GAEB 90 Textparser (MS 6)

Liest GAEB-90-Dateien (.D81/.D83/.D86): 80-Zeichen-Saetze, Kodierung
CP850/CP1252. Nur die fuer den Import nötigen Saetze:

  01  Dateikopf (Positionsmaske steckt in Spalte 51-74)
  11/12  Bereich (Titel) OZ + Text
  21  Position (OZ, Art, Menge, Einheit)
  23  Preis (Einzelpreis, Gesamtpreis als Ganzzahlen /100 bzw. /1000)
  25  Kurztext
  26  Langtext

Jeder andere Satz beendet die laufende Position (Saetze 24/28/30 gehoeren
zu ihr, 31/32/99 beenden sie).
"""
import re
from typing import List, Optional

from app.services.gaeb_import import GaebFormatFehler, GaebImportResult, GaebPosition, MAX_KURZTEXT

POSITIONSSAETZE = {"21", "23", "24", "25", "26", "28", "30"}


def _decode(b: bytes) -> str:
    """CP850/CP1252 heuristisch: wo Umlaute plausibler sind, gewinnen."""
    best = None
    for enc in ("cp850", "cp1252"):
        t = b.decode(enc, errors="replace")
        score = sum(t.count(c) for c in "äöüÄÖÜß") - 5 * t.count("�")
        if best is None or score > best[0]:
            best = (score, t)
    return best[1]


def _maske_aus_kopf(zeilen: List[str]) -> Optional[str]:
    for zeile in zeilen:
        if zeile.startswith("01"):
            m = re.search(r"([1-9]+P+I?)", zeile[50:74])
            return m.group(1) if m else None
    return None


def _clean_oz(roh: str, maske: Optional[str]) -> str:
    """Ordnungszahl saeubern: Mit Maske Segment-fuer-Segment, sonst Punkte."""
    if maske and len(maske) <= len(roh):
        teile, i = [], 0
        while i < len(maske):
            j = i
            while j < len(maske) and maske[j] == maske[i]:
                j += 1
            seg = roh[i:j].strip()
            if maske[i] == "I":
                if seg and teile:
                    teile[-1] += seg
            elif seg:
                teile.append(seg)
            i = j
        return ".".join(teile)
    return re.sub(r"\s+", ".", roh.strip())


def _ganzzahl(roh: str) -> Optional[int]:
    roh = roh.strip()
    return int(roh) if roh.isdigit() else None


def parse_gaeb90(datei: bytes, dateiname: str) -> GaebImportResult:
    text = _decode(datei)
    zeilen = [z for z in text.replace("\r\n", "\n").split("\n") if z.strip()]
    maske = _maske_aus_kopf(zeilen)

    ergebnis = GaebImportResult(quelle="gaeb_90", gaeb_phase=_phase(dateiname))
    titel_texte: dict = {}
    kontext: Optional[str] = None
    pos: Optional[GaebPosition] = None
    oz_roh: Optional[str] = None

    for zeile in zeilen:
        satz = zeile[:2]
        if satz not in POSITIONSSAETZE:
            pos = None

        if satz == "11":
            kontext = _clean_oz(zeile[2:11], maske)
            titel_texte.setdefault(kontext, "")
        elif satz == "12" and kontext is not None:
            titel_texte[kontext] = (titel_texte[kontext] + " " + zeile[2:72].strip()).strip()

        elif satz == "21":
            oz_roh = zeile[2:11]
            menge_roh = _ganzzahl(zeile[23:34])
            pos = GaebPosition(
                pos_nummer=_clean_oz(oz_roh, maske) or None,
                art="position",
                kurztext="",
                menge=(menge_roh / 1000) if menge_roh is not None else None,
                einheit=zeile[34:38].strip() or None,
            )
            ergebnis.positionen.append(pos)

        elif satz == "23":
            tokens = zeile[11:72].split()
            if pos is None or oz_roh != zeile[2:11]:
                # Preis ohne vorigen Satz 21: Position nur mit Preis anlegen.
                oz_roh = zeile[2:11]
                pos = GaebPosition(pos_nummer=_clean_oz(oz_roh, maske) or None, art="position", kurztext="")
                ergebnis.positionen.append(pos)
            if pos.menge is None and len(tokens) >= 3 and tokens[2].isdigit():
                pos.menge = int(tokens[2]) / 1000
            if len(tokens) >= 2 and tokens[0].isdigit() and tokens[1].isdigit():
                gp = int(tokens[1]) / 100
                menge = pos.menge or 0
                # EP hat je nach Programm 2 oder 3 Nachkommastellen: die
                # passende ist die, deren EP * Menge den GP trifft.
                kand = [(abs(int(tokens[0]) / 10 ** d * menge - gp), d) for d in (2, 3)]
                d = min(kand)[1] if menge else (3 if len(tokens[0]) >= 11 else 2)
                pos.einzelpreis = int(tokens[0]) / 10 ** d
                pos.gesamtpreis = gp

        elif satz == "25" and pos is not None:
            pos.kurztext = (pos.kurztext + " " + zeile[2:72].strip()).strip()[:MAX_KURZTEXT]
        elif satz == "26" and pos is not None:
            stueck = (pos.langtext or "") + " " + zeile[2:72].strip()
            pos.langtext = stueck.strip() or None

    for oz, text_stueck in titel_texte.items():
        if text_stueck:
            ergebnis.positionen.append(GaebPosition(
                pos_nummer=oz, art="titel", kurztext=text_stueck[:MAX_KURZTEXT], langtext=text_stueck
            ))

    if not ergebnis.positionen:
        raise GaebFormatFehler(
            "Keine GAEB-90-Positionen gefunden (Saetze 21/23 fehlen)."
        )
    return ergebnis


def _phase(dateiname: str) -> str:
    m = re.search(r"[._][xXdD](\d\d)$", dateiname.lower())
    if m and m.group(1) in ("81", "83", "86"):
        return m.group(1)
    return "unbekannt"
