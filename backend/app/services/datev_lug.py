"""
TimeStamps Backend - DATEV Lohn und Gehalt (LuG) Bewegungsdaten + Standard.ini

Erzeugt zwei Dateien fuer den LuG-ASCII-Import:

  Lohnbewegungen.dat   feste Satzlaenge 80, CP1252, CRLF
  Standard.ini         Steuerdatei, die den Import beschreibt

Bewusste Abgrenzung (wie datev_export.py): Das Satzarten-/Spaltenlayout ist
hier dokumentiert und lokal validiert. Es ist KEIN von DATEV zertifizierter
Import - die Buchhaltung muss eine Testdatei im DATEV-Arbeitsplatz pruefen.

Satzarten (alle 80 Zeichen, Rest mit Leerzeichen gefuellt):

  10  Dateikopf    Satzart(2) Mandant(10) Berater(10) Erstelldatum(8)
                   Von-JJJJMM(6) Bis-JJJJMM(6)
  11  Bewegung     Satzart(2) Personalnummer(10) Lohnart(6) Betrag-Cent(11)
                   Kennzeichen(1) KOST1(10) KOST2(10) Buchungstext(30)
  12  Dateisumme   Satzart(2) Anzahl(8) Summe-Cent(11)

Betraege sind ganzzahlige Cent (zwei implizite Nachkommastellen) mit
Vorzeichen; negative Werte (Storno/Korrektur) bleiben negativ.
"""
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import List, Sequence

from app.services.lohn_positionen import LohnartPosition, quantisiere

SATZLAENGE = 80
KOPF_SATZART = "10"
BEWEGUNG_SATZART = "11"
SUMME_SATZART = "12"
SATZARTEN = (KOPF_SATZART, BEWEGUNG_SATZART, SUMME_SATZART)
DATEI_NAME_BEWEGUNGEN = "Lohnbewegungen.dat"
DATEI_NAME_STANDARD_INI = "Standard.ini"
ENCODINGS = ("cp1252",)

# Feldbreiten je Satzart (Summe = 80)
BREITEN_KOPF = (2, 10, 10, 8, 6, 6)
BREITEN_BEWEGUNG = (2, 10, 6, 11, 1, 10, 10, 30)
BREITEN_SUMME = (2, 8, 11)

VERARBEITUNGSKENNZEICHEN = "V"


@dataclass(frozen=True)
class LugKopf:
    """Kopfdaten der Lieferung."""

    mandantennummer: str
    beraternummer: str
    zeitraum_von: date
    zeitraum_bis: date
    erstellt_am: date
    lohnprogramm: str = "TimeStamps"


@dataclass(frozen=True)
class LugFehler:
    zeile: int
    feld: str
    meldung: str


def _feld(wert: object, breite: int, *, rechts: bool = False) -> str:
    text = str(wert if wert is not None else "")
    if len(text) > breite:
        text = text[:breite]
    return text.rjust(breite) if rechts else text.ljust(breite)


def _satz(teile: Sequence[str], breiten: Sequence[int]) -> str:
    return "".join(_feld(teil, breite) for teil, breite in zip(teile, breiten)).ljust(
        SATZLAENGE
    )


def betrag_cent(wert: Decimal) -> str:
    """11-stelliger Centbetrag mit Vorzeichen und fuehrenden Nullen."""
    cent = int(quantisiere(wert) * 100)
    text = f"{abs(cent):011d}"
    return ("-" + text[1:]) if cent < 0 else text


def _kopf_satz(kopf: LugKopf) -> str:
    return _satz(
        (
            KOPF_SATZART,
            kopf.mandantennummer,
            kopf.beraternummer,
            kopf.erstellt_am.strftime("%Y%m%d"),
            kopf.zeitraum_von.strftime("%Y%m"),
            kopf.zeitraum_bis.strftime("%Y%m"),
        ),
        BREITEN_KOPF,
    )


def _bewegung_satz(position: LohnartPosition) -> str:
    return _satz(
        (
            BEWEGUNG_SATZART,
            position.personalnummer,
            position.lohnart,
            betrag_cent(position.wert),
            VERARBEITUNGSKENNZEICHEN,
            position.kostenstelle or "",
            "",
            position.buchungstext,
        ),
        BREITEN_BEWEGUNG,
    )


def _summe_satz(positionen: Sequence[LohnartPosition]) -> str:
    summe = sum((quantisiere(p.wert) for p in positionen), Decimal("0.00"))
    return _satz(
        (SUMME_SATZART, f"{len(positionen):08d}", betrag_cent(summe)),
        BREITEN_SUMME,
    )


