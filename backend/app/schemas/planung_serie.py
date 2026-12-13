"""
TimeStamps Backend - Planung Schemas: Serientermine (MS 9)

A series stores the RRULE and its first start; occurrences are shown in a
preview before they are materialised as entries. Ausnahmen: include_*-Flags
heben den Standard-Skip für Samstag/Sonntag/Feiertag auf; die Strategie
skip|shift_next_workday|include steuert Feiertage und wird auf die
bestehende DB-Regel (auslassen|verschieben|ignorieren) abgebildet.
"""
from datetime import date, datetime
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from .common import BaseSchema

STRATEGIE_ZU_REGEL = {
    "skip": "auslassen",
    "shift_next_workday": "verschieben",
    "include": "ignorieren",
}
REGEL_ZU_STRATEGIE = {regel: strategie for strategie, regel in STRATEGIE_ZU_REGEL.items()}


class FeiertagsRegel(str, Enum):
    AUSLASSEN = "auslassen"
    VERSCHIEBEN = "verschieben"
    IGNORIEREN = "ignorieren"


class FeiertagsStrategie(str, Enum):
    SKIP = "skip"
    SHIFT_NEXT_WORKDAY = "shift_next_workday"
    INCLUDE = "include"


def _strategie_pruefen(modell) -> None:
    """Translate the strategy/alias inputs into include_* and feiertags_regel."""
    gesetzt = getattr(modell, "model_fields_set", set())
    if getattr(modell, "skip_sundays", None) is not None:
        if "include_sundays" in gesetzt and modell.include_sundays == modell.skip_sundays:
            raise ValueError("include_sundays und skip_sundays widersprechen sich")
        modell.include_sundays = not modell.skip_sundays
    if getattr(modell, "skip_holidays", None) is not None:
        if "include_holidays" in gesetzt and modell.include_holidays == modell.skip_holidays:
            raise ValueError("include_holidays und skip_holidays widersprechen sich")
        modell.include_holidays = not modell.skip_holidays
    strategie = getattr(modell, "feiertags_strategie", None)
    if strategie is not None:
        if (
            "feiertags_regel" in gesetzt
            and modell.feiertags_regel != STRATEGIE_ZU_REGEL[strategie.value]
        ):
            raise ValueError("feiertags_strategie und feiertags_regel widersprechen sich")
        modell.feiertags_regel = FeiertagsRegel(STRATEGIE_ZU_REGEL[strategie.value])
        if strategie == FeiertagsStrategie.INCLUDE:
            modell.include_holidays = True


class SeriePatch(BaseSchema):
    titel: Optional[str] = Field(None, min_length=1, max_length=200)
    rrule: Optional[str] = Field(None, min_length=1, max_length=500)
    start: Optional[AwareDatetime] = None
    dauer_minuten: Optional[int] = Field(None, ge=1, le=1440)
    feiertags_regel: Optional[FeiertagsRegel] = None
    feiertags_strategie: Optional[FeiertagsStrategie] = None
    skip_holidays: Optional[bool] = None
    skip_sundays: Optional[bool] = None
    include_saturdays: Optional[bool] = None
    include_sundays: Optional[bool] = None
    include_holidays: Optional[bool] = None
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    beschreibung: Optional[str] = Field(None, max_length=2000)
    ressourcen_ids: Optional[List[UUID]] = Field(None, max_length=50)
    ist_aktiv: Optional[bool] = None

    @model_validator(mode="after")
    def _ausnahmen(self) -> "SeriePatch":
        _strategie_pruefen(self)
        return self


class SerieIn(BaseSchema):
    titel: str = Field(..., min_length=1, max_length=200)
    # RRULE without DTSTART, e.g. "FREQ=WEEKLY;BYDAY=MO,TU"
    rrule: str = Field(..., min_length=1, max_length=500)
    start: AwareDatetime
    dauer_minuten: int = Field(..., ge=1, le=1440)
    feiertags_regel: FeiertagsRegel = FeiertagsRegel.AUSLASSEN
    feiertags_strategie: Optional[FeiertagsStrategie] = None
    # Defaults: Feiertage und Sonntage werden übersprungen
    skip_holidays: Optional[bool] = None
    skip_sundays: Optional[bool] = None
    include_saturdays: bool = False
    include_sundays: bool = False
    include_holidays: bool = False
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    beschreibung: Optional[str] = Field(None, max_length=2000)
    ressourcen_ids: List[UUID] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def _ausnahmen(self) -> "SerieIn":
        _strategie_pruefen(self)
        return self


class SerieOut(BaseSchema):
    id: UUID
    titel: str
    rrule: str
    start: datetime
    dauer_minuten: int
    feiertags_regel: FeiertagsRegel
    feiertags_strategie: FeiertagsStrategie
    include_saturdays: bool
    include_sundays: bool
    include_holidays: bool
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    beschreibung: Optional[str] = None
    ressourcen_ids: List[UUID]
    ist_aktiv: bool
    regel_text: str
    generiert_bis: Optional[datetime] = None


class SerieVorschauIn(BaseSchema):
    bis: date
    ab: Optional[date] = None


class SerienterminOut(BaseSchema):
    serie_start: datetime
    start: datetime
    ende: datetime
    feiertag: bool
    verschoben: bool
    # False for a skipped holiday, Sunday or non-working day
    wird_angelegt: bool
    # sonntag | samstag | feiertag | arbeitstag
    hindernis: Optional[str] = None
    existiert: bool


class SerieVorschauOut(BaseSchema):
    anzahl: int
    termine: List[SerienterminOut]
    hinweise: List[str] = Field(default_factory=list)


class SerieGenerierenIn(BaseSchema):
    bis: date
    ab: Optional[date] = None
    entwuerfe_ersetzen: bool = True


class SerieGenerierenOut(BaseSchema):
    erstellt: int
    ersetzt: int
    uebersprungen: int
    hinweise: List[str] = Field(default_factory=list)
