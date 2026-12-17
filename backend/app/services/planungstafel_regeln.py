"""
TimeStamps Backend - Planungstafel: Tafel-Filter

Der Filter kennt nur Einsatz-Status. „abwesend“ war keine Status-Auswahl,
sondern eine Vermischung mit den Abwesenheits-Datensaetzen (eigene Zeile
im Board, kein Einsatz) und ist deshalb nicht mehr Filterwert - das
Router-Pattern lehnt ihn mit 422 ab.
"""
from dataclasses import dataclass
from typing import Optional
from uuid import UUID


@dataclass
class BoardFilter:
    abteilung: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    qualifikation_id: Optional[UUID] = None
    maschine_id: Optional[UUID] = None
    auftrag_id: Optional[UUID] = None
    status: Optional[str] = None
    nur_konflikte: bool = False

    def is_empty(self) -> bool:
        return all(
            getattr(self, f) is None or getattr(self, f) is False
            for f in ("abteilung", "kolonne_id", "qualifikation_id", "maschine_id", "auftrag_id", "status", "nur_konflikte")
        )


def apply_filter(zeilen, filter: "BoardFilter"):
    """Filtert Board-Zeilen nach den Tafel-Filtern (OR-Logik je Kategorie)."""
    out = list(zeilen)
    if filter.abteilung:
        out = [z for z in out if z.abteilung == filter.abteilung]
    if filter.kolonne_id:
        out = [z for z in out if z.kolonne_id == filter.kolonne_id]
    if filter.qualifikation_id:
        out = [z for z in out if z.qualifikation_id == filter.qualifikation_id]
    if filter.maschine_id:
        out = [z for z in out if any(e.maschine_id == filter.maschine_id for e in z.einsaetze)]
    if filter.auftrag_id:
        out = [z for z in out if any(e.auftrag_id == filter.auftrag_id for e in z.einsaetze)]
    if filter.status:
        out = [z for z in out if any(e.status == filter.status for e in z.einsaetze)]
    if filter.nur_konflikte:
        out = [z for z in out if z.konflikte]
    return out
