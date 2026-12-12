"""
TimeStamps Backend - Planung Schemas: Maschinenzeiten (MS 9)

Actual machine hours on orders. A running entry has ende=null; the
costing per order applies the rate valid at the entry start.
"""
from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from .common import BaseSchema


class MaschinenzeitIn(BaseSchema):
    ressource_id: UUID
    auftrag_id: UUID
    start: AwareDatetime
    ende: Optional[AwareDatetime] = None
    plan_eintrag_id: Optional[UUID] = None
    mitarbeiter_id: Optional[UUID] = None
    pause_minuten: int = Field(0, ge=0, le=1440)
    notiz: Optional[str] = Field(None, max_length=2000)

    @model_validator(mode="after")
    def _zeitraum(self) -> "MaschinenzeitIn":
        if self.ende is not None and self.ende <= self.start:
            raise ValueError("ende muss nach start liegen")
        return self


class MaschinenzeitStornoIn(BaseSchema):
    grund: str = Field(..., min_length=1, max_length=500)


class MaschinenzeitOut(BaseSchema):
    id: UUID
    ressource_id: UUID
    auftrag_id: Optional[UUID] = None
    plan_eintrag_id: Optional[UUID] = None
    mitarbeiter_id: Optional[UUID] = None
    start: datetime
    ende: Optional[datetime] = None
    pause_minuten: int
    notiz: Optional[str] = None
    dauer_stunden: Decimal
    storniert: bool
    storno_grund: Optional[str] = None
    storno_am: Optional[datetime] = None


class NachkalkulationPostenOut(BaseSchema):
    ressource_id: UUID
    name: str
    stunden: Decimal
    satz_eur: Optional[Decimal] = None
    betrag_eur: Optional[Decimal] = None


class NachkalkulationOut(BaseSchema):
    auftrag_id: UUID
    gesamt_stunden: Decimal
    gesamt_betrag_eur: Decimal
    # entries without a valid rate: counted, not priced
    ohne_satz: int
    posten: List[NachkalkulationPostenOut]
