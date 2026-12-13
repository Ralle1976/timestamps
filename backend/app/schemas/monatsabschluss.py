"""
TimeStamps Backend - Monatsabschluss Schemas (MS 12)

Pydantic-Schemas für den 3-Stufen-Monatsabschluss (Mitarbeiter-Freigabe
→ Vorgesetzten-Prüfung mit Blocker-Checkliste → Lohn-Festschreibung).
"""
from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .common import BaseSchema, TimestampSchema, TenantSchema

Stufe = Literal["keine", "mitarbeiter", "vorgesetzt", "lohn"]


# =============================================================================
# REQUESTS
# =============================================================================

class FreigabeRequest(BaseSchema):
    """Stufe 1: Mitarbeiter-Freigabe mit optionalem Kommentar"""
    kommentar: Optional[str] = Field(None, max_length=500)


class PruefungRequest(BaseSchema):
    """Stufe 2: Vorgesetzten-Prüfung; mit ArbZG-Warnungen ist die ausdrück-
    liche Kenntnisnahme Pflicht (sonst 409)"""
    arbzg_bestaetigt: bool = False


# =============================================================================
# RESPONSES
# =============================================================================

class MonatsabschlussResponse(TimestampSchema, TenantSchema):
    """Abschluss-Zeile einer Person für einen Monat"""
    id: UUID
    user_id: UUID
    jahr: int
    monat: int = Field(..., ge=1, le=12)
    stufe: Stufe
    freigabe_am: Optional[datetime]
    freigabe_kommentar: Optional[str]
    geprueft_am: Optional[datetime]
    geprueft_von: Optional[UUID]
    blocker_snapshot: Optional[dict]
    arbzg_verstoesse_bestaetigt: bool
    festgeschrieben_am: Optional[datetime]
    festgeschrieben_von: Optional[UUID]


class MonatsStatusZeile(BaseSchema):
    """Eine der 12 Monats-Zeilen der persönlichen Status-Übersicht"""
    jahr: int
    monat: int
    stufe: Stufe
    festgeschrieben: bool


class UebersichtZeile(BaseSchema):
    """Zeile der Admin-Übersicht: alle aktiven Mitarbeiter eines Monats"""
    user_id: str
    name: str
    stufe: Stufe
    festgeschrieben: bool
    arbzg_bestaetigt: bool


class BlockerEintrag(BaseSchema):
    """Ein Blocker aus der Prüfung: stabiler Code, Klartext und Details"""
    code: str
    text: str
    details: List[str] = []


class ChecklisteResponse(BaseSchema):
    """Blocker-Checkliste eines Monats (Vorschau vor der Prüfung)"""
    ok: bool
    blocker: List[BlockerEintrag]
    arbzg_anzahl: int


class MonatsStatusResponse(BaseModel):
    """GET /monatsabschluesse/status: persönliche 12-Monats-Sicht"""
    jahr: int
    monate: List[MonatsStatusZeile]

    model_config = ConfigDict(from_attributes=True)


PeriodeStatus = Literal["OPEN", "REVIEW_LOCKED", "CLOSED_GOBD"]


class PeriodenCockpitZeile(BaseSchema):
    user_id: str
    name: str
    personalnummer: Optional[str] = None
    stufe: Stufe
    periode_status: PeriodeStatus
    ist_festgehalt: bool = False
    employment_type: str = "FULL_TIME"
    arbzg_bestaetigt: bool = False
    r8_blocker_count: int = 0
    r8_blocker_codes: List[str] = Field(default_factory=list)


class RetroDeltaCreate(BaseSchema):
    user_id: UUID
    ursprung_jahr: int = Field(..., ge=2000, le=2100)
    ursprung_monat: int = Field(..., ge=1, le=12)
    ziel_jahr: int = Field(..., ge=2000, le=2100)
    ziel_monat: int = Field(..., ge=1, le=12)
    datum: str = Field(..., description="YYYY-MM-DD im Ursprungsmonat")
    lohnart: str = Field("1001", min_length=1, max_length=32)
    stunden_delta: float = Field(..., ge=-200, le=200)
    grund: str = Field(..., min_length=5, max_length=500)


class RetroDeltaOut(BaseSchema):
    id: UUID
    user_id: UUID
    mitarbeiter_name: str
    ursprung_jahr: int
    ursprung_monat: int
    ziel_jahr: int
    ziel_monat: int
    datum: str
    lohnart: str
    stunden_delta: float
    grund: str
    created_at_utc: datetime


class PeriodenCockpitResponse(BaseSchema):
    jahr: int
    monat: int
    zeilen: List[PeriodenCockpitZeile]
    retro_deltas: List[RetroDeltaOut] = Field(default_factory=list)
    festgehalt_schutz_anzahl: int = 0


class FestgehaltUpdateRequest(BaseSchema):
    ist_festgehalt: bool
    grund: str = Field("Stammdatenpflege Lohnart-Schutz", min_length=3, max_length=300)


class FestgehaltUpdateResponse(BaseSchema):
    user_id: UUID
    ist_festgehalt: bool
