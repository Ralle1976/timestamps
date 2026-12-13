"""
TimeStamps Backend - DACH-CSV-Profile + frei konfigurierbarer Template-Builder

Vordefinierte Spalten-/Kodierungsprofile fuer Lexware Lohn+Gehalt,
ADDISON/SBS Lohn, Sage 50/100/HR, Agenda und BRZ-Baulohn. Jedes Profil
beschreibt Kodierung, Trennzeichen, Dezimalzeichen, Datumsformat, Kopfzeile
und die Spaltenreihenfolge. Der Builder erzeugt aus derselben Beschreibung
ein eigenes Mandantenprofil.

Die Profile sind an die dokumentierten Import-Schemata der Hersteller
angelehnt, aber nicht herstellerzertifiziert: vor dem ersten Lauf einmal
mit einer Testdatei importieren.

Sicherheit: Textfelder laufen durch den Formula-Injection-Schutz
(sanitize_csv_value); Zahlen werden als Zahl formatiert, nicht gequotet.
"""
import csv
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.services.export_generators import sanitize_csv_value
from app.services.lohn_positionen import LohnartPosition
from app.utils.download_headers import dezimal_de

ENCODINGS = ("utf-8-sig", "cp1252")
TRENNZEICHEN = (";", ",", "\t", "|")
DEZIMALZEICHEN = (",", ".")
DATUMSFORMATE = ("%d.%m.%Y", "%Y-%m-%d", "%d%m%Y")

# Felder, die ein Profil mappen darf.
FELDER = (
    "personalnummer",
    "mitarbeiter_name",
    "lohnart",
    "bezeichnung",
    "wert",
    "einheit",
    "kostenstelle",
    "zeitraum_von",
    "zeitraum_bis",
    "korrektur_typ",
    "mandant",
)


@dataclass(frozen=True)
class CsvSpalte:
    """Eine Spalte: Kopfzeilen-Text -> Positionsfeld."""

    kopf: str
    feld: str


@dataclass(frozen=True)
class CsvProfil:
    code: str
    name: str
    hersteller: str
    encoding: str
    trennzeichen: str
    dezimal: str
    datum_format: str
    kopfzeile: bool
    spalten: Tuple[CsvSpalte, ...]
    beschreibung: str = ""


_LOHN_SPALTEN: Tuple[CsvSpalte, ...] = (
    CsvSpalte("Personalnummer", "personalnummer"),
    CsvSpalte("Name", "mitarbeiter_name"),
    CsvSpalte("Lohnart", "lohnart"),
    CsvSpalte("Bezeichnung", "bezeichnung"),
    CsvSpalte("Wert", "wert"),
    CsvSpalte("Einheit", "einheit"),
    CsvSpalte("Kostenstelle", "kostenstelle"),
    CsvSpalte("ZeitraumVon", "zeitraum_von"),
    CsvSpalte("ZeitraumBis", "zeitraum_bis"),
)

PROFILE: Tuple[CsvProfil, ...] = (
    CsvProfil(
        code="LEXWARE",
        name="Lexware Lohn+Gehalt",
        hersteller="Lexware",
        encoding="cp1252",
        trennzeichen=";",
        dezimal=",",
        datum_format="%d.%m.%Y",
        kopfzeile=True,
        spalten=_LOHN_SPALTEN,
        beschreibung="Bewegungsdaten-Import (Lohnarten je Mitarbeiter/Zeitraum).",
    ),
    CsvProfil(
        code="ADDISON",
        name="ADDISON / SBS Lohn",
        hersteller="ADDISON Software / SBS",
        encoding="cp1252",
        trennzeichen=";",
        dezimal=",",
        datum_format="%d.%m.%Y",
        kopfzeile=True,
        spalten=_LOHN_SPALTEN + (CsvSpalte("Korrektur", "korrektur_typ"),),
        beschreibung="Lohnarten-Import mit Korrektur-Kennzeichen.",
    ),
    CsvProfil(
        code="SAGE",
        name="Sage 50 / 100 / HR",
        hersteller="Sage",
        encoding="cp1252",
        trennzeichen=";",
        dezimal=",",
        datum_format="%d.%m.%Y",
        kopfzeile=True,
        spalten=_LOHN_SPALTEN,
        beschreibung="Lohnjournal-Import (Semikolon, CP1252).",
    ),
    CsvProfil(
        code="AGENDA",
        name="Agenda Lohn und Gehalt",
        hersteller="Agenda",
        encoding="utf-8-sig",
        trennzeichen=";",
        dezimal=",",
        datum_format="%d.%m.%Y",
        kopfzeile=True,
        spalten=_LOHN_SPALTEN + (CsvSpalte("Korrektur", "korrektur_typ"),),
        beschreibung="UTF-8 mit BOM, Dezimalkomma.",
    ),
    CsvProfil(
        code="BRZ_BAULOHN",
        name="BRZ-Baulohn",
        hersteller="BRZ",
        encoding="cp1252",
        trennzeichen=",",
        dezimal=".",
        datum_format="%Y-%m-%d",
        kopfzeile=True,
        spalten=(
            CsvSpalte("Personalnr", "personalnummer"),
            CsvSpalte("Lohnart", "lohnart"),
            CsvSpalte("Stunden", "wert"),
            CsvSpalte("Kostenstelle", "kostenstelle"),
            CsvSpalte("Baustelle", "bezeichnung"),
            CsvSpalte("Von", "zeitraum_von"),
            CsvSpalte("Bis", "zeitraum_bis"),
        ),
        beschreibung="Baulohn-Import: Stunden numerisch mit Punkt (z.B. 8.50).",
    ),
)

