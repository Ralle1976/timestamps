"""
TimeStamps Backend - Urlaubskonto Schemas (MS 12)

Pydantic-Schemas für Jahres-Urlaubskonten (Anspruch, anteilige Kürzung,
Resturlaub mit Verfall) und die Team-Kollisionswarnung.
"""
from datetime import datetime, date
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .common import BaseSchema, TimestampSchema, TenantSchema


# =============================================================================
# REQUESTS
# =============================================================================

class UrlaubskontoCreateRequest(BaseSchema):
    """Urlaubskonto anlegen (Admin); anteiliger Anspruch/Verfall berechnet
    der Service, eintrittsdatum/austrittsdatum begrenzen das Beschäftigungs-
    fenster (§3 BUrlG)"""
    user_id: UUID
    jahr: int = Field(..., ge=2000, le=2100)
    jahresanspruch_tage: Decimal = Field(..., ge=0, le=365)
    uebertrag_tage: Decimal = Field(Decimal("0"), ge=0, le=365)
    vertreter_id: Optional[UUID] = None
    eintrittsdatum: Optional[date] = None
    austrittsdatum: Optional[date] = None
    verfallen_am: Optional[date] = None
    notiz: Optional[str] = Field(None, max_length=500)

    @model_validator(mode="after")
    def zeitraum_plausibel(self):
        if (
            self.eintrittsdatum is not None
            and self.austrittsdatum is not None
            and self.austrittsdatum < self.eintrittsdatum
        ):
            raise ValueError("austrittsdatum liegt vor eintrittsdatum")
        return self


class UrlaubskontoUpdateRequest(BaseSchema):
    """Urlaubskonto ändern (Admin); None-Felder bleiben unverändert"""
    jahresanspruch_tage: Optional[Decimal] = Field(None, ge=0, le=365)
    uebertrag_tage: Optional[Decimal] = Field(None, ge=0, le=365)
    vertreter_id: Optional[UUID] = None
    eintrittsdatum: Optional[date] = None
    austrittsdatum: Optional[date] = None
    verfallen_am: Optional[date] = None
    notiz: Optional[str] = Field(None, max_length=500)


# =============================================================================
# RESPONSES
# =============================================================================

class UrlaubskontoResponse(TimestampSchema, TenantSchema):
    """Roh-Konto ohne Live-Berechnung"""
    id: UUID
    user_id: UUID
    mitarbeiter_name: Optional[str] = None
    personalnummer: Optional[str] = None
    vertreter_id: Optional[UUID]
    jahr: int
    jahresanspruch_tage: float
    uebertrag_tage: float
    eintrittsdatum: Optional[date]
    austrittsdatum: Optional[date]
    verfallen_am: date
    verreichte_tage_snapshot: Optional[float]
    notiz: Optional[str]


class KontoStandDetails(BaseSchema):
    """Live-Stand aus urlaubskonto_service.konto_stand"""
    jahr: int
    jahresanspruch_tage: float
    anspruch_anteilig_tage: float
    uebertrag_tage: float
    uebertrag_verfallen: bool
    verfallen_am: date
    verbraucht_tage: float
    verbleibend_tage: float
    gesamtkontingent_tage: float


class KontoMitStandResponse(BaseModel):
    """GET-Response: Konto-Rohdaten + aktueller Stand"""
    konto: UrlaubskontoResponse
    stand: KontoStandDetails

    model_config = ConfigDict(from_attributes=True)


class KollisionResponse(BaseSchema):
    """Kollege mit genehmigter Abwesenheit im selben Zeitraum"""
    user_id: str
    name: str
    typ: str
    von_datum: date
    bis_datum: date
    ist_vertreter: bool


class MatrixEintragOut(BaseSchema):
    """Einzelne Abwesenheit in der Mitarbeiter-Zeitachsen-Matrix."""
    id: str
    typ: str
    kuerzel: str
    gruppe: str
    label: str
    lohn_wertung: str
    bezahlt: bool
    status: str
    von_datum: date
    bis_datum: date
    grund: Optional[str] = None


class MatrixZeileOut(BaseSchema):
    """Eine Mitarbeiter-Zeile der Zeitachsen-Matrix."""
    user_id: UUID
    name: str
    personalnummer: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    kolonne_name: Optional[str] = None
    urlaub_rest_tage: Optional[float] = None
    eintraege: List[MatrixEintragOut] = Field(default_factory=list)


class MatrixKollisionOut(BaseSchema):
    """Tages-Kollision in einer Kolonne oder zwischen Vertreter-Paar."""
    datum: date
    kolonne_name: str
    anzahl: int
    mitarbeiter_ids: List[str] = Field(default_factory=list)
    mitarbeiter_namen: List[str] = Field(default_factory=list)
    ist_vertreter_konflikt: bool = False


class MatrixFeiertagOut(BaseSchema):
    datum: date
    bezeichnung: str
    halber_tag: bool = False


class MatrixBetriebsferienOut(BaseSchema):
    von_datum: date
    bis_datum: date
    bezeichnung: str


class MatrixKolonneOptionOut(BaseSchema):
    id: str
    name: str


class AbwesenheitsMatrixResponse(BaseSchema):
    """GET /urlaubskonten/matrix — horizontale Mitarbeiter-Zeitachsen-Matrix."""
    von: date
    bis: date
    tage: List[date]
    kolonnen: List[MatrixKolonneOptionOut] = Field(default_factory=list)
    betriebsferien: List[MatrixBetriebsferienOut] = Field(default_factory=list)
    feiertage: List[MatrixFeiertagOut] = Field(default_factory=list)
    kollisionen: List[MatrixKollisionOut] = Field(default_factory=list)
    zeilen: List[MatrixZeileOut] = Field(default_factory=list)
