"""
TimeStamps Backend - Lohn-Export-Profile & Dateierzeugung

Trennt die Formatseite (welches Profil erzeugt welche Datei, wie wird sie
lokal geprueft) vom Lauf-Lifecycle (lohn_export_service.py). Die Datei wird
vor dem Schreiben validiert: ein Formatfehler bricht den Lauf ab, statt eine
kaputte Datei an die Buchhaltung zu geben.
"""
import hashlib
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.services import dach_csv
from app.services.analytics_service import AnalyticsBericht
from app.services.datev_lodas import LodasKopf, lodas_ascii, validiere_lodas_ascii
from app.services.datev_lug import (
    LugKopf,
    bewegungsdaten_ascii,
    standard_ini,
    validiere_bewegungsdaten,
)
from app.services.lohn_positionen import LohnartPosition


class FormatUngueltig(ValueError):
    """Die erzeugte Datei hat die lokale Formatpruefung nicht bestanden."""

    def __init__(self, fehler: Sequence[str]):
        self.fehler = list(fehler)
        super().__init__("; ".join(self.fehler[:5]))


@dataclass(frozen=True)
class ExportProfil:
    """Ein waehlbares Exportprofil."""

    code: str
    name: str
    format_code: str
    hersteller: str
    encoding: str
    endung: str
    beschreibung: str
    braucht_kopfdaten: bool = False


PROFILE: Tuple[ExportProfil, ...] = (
    ExportProfil(
        "DATEV_LODAS", "DATEV LODAS (ASCII-Import)", "DATEV_LODAS_ASCII",
        "DATEV", "cp1252", ".txt",
        "Satzarten 100/200, Semikolon, Dezimalkomma - lokal validiert.",
        braucht_kopfdaten=True,
    ),
    ExportProfil(
        "DATEV_LUG", "DATEV Lohn und Gehalt (Bewegungsdaten)", "DATEV_LUG_ASCII",
        "DATEV", "cp1252", ".dat",
        "Feste Satzlaenge 80 + generierte Standard.ini.", braucht_kopfdaten=True,
    ),
    ExportProfil(
        "LEXWARE", "Lexware Lohn+Gehalt", "CSV", "Lexware", "cp1252", ".csv",
        "Semikolon, CP1252, Dezimalkomma.",
    ),
    ExportProfil(
        "ADDISON", "ADDISON / SBS Lohn", "CSV", "ADDISON Software", "cp1252", ".csv",
        "Semikolon, CP1252, mit Korrektur-Kennzeichen.",
    ),
    ExportProfil(
        "SAGE", "Sage 50 / 100 / HR", "CSV", "Sage", "cp1252", ".csv",
        "Lohnjournal-Import, Semikolon.",
    ),
    ExportProfil(
        "AGENDA", "Agenda Lohn und Gehalt", "CSV", "Agenda", "utf-8-sig", ".csv",
        "UTF-8 mit BOM, Dezimalkomma.",
    ),
    ExportProfil(
        "BRZ_BAULOHN", "BRZ-Baulohn", "CSV", "BRZ", "cp1252", ".csv",
        "Komma-getrennt, Stunden mit Dezimalpunkt.",
    ),
    ExportProfil(
        "CUSTOM_CSV", "Eigenes CSV-Profil", "CSV", "Mandant", "utf-8-sig", ".csv",
        "Frei konfigurierbar: Kodierung, Trennzeichen, Dezimal, Spalten.",
    ),
)

_PROFILE_JE_CODE = {profil.code: profil for profil in PROFILE}


def profil_katalog() -> List[Dict[str, Any]]:
    """Profile fuer die Oberflaeche inkl. CSV-Spaltenvorschau."""
    katalog = []
    for profil in PROFILE:
        eintrag: Dict[str, Any] = {
            "code": profil.code,
            "name": profil.name,
            "format": profil.format_code,
            "hersteller": profil.hersteller,
            "encoding": profil.encoding,
            "endung": profil.endung,
            "beschreibung": profil.beschreibung,
            "braucht_kopfdaten": profil.braucht_kopfdaten,
            "spalten": [],
        }
        csv_profil = dach_csv.get_profil(profil.code)
        if csv_profil is not None:
            eintrag["spalten"] = [spalte.kopf for spalte in csv_profil.spalten]
        katalog.append(eintrag)
    return katalog


