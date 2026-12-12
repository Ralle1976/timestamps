"""
TimeStamps Backend - Auftrags-Inbound (REST/Webhook + CSV/Excel-Import)

Zwei Wege in dasselbe Ziel: Auftraege idempotent anlegen/aktualisieren.

1. `POST /api/v1/integrations/orders/sync`  (versionierte API, Webhook-faehig)
   Schluessel: extern_quelle + extern_id. Derselbe Payload zweimal geliefert
   aendert beim zweiten Mal nichts ("unveraendert").

2. CSV/Excel-Import-Assistent mit Dry-Run-Vorschau. Schluessel ist die
   Auftragsnummer (tenantweit eindeutig); ohne Nummer ist kein sicherer
   Upsert moeglich und die Zeile wird abgelehnt.

Parsing ist DB-frei und separat getestet; die Persistenz liegt in
auftrag_inbound.py.
"""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, List, Optional, Sequence, Tuple

MAX_ZEILEN = 2000
MAX_BYTES = 5 * 1024 * 1024
_ERLAUBTE_STATUS = ("aktiv", "pausiert", "abgeschlossen", "archiviert")

# Kopfzeilen-Aliase (case-insensitive, ohne Leerzeichen/Unterstriche).
_ALIASE: Dict[str, Tuple[str, ...]] = {
    "name": ("name", "auftrag", "auftragsname", "bezeichnung", "projekt", "projektname", "titel"),
    "nummer": ("nummer", "auftragsnummer", "projektnummer", "auftragsnr", "projektnr", "nr"),
    "kunde": ("kunde", "auftraggeber", "kundenname", "client"),
    "adresse": ("adresse", "baustelle", "ort", "anschrift", "einsatzort"),
    "beschreibung": ("beschreibung", "bemerkung", "notiz", "kommentar", "text"),
    "start_datum": ("start", "startdatum", "beginn", "von", "start_datum", "begindatum"),
    "ende_datum": ("ende", "endedatum", "bis", "ende_datum", "fertigstellung"),
    "status": ("status", "zustand"),
    "extern_id": ("extern_id", "externe_id", "externeid", "referenz", "id"),
}

_DATUMSFORMATE = ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y", "%Y%m%d")


@dataclass(frozen=True)
class ImportZeile:
    """Eine geparste Tabellenzeile mit Befunden."""

    zeilennummer: int
    name: str = ""
    nummer: str = ""
    kunde: str = ""
    adresse: str = ""
    beschreibung: str = ""
    start_datum: Optional[date] = None
    ende_datum: Optional[date] = None
    status: str = "aktiv"
    extern_id: str = ""
    fehler: Tuple[str, ...] = field(default_factory=tuple)

    @property
    def gueltig(self) -> bool:
        return not self.fehler


def _normalisiere(text: str) -> str:
    return re.sub(r"[\s_\-]+", "", (text or "").strip().lower())


def kopf_zuordnung(kopfzeile: Sequence[str]) -> Dict[int, str]:
    """Spaltenindex -> Feldname anhand der Alias-Liste."""
    zuordnung: Dict[int, str] = {}
    for index, kopf in enumerate(kopfzeile):
        schluessel = _normalisiere(kopf)
        for feld, aliase in _ALIASE.items():
            if schluessel in {_normalisiere(alias) for alias in aliase}:
                zuordnung[index] = feld
                break
    return zuordnung


def normalisiere_datum(text: str) -> Optional[date]:
    wert = (text or "").strip()
    if not wert:
        return None
    for fmt in _DATUMSFORMATE:
        try:
            return datetime.strptime(wert, fmt).date()
        except ValueError:
            continue
    return None


def erkenne_trennzeichen(kopfzeile: str) -> str:
    """Haeufigstes Trennzeichen der Kopfzeile (Semikolon/ Komma/ Tab)."""
    kandidaten = {";": kopfzeile.count(";"), ",": kopfzeile.count(","),
                  "\t": kopfzeile.count("\t"), "|": kopfzeile.count("|")}
    trennzeichen, anzahl = max(kandidaten.items(), key=lambda paar: paar[1])
    return trennzeichen if anzahl else ";"


def dekodiere(inhalt: bytes, encoding: Optional[str] = None) -> Tuple[str, str]:
    """Text + verwendete Kodierung; UTF-8 mit BOM, dann UTF-8, dann CP1252."""
    if encoding:
        return inhalt.decode(encoding), encoding
    for kandidat in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return inhalt.decode(kandidat), kandidat
        except UnicodeDecodeError:
            continue
    return inhalt.decode("cp1252", errors="replace"), "cp1252"


