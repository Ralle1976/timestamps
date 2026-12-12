"""
TimeStamps Backend - Planung Schemas: Termine, Konflikte, Kapazität (MS 9)

Entry times are timezone-aware ISO 8601 (the frontend sends
toISOString()); naive timestamps are rejected instead of being stored as
an unknown zone.
"""
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import AwareDatetime, Field

from .common import BaseSchema
from .planung_ressource import RessourceOut


class PlanStatus(str, Enum):
    ENTWURF = "entwurf"
    VORGEMERKT = "vorgemerkt"
    FREIGEGEBEN = "freigegeben"
    BESTAETIGT = "bestaetigt"
    ABGESCHLOSSEN = "abgeschlossen"
    ENTFALLEN = "entfallen"


class KonfliktTyp(str, Enum):
    DOPPELT_GEBUCHT = "doppelt_gebucht"
    SPERRZEIT = "sperrzeit"
    ABWESENHEIT = "abwesenheit"
    BEDIENER_FEHLT = "bediener_fehlt"
    FREIER_TAG = "freier_tag"


class KonfliktGrad(str, Enum):
    BLOCKIERT = "blockiert"
    WARNUNG = "warnung"


class Ampel(str, Enum):
    GRUEN = "gruen"
    GELB = "gelb"
    ROT = "rot"
    GRAU = "grau"


class TerminPatch(BaseSchema):
    titel: Optional[str] = Field(None, min_length=1, max_length=200)
    start: Optional[AwareDatetime] = None
    ende: Optional[AwareDatetime] = None
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    notiz: Optional[str] = Field(None, max_length=2000)
    ausnahme_grund: Optional[str] = Field(None, max_length=500)
    ressourcen_ids: Optional[List[UUID]] = Field(None, max_length=50)
    # Ausnahmen von Skip-Sonntag/Skip-Feiertag/Skip-freier-Tag
    include_saturdays: Optional[bool] = None
    include_sundays: Optional[bool] = None
    include_holidays: Optional[bool] = None


class TerminIn(BaseSchema):
    titel: str = Field(..., min_length=1, max_length=200)
    start: AwareDatetime
    ende: AwareDatetime
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    notiz: Optional[str] = Field(None, max_length=2000)
    ausnahme_grund: Optional[str] = Field(None, max_length=500)
    ressourcen_ids: List[UUID] = Field(default_factory=list, max_length=50)
    # Standard: Sonntage, Feiertage und freie Tage werden nicht geplant
    include_saturdays: bool = False
    include_sundays: bool = False
    include_holidays: bool = False


class KonfliktOut(BaseSchema):
    typ: KonfliktTyp
    grad: KonfliktGrad
    meldung: str
    ressource_id: Optional[UUID] = None
    ressource_name: Optional[str] = None
    eintrag_id: Optional[UUID] = None
    titel: Optional[str] = None
    von: Optional[datetime] = None
    bis: Optional[datetime] = None
    datum: Optional[date] = None


class TerminOut(BaseSchema):
    id: UUID
    titel: str
    start: datetime
    ende: datetime
    status: PlanStatus
    auftrag_id: Optional[UUID] = None
    auftrag_name: Optional[str] = None
    auftrag_adresse: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    kolonne_name: Optional[str] = None
    serie_id: Optional[UUID] = None
    serie_start: Optional[datetime] = None
    ausnahme_grund: Optional[str] = None
    notiz: Optional[str] = None
    include_saturdays: bool = False
    include_sundays: bool = False
    include_holidays: bool = False
    ressourcen: List[RessourceOut]


class TerminAntwort(BaseSchema):
    eintrag: TerminOut
    konflikte: List[KonfliktOut]
    # a multi-day entry becomes one block per allowed day
    weitere: List[TerminOut] = Field(default_factory=list)
    # ArbZG §9/§11 and §3b EStG hints when Sundays/holidays are included
    hinweise: List[str] = Field(default_factory=list)


class TerminStatusIn(BaseSchema):
    status: PlanStatus
    force: bool = False
    grund: Optional[str] = Field(None, max_length=500)


class TerminErsetzenIn(BaseSchema):
    ressource_id: UUID
    ersatz_ressource_id: UUID
    force: bool = False


class KapazitaetTagOut(BaseSchema):
    datum: date
    ist_arbeitstag: bool
    ist_feiertag: bool
    feiertag: Optional[str] = None
    brutto_stunden: Decimal
    abwesenheit_stunden: Decimal
    netto_stunden: Decimal
    geplant_stunden: Decimal
    auslastung_prozent: Optional[Decimal] = None
    ampel: Ampel


class KapazitaetSummeOut(BaseSchema):
    brutto_stunden: Decimal
    abwesenheit_stunden: Decimal
    netto_stunden: Decimal
    geplant_stunden: Decimal
    auslastung_prozent: Optional[Decimal] = None
    ampel: Ampel


class KapazitaetOut(BaseSchema):
    von: date
    bis: date
    datenbasis: Literal["vollstaendig", "unvollstaendig"]
    hinweise: List[str]
    summe: KapazitaetSummeOut
    tage: List[KapazitaetTagOut]


class HorizontOut(BaseSchema):
    sichtbarkeits_horizont_tage: int
    sichtbar_bis: datetime


class PlanEinstellungIn(BaseSchema):
    sichtbarkeits_horizont_tage: int = Field(..., ge=1, le=365)
    kolonne_id: Optional[UUID] = None


class PlanEinstellungOut(BaseSchema):
    horizont_tage: int
    kolonne_id: Optional[UUID] = None
    geerbt: bool
