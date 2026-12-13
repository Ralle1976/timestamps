"""
TimeStamps Backend - CSV-Monatsbericht (Analytics)

Excel-kompatibles CSV: Semikolon, UTF-8 mit BOM, CRLF, Dezimalkomma.
Textfelder (Name, Personalnummer) laufen durch den zentralen
Formula-Injection-Schutz; Zahlen werden aus Decimal formatiert und NICHT
gehaertet, damit negative Salden echte Zahlen bleiben.
"""
import csv
import io
from typing import Sequence

from app.services.analytics_auswertung import MitarbeiterKennzahlen
from app.services.export_generators import sanitize_csv_value
from app.utils.download_headers import dezimal_de

SPALTEN = (
    "Personalnummer",
    "Mitarbeiter",
    "Zeitraum",
    "Soll-Stunden",
    "Ist-Stunden",
    "Saldo-Stunden",
    "Kumulativ-Saldo",
    "Urlaub-Stunden",
    "Krank-Stunden",
    "Nacht-Stunden",
    "Sonntag-Stunden",
    "Feiertag-Stunden",
    "Pausenverstoesse",
    "Tagesverstoesse",
    "Ruhezeitverstoesse",
    "Compliance",
)

_STATUS_TEXT = {
    "gruen": "gruen",
    "gelb": "gelb (Sonn-/Feiertagsarbeit dokumentieren)",
    "rot": "rot (ArbZG-Verstoss)",
    "keine_daten": "keine Daten",
}


def _text(wert: object) -> str:
    return sanitize_csv_value(str(wert)) if wert is not None else ""


def monatsbericht_csv(
    kennzahlen: Sequence[MitarbeiterKennzahlen], zeitraum_label: str
) -> bytes:
    """Monats-/Wochenbericht als CSV (eine Zeile je Mitarbeiter)."""
    ausgabe = io.StringIO(newline="")
    writer = csv.writer(
        ausgabe, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n"
    )
    writer.writerow(SPALTEN)
    for k in kennzahlen:
        writer.writerow([
            _text(k.personalnummer or ""),
            _text(k.name),
            _text(zeitraum_label),
            dezimal_de(k.soll_stunden),
            dezimal_de(k.ist_stunden),
            dezimal_de(k.saldo_stunden),
            dezimal_de(k.kumulativ_saldo_stunden),
            dezimal_de(k.urlaub_stunden),
            dezimal_de(k.krank_stunden),
            dezimal_de(k.nacht_stunden),
            dezimal_de(k.sonntag_stunden),
            dezimal_de(k.feiertag_stunden),
            k.pausen_verstoesse,
            k.tages_verstoesse,
            k.ruhezeit_verstoesse,
            _text(_STATUS_TEXT.get(k.compliance_status, k.compliance_status)),
        ])
    return ausgabe.getvalue().encode("utf-8-sig")
