"""
TimeStamps Backend - Lohnarten-Positionen (gemeinsamer Datentyp)

Eine Position ist eine Zeile, die in einen Lohn-Export geht: Mitarbeiter,
Lohnart, Wert und Zeitraum. Alle Generatoren (DATEV LODAS, DATEV LuG,
DACH-CSV) und das Export-Ledger arbeiten auf diesem Typ - deshalb liegt er
in einem eigenen Modul ohne DB- und Formatabhaengigkeiten.

Der Schluessel (`schluessel`) identifiziert die Zeile im Ledger. Er enthaelt
bewusst NICHT den Wert: eine Korrektur ist derselbe Schluessel mit neuem Wert.
"""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional, Tuple
from uuid import UUID

_ZWEI_STELLEN = Decimal("0.01")

# Kompensationen sind keine Arbeitszeit: Normalstunden sind Ist minus
# Urlaub/Krank (identisch zu datev_export._lohnarten_zeilen).
KOMPENSATIONS_QUELLEN = ("urlaub", "krank")


def quantisiere(wert: Any) -> Decimal:
    """Zwei Nachkommastellen, kaufmaennisch gerundet."""
    return Decimal(str(wert)).quantize(_ZWEI_STELLEN, rounding=ROUND_HALF_UP)


def ersatz_personalnummer(user_id: UUID) -> str:
    """Deterministischer Ersatz, wenn keine Personalnummer gepflegt ist.

    Gleiche Formel wie im bestehenden DATEV-Export, damit ein Mitarbeiter in
    alten und neuen Dateien dieselbe Kennung traegt.
    """
    return f"U{user_id.hex[:8].upper()}"


@dataclass(frozen=True)
class LohnartPosition:
    """Eine zu exportierende Lohnarten-Zeile."""

    mitarbeiter_id: Optional[UUID]
    personalnummer: str
    mitarbeiter_name: str
    lohnart: str
    bezeichnung: str
    wert: Decimal
    einheit: str
    kostenstelle: Optional[str]
    zeitraum_von: date
    zeitraum_bis: date
    korrektur_typ: str = "NEU"
    vorgaenger_wert: Optional[Decimal] = None

    @property
    def schluessel(self) -> Tuple[str, str, date, date]:
        """Ledger-Schluessel: Personalnummer + Lohnart + Zeitraum."""
        return (self.personalnummer, self.lohnart, self.zeitraum_von, self.zeitraum_bis)

    @property
    def buchungstext(self) -> str:
        """Kurzer Text fuer Beleg/Buchung (Korrektur/Storno sichtbar)."""
        if self.korrektur_typ == "KORREKTUR":
            return f"Korrektur {self.bezeichnung} (Vorgaenger {self.vorgaenger_wert})"
        if self.korrektur_typ == "STORNO":
            return f"Storno {self.bezeichnung}"
        return self.bezeichnung
