"""
TimeStamps Backend - Urlaubskonto Schemas (MS 12)

Pydantic-Schemas für Jahres-Urlaubskonten (Anspruch, anteilige Kürzung,
Resturlaub mit Verfall) und die Team-Kollisionswarnung.
"""
from datetime import datetime, date
from decimal import Decimal
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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
    bewegungen_tage: float = 0.0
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


class UrlaubskontoBewegungCreateRequest(BaseSchema):
    """Urlaubskonto-Buchung (+/- Tage != 0) fuer Auszahlung, Korrektur, Uebertrag oder Verfall."""

    user_id: UUID
    vorgangsart: Literal["auszahlung", "korrektur", "uebertrag", "verfall"]
    betrag: Decimal
    gueltig_am: date
    periode_jahr: Optional[int] = Field(None, ge=2000, le=2100)
    periode_monat: Optional[int] = Field(None, ge=1, le=12)
    grund: str = Field(..., min_length=3, max_length=500)

    @field_validator("betrag")
    @classmethod
    def _betrag_nonzero(cls, v: Decimal) -> Decimal:
        if v == 0:
            raise ValueError("betrag darf nicht 0 sein")
        return v

    @field_validator("grund")
    @classmethod
    def _clean_grund(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("grund muss mindestens 3 Zeichen haben")
        return cleaned
