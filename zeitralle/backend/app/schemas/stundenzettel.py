"""
TimeStamps Backend - Projekt-Stundenzettel Schemas (MS 13)

Request bodies and responses of /stundenzettel. Hours travel as decimal
strings with two decimal places ("7.50"), dates ISO, timestamps ISO 8601
with zone - the sheet is a GoBD record, so nothing is rounded silently.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class StundenzettelAnlegenRequest(BaseModel):
    kw_start: date


class StundenzettelPositionEingabe(BaseModel):
    """One cell of the weekly matrix (order x day); hours of exactly 0 are dropped."""

    auftrag_id: UUID
    wochentag: int = Field(ge=0, le=6)
    stunden: Decimal = Field(ge=0)
    notiz: Optional[str] = None


class StundenzettelPositionenRequest(BaseModel):
    positionen: List[StundenzettelPositionEingabe]


class StundenzettelNotizRequest(BaseModel):
    notiz: Optional[str] = None


class StundenzettelGrundRequest(BaseModel):
    grund: str


class StundenzettelPosition(BaseModel):
    id: UUID
    auftrag_id: UUID
    auftrag_nummer: Optional[str] = None
    auftrag_name: str
    wochentag: int
    stunden: str
    notiz: Optional[str] = None


class StundenzettelAuftragSumme(BaseModel):
    auftrag_id: UUID
    stunden: str


class StundenzettelKopf(BaseModel):
    """Sheet without its positions (list view)."""

    id: UUID
    user_id: UUID
    user_name: str
    kw_start: date
    status: str
    gesamt_stunden: str
    notiz: Optional[str] = None
    abgegeben_am: Optional[datetime] = None
    abgegeben_von_name: Optional[str] = None
    freigegeben_am: Optional[datetime] = None
    freigegeben_von_name: Optional[str] = None
    freigegeben_notiz: Optional[str] = None
    zurueckgegeben_am: Optional[datetime] = None
    zurueckgegeben_von_name: Optional[str] = None
    zurueckgabe_grund: Optional[str] = None
    storniert_am: Optional[datetime] = None
    storniert_von_name: Optional[str] = None
    storno_grund: Optional[str] = None
    erstellt_am: Optional[datetime] = None
    aktualisiert_am: Optional[datetime] = None


class StundenzettelDetail(StundenzettelKopf):
    positionen: List[StundenzettelPosition] = []
    # seven sums, index = weekday (0 = Monday)
    tages_summen: List[str]
    auftrag_summen: List[StundenzettelAuftragSumme] = []