def parse_csv(inhalt: bytes, *, encoding: Optional[str] = None) -> List[ImportZeile]:
    text, _ = dekodiere(inhalt, encoding)
    if not text.strip():
        return []
    trennzeichen = erkenne_trennzeichen(text.splitlines()[0])
    leser = csv.reader(io.StringIO(text), delimiter=trennzeichen)
    return _zeilen_aus_matrix(list(leser))


def parse_excel(inhalt: bytes) -> List[ImportZeile]:
    """XLSX lesen (openpyxl, read_only). Formeln bleiben Text, nie Code."""
    from openpyxl import load_workbook

    arbeitsmappe = load_workbook(io.BytesIO(inhalt), read_only=True, data_only=False)
    try:
        blatt = arbeitsmappe.worksheets[0]
        matrix = [
            ["" if zelle is None else str(zelle) for zelle in zeile]
            for zeile in blatt.iter_rows(values_only=True)
        ]
    finally:
        arbeitsmappe.close()
    return _zeilen_aus_matrix(matrix)


def parse_tabelle(inhalt: bytes, dateiname: str) -> List[ImportZeile]:
    """Dispatch nach Dateiendung; XLSX erkennt auch die ZIP-Signatur."""
    if len(inhalt) > MAX_BYTES:
        raise ValueError(f"Datei ist groesser als {MAX_BYTES // (1024 * 1024)} MB")
    name = (dateiname or "").lower()
    if name.endswith((".xlsx", ".xlsm")) or inhalt[:2] == b"PK":
        return parse_excel(inhalt)
    return parse_csv(inhalt)


def _zeilen_aus_matrix(matrix: Sequence[Sequence[str]]) -> List[ImportZeile]:
    if not matrix:
        return []
    kopf = [str(zelle) for zelle in matrix[0]]
    zuordnung = kopf_zuordnung(kopf)
    if not zuordnung:
        raise ValueError(
            "Kopfzeile nicht erkannt: mindestens eine Spalte 'Name' oder "
            "'Auftragsnummer' wird benoetigt."
        )

    zeilen: List[ImportZeile] = []
    for nummer, roh in enumerate(matrix[1:], start=2):
        werte = {
            zuordnung[index]: (str(roh[index]).strip() if index < len(roh) else "")
            for index in zuordnung
        }
        if not any(werte.values()):
            continue
        zeilen.append(_baue_zeile(nummer, werte))
        if len(zeilen) >= MAX_ZEILEN:
            break
    return zeilen


def _baue_zeile(zeilennummer: int, werte: Dict[str, str]) -> ImportZeile:
    fehler: List[str] = []
    name = werte.get("name", "").strip()
    nummer = werte.get("nummer", "").strip()
    status = (werte.get("status") or "aktiv").strip().lower() or "aktiv"

    if not name:
        fehler.append("Name fehlt")
    if len(name) > 500:
        fehler.append("Name ist laenger als 500 Zeichen")
    if not nummer:
        fehler.append("Auftragsnummer fehlt (ohne Nummer kein sicherer Upsert)")
    elif len(nummer) > 100:
        fehler.append("Auftragsnummer ist laenger als 100 Zeichen")
    if status not in _ERLAUBTE_STATUS:
        fehler.append(f"Status {status!r} ist nicht in {', '.join(_ERLAUBTE_STATUS)}")

    start = normalisiere_datum(werte.get("start_datum", ""))
    ende = normalisiere_datum(werte.get("ende_datum", ""))
    if werte.get("start_datum") and start is None:
        fehler.append(f"Startdatum {werte['start_datum']!r} ist nicht lesbar")
    if werte.get("ende_datum") and ende is None:
        fehler.append(f"Endedatum {werte['ende_datum']!r} ist nicht lesbar")
    if start and ende and ende < start:
        fehler.append("Endedatum liegt vor dem Startdatum")

    return ImportZeile(
        zeilennummer=zeilennummer,
        name=name,
        nummer=nummer,
        kunde=werte.get("kunde", "").strip()[:500],
        adresse=werte.get("adresse", "").strip()[:500],
        beschreibung=werte.get("beschreibung", "").strip()[:2000],
        start_datum=start,
        ende_datum=ende,
        status=status,
        extern_id=werte.get("extern_id", "").strip()[:120],
        fehler=tuple(fehler),
    )


def csv_vorlage() -> bytes:
    """Leere Importvorlage mit den erwarteten Spalten (UTF-8 mit BOM)."""
    ausgabe = io.StringIO(newline="")
    writer = csv.writer(ausgabe, delimiter=";", lineterminator="\r\n")
    writer.writerow(
        [
            "Name", "Auftragsnummer", "Kunde", "Adresse", "Beschreibung",
            "Startdatum", "Endedatum", "Status",
        ]
    )
    return ausgabe.getvalue().encode("utf-8-sig")
