"""
TimeStamps Backend - DATEV LODAS ASCII-Import (Satzarten 100/200)

Erzeugt eine ASCII-Datei mit festem Satzarten-Layout und einem lokalen
Syntax-Validator. Bewusste Abgrenzung (wie datev_export.py): Das Layout ist
hier dokumentiert und lokal geprueft - es ist KEIN von DATEV zertifizierter
Import. Vor dem ersten Produktivlauf muss die Buchhaltung eine Testdatei in
ihrem DATEV-Arbeitsplatz importieren.

Aufbau (Semikolon, Windows-Zeilenenden, CP1252):

  Satzart 100 (Kopf, genau 1x, erste Zeile)
    100;Beraternummer;Mandantennummer;Wirtschaftsjahr-Beginn;
        Zeitraum-Von;Zeitraum-Bis;Erstellt-Am;Mandant

  Satzart 200 (Bewegung, n Zeilen)
    200;Personalnummer;Lohnart;Bezeichnung;Wert;Einheit;Kostenstelle;
        Zeitraum-Von;Zeitraum-Bis;Korrektur

Regeln: Personalnummer max. 10 Zeichen, Lohnart 3-6stellig numerisch,
Wert mit Dezimalkomma und genau zwei Nachkommastellen, Datum ISO.
"""
import csv
import io
from dataclasses import dataclass
from datetime import date
from typing import List, Sequence

from app.services.export_generators import sanitize_csv_value
from app.services.lohn_positionen import LohnartPosition
from app.utils.download_headers import dezimal_de

KOPF_SATZART = "100"
BEWEGUNG_SATZART = "200"
SATZARTEN = (KOPF_SATZART, BEWEGUNG_SATZART)
TRENNZEICHEN = ";"
ENCODINGS = ("cp1252", "utf-8-sig")

MAX_PERSONALNUMMER = 10
MAX_LOHNART = 6
MAX_BEZEICHNUNG = 40
MAX_EINHEIT = 3
MAX_KOSTENSTELLE = 10
MAX_WERT = 9_999_999.99

KORREKTUR_TYPEN = ("NEU", "KORREKTUR", "STORNO")

SPALTEN_KOPF = (
    "Satzart",
    "Beraternummer",
    "Mandantennummer",
    "Wirtschaftsjahr-Beginn",
    "Zeitraum-Von",
    "Zeitraum-Bis",
    "Erstellt-Am",
    "Mandant",
)
SPALTEN_BEWEGUNG = (
    "Satzart",
    "Personalnummer",
    "Lohnart",
    "Bezeichnung",
    "Wert",
    "Einheit",
    "Kostenstelle",
    "Zeitraum-Von",
    "Zeitraum-Bis",
    "Korrektur",
)


@dataclass(frozen=True)
class LodasKopf:
    """Kopfdaten des Laufs (Kanzlei/Mandant)."""

    beraternummer: str
    mandantennummer: str
    wirtschaftsjahr_beginn: date
    zeitraum_von: date
    zeitraum_bis: date
    erstellt_am: date
    mandant: str = ""


@dataclass(frozen=True)
class LodasFehler:
    """Ein Validierungsbefund mit Zeilenbezug (1 = Kopfzeile)."""

    zeile: int
    feld: str
    meldung: str


def _datum(wert: date) -> str:
    return wert.isoformat()


def _kopf_zeile(kopf: LodasKopf) -> List[str]:
    return [
        KOPF_SATZART,
        kopf.beraternummer,
        kopf.mandantennummer,
        _datum(kopf.wirtschaftsjahr_beginn),
        _datum(kopf.zeitraum_von),
        _datum(kopf.zeitraum_bis),
        _datum(kopf.erstellt_am),
        kopf.mandant,
    ]


def _bewegung_zeile(position: LohnartPosition) -> List[str]:
    return [
        BEWEGUNG_SATZART,
        sanitize_csv_value(position.personalnummer),
        position.lohnart,
        sanitize_csv_value(position.bezeichnung),
        dezimal_de(position.wert),
        position.einheit,
        sanitize_csv_value(position.kostenstelle or ""),
        _datum(position.zeitraum_von),
        _datum(position.zeitraum_bis),
        position.korrektur_typ,
    ]


def lodas_ascii(
    positionen: Sequence[LohnartPosition],
    kopf: LodasKopf,
    *,
    encoding: str = "cp1252",
) -> bytes:
    """DATEV-LODAS-ASCII als Bytes (Semikolon, CRLF, Dezimalkomma)."""
    if encoding not in ENCODINGS:
        raise ValueError(f"Kodierung muss eine von {ENCODINGS} sein, nicht {encoding!r}")

    ausgabe = io.StringIO(newline="")
    writer = csv.writer(
        ausgabe, delimiter=TRENNZEICHEN, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n"
    )
    writer.writerow(_kopf_zeile(kopf))
    for position in positionen:
        writer.writerow(_bewegung_zeile(position))
    return ausgabe.getvalue().encode(encoding, errors="replace")


