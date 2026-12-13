"""
TimeStamps Backend - Pausenautomatik Schemas (MS 13)

Settings, run request and result of /pausen-automatik. The placement is either
'mitte' (center of the longest pause-free span) or 'fest' (a fixed local time).
"""
from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

PLATZIERUNGEN = ("mitte", "fest")


class PausenEinstellungen(BaseModel):
    aktiv: bool
    dauer_minuten: int
    platzierung: str
    feste_uhrzeit: str = Field(description="Local time, e.g. 12:30 (only used with 'fest')")


class PausenEinstellungenPut(BaseModel):
    aktiv: bool
    dauer_minuten: int = Field(ge=5, le=120)
    platzierung: str = Field(description="mitte | fest")
    feste_uhrzeit: str = Field(default="12:30", description="HH:MM, local time")


class PausenLaufRequest(BaseModel):
    """Optional restrictions; without them every active employee with stamp
    permission is checked for yesterday and today."""

    user_id: Optional[UUID] = None
    von: Optional[date] = None
    bis: Optional[date] = None


class ErgaenztePause(BaseModel):
    user_id: UUID
    user_name: str
    tag: date
    pause_start: datetime
    pause_ende: datetime
    dauer_minuten: int
    nach_sechs_stunden: bool


class UebersprungenePause(BaseModel):
    user_id: UUID
    user_name: str
    tag: date
    grund: str


class PausenErgebnis(BaseModel):
    gepruefte_tage: int
    ergaenzt: List[ErgaenztePause] = []
    uebersprungen: List[UebersprungenePause] = []