_PROFILE_JE_CODE = {profil.code: profil for profil in PROFILE}


def get_profil(code: str) -> Optional[CsvProfil]:
    return _PROFILE_JE_CODE.get((code or "").upper())


def profil_katalog() -> List[Dict[str, Any]]:
    """Metadaten fuer die Oberflaeche (ohne Generatoren)."""
    return [
        {
            "code": profil.code,
            "name": profil.name,
            "hersteller": profil.hersteller,
            "format": "CSV",
            "encoding": profil.encoding,
            "trennzeichen": profil.trennzeichen,
            "dezimal": profil.dezimal,
            "datum_format": profil.datum_format,
            "spalten": [spalte.kopf for spalte in profil.spalten],
            "beschreibung": profil.beschreibung,
        }
        for profil in PROFILE
    ]


def validiere_profil(profil: CsvProfil) -> List[str]:
    """Profilpruefung fuer den Template-Builder (deutsche Meldungen)."""
    fehler: List[str] = []
    if not profil.code or not profil.name:
        fehler.append("Code und Name sind Pflicht")
    if profil.encoding not in ENCODINGS:
        fehler.append(f"Kodierung muss eine von {ENCODINGS} sein")
    if profil.trennzeichen not in TRENNZEICHEN:
        fehler.append(f"Trennzeichen muss eines von {TRENNZEICHEN} sein")
    if profil.dezimal not in DEZIMALZEICHEN:
        fehler.append("Dezimalzeichen muss ',' oder '.' sein")
    if profil.datum_format not in DATUMSFORMATE:
        fehler.append(f"Datumsformat muss eines von {DATUMSFORMATE} sein")
    if not profil.spalten:
        fehler.append("Mindestens eine Spalte ist Pflicht")
    felder = [spalte.feld for spalte in profil.spalten]
    unbekannt = [feld for feld in felder if feld not in FELDER]
    if unbekannt:
        fehler.append(f"Unbekannte Felder: {', '.join(unbekannt)}")
    if len(set(felder)) != len(felder):
        fehler.append("Jedes Feld darf nur einmal gemappt werden")
    for pflicht in ("personalnummer", "lohnart", "wert"):
        if pflicht not in felder:
            fehler.append(f"Pflichtfeld fehlt: {pflicht}")
    if len({spalte.kopf for spalte in profil.spalten}) != len(profil.spalten):
        fehler.append("Spaltenkoepfe muessen eindeutig sein")
    return fehler


def baue_profil(
    *,
    code: str,
    name: str,
    encoding: str = "utf-8-sig",
    trennzeichen: str = ";",
    dezimal: str = ",",
    datum_format: str = "%d.%m.%Y",
    kopfzeile: bool = True,
    spalten: Sequence[Tuple[str, str]],
    hersteller: str = "Eigenes Profil",
    beschreibung: str = "",
) -> CsvProfil:
    """Erzeugt ein Mandantenprofil; ruft validiere_profil() nicht selbst auf."""
    return CsvProfil(
        code=(code or "").upper(),
        name=name,
        hersteller=hersteller,
        encoding=encoding,
        trennzeichen=trennzeichen,
        dezimal=dezimal,
        datum_format=datum_format,
        kopfzeile=kopfzeile,
        spalten=tuple(CsvSpalte(kopf=kopf, feld=feld) for kopf, feld in spalten),
        beschreibung=beschreibung,
    )


def _wert_text(position: LohnartPosition, feld: str, dezimal: str, datum_format: str) -> str:
    if feld == "wert":
        text = dezimal_de(position.wert)
        return text.replace(",", dezimal)
    if feld == "zeitraum_von":
        return position.zeitraum_von.strftime(datum_format)
    if feld == "zeitraum_bis":
        return position.zeitraum_bis.strftime(datum_format)
    if feld == "korrektur_typ":
        return position.korrektur_typ
    if feld == "mitarbeiter_name":
        return sanitize_csv_value(position.mitarbeiter_name or "")
    if feld == "bezeichnung":
        return sanitize_csv_value(position.bezeichnung)
    if feld == "personalnummer":
        return sanitize_csv_value(position.personalnummer)
    if feld == "kostenstelle":
        return sanitize_csv_value(position.kostenstelle or "")
    if feld == "lohnart":
        return position.lohnart
    if feld == "einheit":
        return position.einheit
    return ""


def erzeuge_csv(
    positionen: Sequence[LohnartPosition], profil: CsvProfil, *, mandant: str = ""
) -> bytes:
    """CSV nach Profil (Kodierung, Trennzeichen, Dezimal, Spalten)."""
    if profil.encoding not in ENCODINGS:
        raise ValueError(f"Kodierung muss eine von {ENCODINGS} sein, nicht {profil.encoding!r}")

    ausgabe = io.StringIO(newline="")
    writer = csv.writer(
        ausgabe,
        delimiter=profil.trennzeichen,
        quoting=csv.QUOTE_MINIMAL,
        lineterminator="\r\n",
    )
    if profil.kopfzeile:
        writer.writerow([spalte.kopf for spalte in profil.spalten])
    for position in positionen:
        zeile = []
        for spalte in profil.spalten:
            if spalte.feld == "mandant":
                zeile.append(sanitize_csv_value(mandant))
            else:
                zeile.append(
                    _wert_text(position, spalte.feld, profil.dezimal, profil.datum_format)
                )
        writer.writerow(zeile)
    return ausgabe.getvalue().encode(profil.encoding, errors="replace")


def summe_positionen(positionen: Sequence[LohnartPosition]) -> Decimal:
    return sum((p.wert for p in positionen), Decimal("0.00"))