def bewegungsdaten_ascii(
    positionen: Sequence[LohnartPosition], kopf: LugKopf, *, encoding: str = "cp1252"
) -> bytes:
    """Lohnbewegungen.dat als Bytes (feste Satzlaenge, CRLF, CP1252)."""
    if encoding not in ENCODINGS:
        raise ValueError(f"Kodierung muss eine von {ENCODINGS} sein, nicht {encoding!r}")
    zeilen = [_kopf_satz(kopf)]
    zeilen.extend(_bewegung_satz(p) for p in positionen)
    zeilen.append(_summe_satz(positionen))
    return ("\r\n".join(zeilen) + "\r\n").encode(encoding, errors="replace")


def standard_ini(kopf: LugKopf, *, encoding: str = "cp1252") -> bytes:
    """Standard.ini: beschreibt Datei, Zeitraum und Kontierung des Imports."""
    zeilen = [
        "[Allgemein]",
        f"Programm={kopf.lohnprogramm}",
        "Format=DATEV_LUG_BEWEGUNGSDATEN",
        f"ErstelltAm={kopf.erstellt_am.isoformat()}",
        f"Beraternummer={kopf.beraternummer}",
        f"Mandantennummer={kopf.mandantennummer}",
        "",
        "[Zeitraum]",
        f"Von={kopf.zeitraum_von.isoformat()}",
        f"Bis={kopf.zeitraum_bis.isoformat()}",
        "",
        "[Daten]",
        f"Bewegungsdaten={DATEI_NAME_BEWEGUNGEN}",
        f"Satzlaenge={SATZLAENGE}",
        "Zeichensatz=CP1252",
        "Zeilenende=CRLF",
        "BetragEinheit=Cent",
        "",
        "[Kontierung]",
        "Kostenstelle1=KOST1",
        "Kostenstelle2=KOST2",
        "LohnartFeld=6",
        "",
    ]
    return ("\r\n".join(zeilen)).encode(encoding, errors="replace")


def validiere_bewegungsdaten(text: str) -> List[LugFehler]:
    """Lokale Syntaxpruefung: Satzlaenge, Satzarten, Betragsformat."""
    fehler: List[LugFehler] = []
    zeilen = [z for z in text.split("\r\n") if z != ""]
    if not zeilen:
        return [LugFehler(1, "Datei", "Datei ist leer")]

    for index, zeile in enumerate(zeilen, start=1):
        satzart = zeile[:2]
        if len(zeile) != SATZLAENGE:
            fehler.append(
                LugFehler(
                    index, "Satzlaenge",
                    f"Satz ist {len(zeile)} Zeichen lang, erwartet {SATZLAENGE}",
                )
            )
        if satzart not in SATZARTEN:
            fehler.append(
                LugFehler(index, "Satzart", f"Unbekannte Satzart {satzart!r} (10/11/12)")
            )
            continue

        if satzart == KOPF_SATZART and index != 1:
            fehler.append(LugFehler(index, "Satzart", "Kopfsatz 10 muss Zeile 1 sein"))
        if satzart == SUMME_SATZART and index != len(zeilen):
            fehler.append(LugFehler(index, "Satzart", "Summensatz 12 muss die letzte Zeile sein"))
        if satzart == BEWEGUNG_SATZART:
            fehler.extend(_pruefe_bewegung(index, zeile))

    if zeilen[0][:2] != KOPF_SATZART:
        fehler.append(LugFehler(1, "Satzart", "Kopfsatz 10 fehlt"))
    if zeilen[-1][:2] != SUMME_SATZART:
        fehler.append(LugFehler(len(zeilen), "Satzart", "Summensatz 12 fehlt"))
    return fehler


def _pruefe_bewegung(index: int, zeile: str) -> List[LugFehler]:
    fehler: List[LugFehler] = []
    personalnummer = zeile[2:12].strip()
    lohnart = zeile[12:18].strip()
    betrag = zeile[18:29].strip()

    if not personalnummer:
        fehler.append(LugFehler(index, "Personalnummer", "Personalnummer fehlt"))
    if len(personalnummer) > 10:
        fehler.append(LugFehler(index, "Personalnummer", "Personalnummer ist laenger als 10"))
    if not (lohnart.isdigit() and 3 <= len(lohnart) <= 6):
        fehler.append(
            LugFehler(index, "Lohnart", f"Lohnart {lohnart!r} ist nicht 3-6stellig numerisch")
        )
    betrag_ziffern = betrag[1:] if betrag.startswith("-") else betrag
    if not betrag_ziffern.isdigit():
        fehler.append(LugFehler(index, "Betrag", f"Betrag {betrag!r} ist kein Centbetrag"))
    return fehler
