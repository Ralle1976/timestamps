"""Antwortmodelle der Audit-Forensik: Ereignisse auf einer gemeinsamen Zeitachse."""
from datetime import date, datetime
from typing import Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

ForensikTyp = Literal[
    "stempel",
    "storno",
    "korrektur",
    "entscheidung",
    "satz",
    "zeitmodell",
    "stammdaten",
    "vier_augen",
    "konto",
    "aenderung",
    "abschluss",
]
AnomalieGrad = Literal["hoch", "mittel", "niedrig"]


class ForensikAnomalie(BaseModel):
    """Markierung eines Ereignisses: immer Code, Grad und Text, nie nur Farbe."""

    code: str
    grad: AnomalieGrad
    text: str


class ForensikEreignis(BaseModel):
    id: str
    typ: ForensikTyp
    zeitpunkt: datetime
    titel: str
    mitarbeiter_id: Optional[UUID] = None
    mitarbeiter_name: Optional[str] = None
    akteur_id: Optional[UUID] = None
    akteur_name: Optional[str] = None
    wirksam_ab: Optional[date] = None
    details: Dict[str, str] = Field(default_factory=dict)
    anomalien: List[ForensikAnomalie] = Field(default_factory=list)


class ForensikAntwort(BaseModel):
    von: date
    bis: date
    ereignisse: List[ForensikEreignis]
    gesamt: int
    limit_erreicht: bool
    anzahl_nach_typ: Dict[str, int]
    anzahl_nach_anomalie: Dict[str, int]
    schwellen: Dict[str, int]