def get_profil(code: str) -> Optional[ExportProfil]:
    return _PROFILE_JE_CODE.get((code or "").upper())


@dataclass(frozen=True)
class Kopfdaten:
    """Kanzlei-/Mandantenangaben fuer DATEV-Dateien."""

    beraternummer: str = "0"
    mandantennummer: str = "0"
    mandant: str = ""


def _kopf_lodas(kopf: Kopfdaten, bericht: AnalyticsBericht, erstellt_am: date) -> LodasKopf:
    return LodasKopf(
        beraternummer=kopf.beraternummer,
        mandantennummer=kopf.mandantennummer,
        wirtschaftsjahr_beginn=date(bericht.von.year, 1, 1),
        zeitraum_von=bericht.von,
        zeitraum_bis=bericht.bis,
        erstellt_am=erstellt_am,
        mandant=kopf.mandant,
    )


def _kopf_lug(kopf: Kopfdaten, bericht: AnalyticsBericht, erstellt_am: date) -> LugKopf:
    return LugKopf(
        beraternummer=kopf.beraternummer,
        mandantennummer=kopf.mandantennummer,
        zeitraum_von=bericht.von,
        zeitraum_bis=bericht.bis,
        erstellt_am=erstellt_am,
    )


def erzeuge_datei(
    profil: ExportProfil,
    positionen: Sequence[LohnartPosition],
    *,
    bericht: AnalyticsBericht,
    kopf: Kopfdaten,
    erstellt_am: Optional[date] = None,
    custom_profil: Optional[dach_csv.CsvProfil] = None,
) -> Tuple[str, bytes]:
    """Rendert die Datei und validiert sie lokal. Rueckgabe: (Name, Bytes)."""
    datum = erstellt_am or datetime.now(timezone.utc).date()
    basis = f"TimeStamps_{profil.code}_{bericht.von.isoformat()}_{bericht.bis.isoformat()}"

    if profil.code == "DATEV_LODAS":
        inhalt = lodas_ascii(positionen, _kopf_lodas(kopf, bericht, datum))
        fehler = validiere_lodas_ascii(inhalt.decode("cp1252"))
        if fehler:
            raise FormatUngueltig(
                [f"Zeile {f.zeile}/{f.feld}: {f.meldung}" for f in fehler]
            )
        return basis + profil.endung, inhalt

    if profil.code == "DATEV_LUG":
        inhalt = bewegungsdaten_ascii(positionen, _kopf_lug(kopf, bericht, datum))
        fehler = validiere_bewegungsdaten(inhalt.decode("cp1252"))
        if fehler:
            raise FormatUngueltig(
                [f"Zeile {f.zeile}/{f.feld}: {f.meldung}" for f in fehler]
            )
        return basis + profil.endung, inhalt

    if profil.code == "CUSTOM_CSV":
        if custom_profil is None:
            raise FormatUngueltig(["Fuer CUSTOM_CSV fehlt die Profildefinition"])
        befunde = dach_csv.validiere_profil(custom_profil)
        if befunde:
            raise FormatUngueltig(befunde)
        return basis + profil.endung, dach_csv.erzeuge_csv(
            positionen, custom_profil, mandant=kopf.mandant
        )

    csv_profil = dach_csv.get_profil(profil.code)
    if csv_profil is None:
        raise FormatUngueltig([f"Unbekanntes Profil {profil.code!r}"])
    return basis + profil.endung, dach_csv.erzeuge_csv(
        positionen, csv_profil, mandant=kopf.mandant
    )


def zusatzdatei(
    profil: ExportProfil,
    *,
    bericht: AnalyticsBericht,
    kopf: Kopfdaten,
    erstellt_am: Optional[date] = None,
) -> Optional[Tuple[str, bytes]]:
    """Neben-Datei des Formats: bei LuG die Standard.ini."""
    if profil.code != "DATEV_LUG":
        return None
    datum = erstellt_am or datetime.now(timezone.utc).date()
    return "Standard.ini", standard_ini(_kopf_lug(kopf, bericht, datum))


def sha256(inhalt: bytes) -> str:
    return hashlib.sha256(inhalt).hexdigest()
