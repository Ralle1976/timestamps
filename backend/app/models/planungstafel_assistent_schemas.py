"""
TimeStamps Backend - Planungstafel Assistent Schemas (Planer 2.0, Slice 2)

Antworten von Woche kopieren, Ersatz-Vorschlag und Tafel-Hinweisen:
Namen, Slot, Datum und Begruendung. Eine Abwesenheit erscheint nur als
Typ (Urlaub, Krank …) — der Antraggrund gehoert nicht in die Antwort
(Art. 9 DSGVO).
"""
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

WocheKopierenGrund = Literal[
    "abwesenheit", "feiertag", "doppelbelegung", "maschinenkonflikt",
    "ruhezeit", "qualifikation", "auftrag_inaktiv", "deaktiviert",
]


class WocheKopierenRequest(BaseModel):
    # beliebiger Tag der Woche — der Service rechnet auf Montag um
    quell_von: date
    ziel_von: date
    # Standard ist die Vorschau; gespeichert wird nur ausdruecklich
    dry_run: bool = True


class WocheKopierenEintragOut(BaseModel):
    quell_einsatz_id: UUID
    # Zeile der Tafel: Mitarbeiter, Fahrzeug oder Maschine
    name: str
    # Tag in der Zielwoche
    datum: date
    slot: str
    auftrag_name: str | None = None
    # erst nach dem echten Kopieren gesetzt, in der Vorschau leer
    einsatz_id: UUID | None = None


class WocheKopierenUebersprungenOut(WocheKopierenEintragOut):
    typ: WocheKopierenGrund
    grund: str


class WocheKopierenResponse(BaseModel):
    dry_run: bool
    quell_von: date
    ziel_von: date
    uebernommen: list[WocheKopierenEintragOut] = []
    uebersprungen: list[WocheKopierenUebersprungenOut] = []


class ErsatzKandidatOut(BaseModel):
    mitarbeiter_id: UUID
    name: str
    kolonne_id: UUID | None = None
    kolonne_name: str | None = None
    # Kolonne des Mitarbeiters, der bisher eingeplant war
    gleiche_kolonne: bool = False
    # Luftlinie zum naechsten anderen Einsatz am selben Tag; leer ohne
    # Koordinaten oder ohne weiteren Einsatz
    entfernung_m: int | None = None
    # weiche Hinweise (Wegezeit) — der Kandidat ist trotzdem frei
    hinweise: list[str] = []


class ErsatzVorschlagResponse(BaseModel):
    einsatz_id: UUID
    # warum der Einsatz so nicht bleiben kann; leer, wenn der bisherige
    # Mitarbeiter passt und nur umgeplant werden soll
    konflikte: list[str] = []
    vorschlaege: list[ErsatzKandidatOut] = []


class HinweisOut(BaseModel):
    typ: Literal["qualifikation", "horizont"]
    einsatz_id: UUID
    text: str


class HinweiseResponse(BaseModel):
    von: date
    bis: date
    hinweise: list[HinweisOut] = []
