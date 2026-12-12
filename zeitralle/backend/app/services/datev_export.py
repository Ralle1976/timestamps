"""
TimeStamps Backend - DATEV-Lohnartenexport

Erzeugt eine DATEV-kompatible Lohnarten-Datei (LODAS-Lohnarten-Import):
Semikolon-getrennt, Kopfzeile, eine Zeile je (Mitarbeiter, Lohnart),
Dezimalkomma, Windows-Zeilenenden. Kodierung wahlweise UTF-8 mit BOM
(Default, Excel-freundlich) oder CP1252.

Bewusste Abgrenzung: Das ist KEIN zertifizierter DATEV-EXTF-Buchungsstapel.
Es ist der uebliche Lohnarten-Import (Personalnummer; Lohnart; Wert), den
DATEV LODAS/Lohn und Gehalt akzeptiert.

Lohnarten (fest dokumentiert, damit Buchhaltung sie zuordnen kann):
1000 Normalstunden, 1001 Ueberstunden, 1010 Nachtstunden,
1020 Sonntagsstunden, 1030 Feiertagsstunden.

Sicherheit: Textfelder (Personalnummer) laufen durch den zentralen
Formula-Injection-Schutz; Zahlen werden aus Decimal formatiert und NICHT
mit einem Quote-Praefix versehen — ein negativer Ueberstundensaldo bleibt
eine echte negative Zahl.
"""
import csv
import io
from typing import Sequence

from app.services.analytics_auswertung import MitarbeiterKennzahlen
from app.services.export_generators import sanitize_csv_value
from app.services.lohnauswertung import lohnart_wert
from app.utils.download_headers import dezimal_de

LOHNART_NORMALSTUNDEN = "1000"
LOHNART_UEBERSTUNDEN = "1001"
LOHNART_NACHTSTUNDEN = "1010"
LOHNART_SONNTAGSSTUNDEN = "1020"
LOHNART_FEIERTAGSSTUNDEN = "1030"
# MS 8: §3b-EStG-Splits aus dem Schichtplan-Zuschlags-Feed
# (schicht_zuschlaege.ZuschlagService — minutengenauer Mitternachts-Split)
LOHNART_SFN_NACHT = "1040"       # §3b Abs. 1: 20:00-04:00, max. 25 %
LOHNART_SFN_SAMSTAG = "1050"     # §3b Abs. 4 (Mandanten-Entscheid)
LOHNART_SFN_VORFEIERTAG = "1060"  # Vor Feiertagen (Folgetag ist Feiertag)
LOHNART_WECHSELSCHICHT = "1070"  # §3b Abs. 1 S. 1 Nr. 2, BMF 24.2.1998

LOHNART_BEZEICHNUNGEN = {
    LOHNART_NORMALSTUNDEN: "Normalstunden",
    LOHNART_UEBERSTUNDEN: "Ueberstunden",
    LOHNART_NACHTSTUNDEN: "Nachtstunden",
    LOHNART_SONNTAGSSTUNDEN: "Sonntagsstunden",
    LOHNART_FEIERTAGSSTUNDEN: "Feiertagsstunden",
    LOHNART_SFN_NACHT: "Nachtzuschlaege (3b, 20-04)",
    LOHNART_SFN_SAMSTAG: "Samstagszuschlaege (3b)",
    LOHNART_SFN_VORFEIERTAG: "Vorfeiertagszuschlaege (3b)",
    LOHNART_WECHSELSCHICHT: "Wechselschichtzuschlag (3b)",
}

DATEV_SPALTEN = (
    "Personalnummer",
    "Lohnart",
    "Bezeichnung",
    "Wert",
    "Einheit",
    "Buchungstext",
)

DATEV_ENCODINGS = ("utf-8-sig", "cp1252")


def _personalnummer(k: MitarbeiterKennzahlen) -> str:
    """DATEV braucht eine Personalnummer; fehlt sie, wird sie deterministisch
    aus der Mitarbeiter-ID abgeleitet (im Buchungstext als Ersatz erkennbar)."""
    return k.personalnummer or f"U{k.user_id.hex[:8].upper()}"


def _buchungstext(bezeichnung: str, zeitraum_label: str) -> str:
    return f"{bezeichnung} {zeitraum_label}"


def _lohnarten_zeilen(k: MitarbeiterKennzahlen, zeitraum_label: str):
    """Werte je Lohnart ueber kanonische lohnauswertung (inkl. Ueberstunden-
    und Festgehalt-Doppelzahlungs-Schutz); 0-Zeilen werden ausgelassen."""
    return [
        (LOHNART_NORMALSTUNDEN, lohnart_wert(k, "normalstunden")),
        (LOHNART_UEBERSTUNDEN, lohnart_wert(k, "ueberstunden")),
        (LOHNART_NACHTSTUNDEN, lohnart_wert(k, "nachtstunden")),
        (LOHNART_SONNTAGSSTUNDEN, lohnart_wert(k, "sonntagsstunden")),
        (LOHNART_FEIERTAGSSTUNDEN, lohnart_wert(k, "feiertagsstunden")),
    ]


def datev_lohnarten_csv(
    kennzahlen: Sequence[MitarbeiterKennzahlen],
    zeitraum_label: str,
    *,
    encoding: str = "utf-8-sig",
) -> bytes:
    """DATEV-Lohnartenexport als Bytes (Semikolon, Dezimalkomma, CRLF)."""
    if encoding not in DATEV_ENCODINGS:
        raise ValueError(
            f"Kodierung muss eine von {DATEV_ENCODINGS} sein, nicht {encoding!r}"
        )

    # Mitarbeiter nach Personalnummer/Name sortieren; innerhalb eines
    # Mitarbeiters sind die Lohnarten bereits aufsteigend definiert.
    sortiert = sorted(
        kennzahlen, key=lambda k: (_personalnummer(k), k.name or "")
    )
    zeilen = []
    for k in sortiert:
        personalnummer = _personalnummer(k)
        for lohnart, wert in _lohnarten_zeilen(k, zeitraum_label):
            if wert == 0:
                continue
            zeilen.append((
                sanitize_csv_value(personalnummer),
                lohnart,
                LOHNART_BEZEICHNUNGEN[lohnart],
                dezimal_de(wert),
                "STD",
                sanitize_csv_value(_buchungstext(LOHNART_BEZEICHNUNGEN[lohnart], zeitraum_label)),
            ))

    ausgabe = io.StringIO(newline="")
    writer = csv.writer(
        ausgabe, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n"
    )
    writer.writerow(DATEV_SPALTEN)
    writer.writerows(zeilen)
    return ausgabe.getvalue().encode(encoding, errors="replace")