def validiere_lodas_ascii(text: str) -> List[LodasFehler]:
    """Lokale Syntaxpruefung der erzeugten Datei.

    Prueft Satzarten, Spaltenzahl, Feldlaengen, Zahlenformat und die
    zulaessigen Korrektur-Kennzeichen. Der Validator laeuft nach der
    Erzeugung (und im Dry-Run), damit ein Formatfehler nie unbemerkt in
    die Buchhaltung geht.
    """
    fehler: List[LodasFehler] = []
    zeilen = [z for z in text.split("\r\n") if z != ""]
    if not zeilen:
        return [LodasFehler(1, "Datei", "Datei ist leer")]

    kopf_gesehen = False
    for index, zeile in enumerate(zeilen, start=1):
        spalten = zeile.split(TRENNZEICHEN)
        satzart = spalten[0]

        if satzart == KOPF_SATZART:
            if index != 1:
                fehler.append(LodasFehler(index, "Satzart", "Kopfsatz 100 muss Zeile 1 sein"))
            if kopf_gesehen:
                fehler.append(LodasFehler(index, "Satzart", "Kopfsatz 100 ist doppelt"))
            kopf_gesehen = True
            if len(spalten) != len(SPALTEN_KOPF):
                fehler.append(
                    LodasFehler(
                        index, "Spalten",
                        f"Kopfsatz hat {len(spalten)} Spalten, erwartet {len(SPALTEN_KOPF)}",
                    )
                )
                continue
            for feld_index, feld in ((3, "Wirtschaftsjahr-Beginn"), (4, "Zeitraum-Von"),
                                     (5, "Zeitraum-Bis"), (6, "Erstellt-Am")):
                if not _ist_iso_datum(spalten[feld_index]):
                    fehler.append(
                        LodasFehler(index, feld, f"'{spalten[feld_index]}' ist kein ISO-Datum")
                    )
            continue

        if satzart == BEWEGUNG_SATZART:
            if not kopf_gesehen:
                fehler.append(LodasFehler(index, "Satzart", "Bewegungssatz ohne Kopfsatz 100"))
            if len(spalten) != len(SPALTEN_BEWEGUNG):
                fehler.append(
                    LodasFehler(
                        index, "Spalten",
                        f"Bewegungssatz hat {len(spalten)} Spalten, "
                        f"erwartet {len(SPALTEN_BEWEGUNG)}",
                    )
                )
                continue
            fehler.extend(_pruefe_bewegung(index, spalten))
            continue

        fehler.append(
            LodasFehler(index, "Satzart", f"Unbekannte Satzart {satzart!r} (erwartet 100/200)")
        )

    if not kopf_gesehen:
        fehler.append(LodasFehler(1, "Satzart", "Kopfsatz 100 fehlt"))
    return fehler


def _pruefe_bewegung(index: int, spalten: List[str]) -> List[LodasFehler]:
    fehler: List[LodasFehler] = []
    personalnummer, lohnart, bezeichnung, wert = spalten[1], spalten[2], spalten[3], spalten[4]

    if not personalnummer:
        fehler.append(LodasFehler(index, "Personalnummer", "Personalnummer fehlt"))
    elif len(personalnummer) > MAX_PERSONALNUMMER:
        fehler.append(
            LodasFehler(
                index, "Personalnummer",
                f"Personalnummer ist laenger als {MAX_PERSONALNUMMER} Zeichen",
            )
        )

    if not (lohnart.isdigit() and 3 <= len(lohnart) <= MAX_LOHNART):
        fehler.append(
            LodasFehler(index, "Lohnart", f"Lohnart {lohnart!r} ist nicht 3-6stellig numerisch")
        )

    if len(bezeichnung) > MAX_BEZEICHNUNG:
        fehler.append(
            LodasFehler(index, "Bezeichnung", f"Bezeichnung ist laenger als {MAX_BEZEICHNUNG}")
        )

    if not _ist_dezimal(wert):
        fehler.append(LodasFehler(index, "Wert", f"Wert {wert!r} hat kein Dezimalkomma-Format"))
    elif abs(_als_dezimal(wert)) > MAX_WERT:
        fehler.append(LodasFehler(index, "Wert", f"Wert {wert!r} ist unplausibel hoch"))

    if len(spalten[5]) > MAX_EINHEIT:
        fehler.append(LodasFehler(index, "Einheit", f"Einheit ist laenger als {MAX_EINHEIT}"))

    if len(spalten[6]) > MAX_KOSTENSTELLE:
        fehler.append(
            LodasFehler(index, "Kostenstelle", f"Kostenstelle ist laenger als {MAX_KOSTENSTELLE}")
        )

    for feld_index, feld in ((7, "Zeitraum-Von"), (8, "Zeitraum-Bis")):
        if not _ist_iso_datum(spalten[feld_index]):
            fehler.append(
                LodasFehler(index, feld, f"'{spalten[feld_index]}' ist kein ISO-Datum")
            )

    if spalten[9] not in KORREKTUR_TYPEN:
        fehler.append(
            LodasFehler(
                index, "Korrektur",
                f"Korrektur {spalten[9]!r} ist nicht in {', '.join(KORREKTUR_TYPEN)}",
            )
        )
    return fehler


def _ist_iso_datum(wert: str) -> bool:
    try:
        date.fromisoformat(wert)
    except (TypeError, ValueError):
        return False
    return True


def _ist_dezimal(wert: str) -> bool:
    if "," not in wert:
        return False
    vorzeichenlos = wert[1:] if wert.startswith("-") else wert
    ganz, _, nachkomma = vorzeichenlos.partition(",")
    return ganz.isdigit() and len(nachkomma) == 2 and nachkomma.isdigit()


def _als_dezimal(wert: str) -> float:
    try:
        return float(wert.replace(".", "").replace(",", "."))
    except ValueError:
        return 0.0
