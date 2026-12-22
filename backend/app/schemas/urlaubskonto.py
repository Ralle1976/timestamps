"""
TimeStamps Backend - Urlaubskonto Schemas (MS 12)

Pydantic-Schemas für Jahres-Urlaubskonten (Anspruch, anteilige Kürzung,
Resturlaub mit Verfall) und die Team-Kollisionswarnung.
"""
from datetime import date
from decimal import Decimal
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from .arbeitszeitkonto import pruefe_bewegung_vorzeichen
from .common import BaseSchema, TimestampSchema, TenantSchema


# =============================================================================
# REQUESTS
# =============================================================================

# Meldung der Fenster-Regel; Anlage und Änderung antworten denselben Text.
BESCHAEFTIGUNGSFENSTER_UMGEKEHRT = "austrittsdatum liegt vor eintrittsdatum"


def pruefe_beschaeftigungsfenster(
    eintrittsdatum: Optional[date], austrittsdatum: Optional[date]
) -> None:
    """Lehnt ein umgekehrtes Beschäftigungsfenster ab; eine offene Seite ist gültig."""
    if (
        eintrittsdatum is not None
        and austrittsdatum is not None
        and austrittsdatum < eintrittsdatum
    ):
        raise ValueError(BESCHAEFTIGUNGSFENSTER_UMGEKEHRT)


# Meldung der Halbtag-Regel (#226); die Spalten sind Numeric(5, 1) und hätten
# sonst still gerundet.
HALBTAGE_SCHRITT = "muss in halben Tagen angegeben werden (z. B. 28 oder 28,5)"


def pruefe_halbtage(feld: Optional[str], wert: Optional[Decimal]) -> None:
    """Lehnt Werte ab, die kein Vielfaches eines halben Tages sind (0,25 oder 0,3); None gilt als nicht gesetzt."""
    if wert is not None and wert % Decimal("0.5") != 0:
        raise ValueError(f"{feld} {HALBTAGE_SCHRITT}")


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

    @field_validator("jahresanspruch_tage", "uebertrag_tage")
    @classmethod
    def _halbe_tage(cls, wert: Decimal, info: ValidationInfo) -> Decimal:
        pruefe_halbtage(info.field_name, wert)
        return wert

    @model_validator(mode="after")
    def zeitraum_plausibel(self):
        pruefe_beschaeftigungsfenster(self.eintrittsdatum, self.austrittsdatum)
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

    @field_validator("jahresanspruch_tage", "uebertrag_tage")
    @classmethod
    def _halbe_tage(cls, wert: Optional[Decimal], info: ValidationInfo) -> Optional[Decimal]:
        pruefe_halbtage(info.field_name, wert)
        return wert

    @model_validator(mode="after")
    def zeitraum_und_pflichtfelder_plausibel(self):
        for pflichtfeld in ("jahresanspruch_tage", "uebertrag_tage", "verfallen_am"):
            if pflichtfeld in self.model_fields_set and getattr(self, pflichtfeld) is None:
                raise ValueError(f"{pflichtfeld} darf nicht null sein")
        # Prüft nur den Body. Ein Patch mit einem Datum sieht das gespeicherte
        # andere nicht - das prüft konto_aktualisieren.
        pruefe_beschaeftigungsfenster(self.eintrittsdatum, self.austrittsdatum)
        return self


# =============================================================================
# RESPONSES
# =============================================================================

class UrlaubskontoResponse(TimestampSchema, TenantSchema):
    """Roh-Konto ohne Live-Berechnung"""
    id: UUID
    user_id: UUID
    mitarbeiter_name: Optional[str] = None
    personalnummer: Optional[str] = None
    # Stand des Mitarbeiter-Stammsatzes (is_active), None ohne Stammsatz.
    # Ausscheiden schreibt nur den Stammsatz, nicht die Konto-Zeile (#125).
    mitarbeiter_aktiv: Optional[bool] = None
    vertreter_id: Optional[UUID]
    # Name und Stand des Stammsatzes des Vertreters, wie beim Kontoinhaber nur
    # innerhalb des Mandanten aufgelöst (#222): Ein ausgeschiedener Vertreter
    # fehlt in der Auswahl der aktiven Mitarbeiter, die Antwort benennt ihn trotzdem.
    vertreter_name: Optional[str] = None
    vertreter_aktiv: Optional[bool] = None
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
    """Kollege mit genehmigter Abwesenheit im selben Zeitraum.

    name ist der Anzeigename; gehört der Stammsatz nicht zum Mandanten,
    steht "Person nicht im Mandant" statt der Kennung.
    """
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
    total_zeilen: int | None = None
    limit: int | None = None
    offset: int = 0


class UrlaubskontoBewegungCreateRequest(BaseSchema):
    """Urlaubskonto-Buchung (+/- Tage != 0) fuer Auszahlung, Korrektur, Uebertrag oder Verfall."""

    user_id: UUID
    vorgangsart: Literal["auszahlung", "korrektur", "uebertrag", "verfall"]
    betrag: Decimal
    gueltig_am: date = Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))
    periode_jahr: Optional[int] = Field(None, ge=2000, le=2100)
    periode_monat: Optional[int] = Field(None, ge=1, le=12)
    grund: str = Field(..., min_length=3, max_length=500)

    @field_validator("betrag")
    @classmethod
    def _betrag_max_zwei_nachkommastellen(cls, v: Decimal) -> Decimal:
        if v != v.quantize(Decimal("0.01")):
            raise ValueError("betrag darf maximal zwei Nachkommastellen haben")
        if v == 0:
            raise ValueError("betrag darf nicht 0 sein")
        return v

    @model_validator(mode="after")
    def _vorzeichen_und_periode_gueltig(self) -> "UrlaubskontoBewegungCreateRequest":
        pruefe_bewegung_vorzeichen(self.vorgangsart, self.betrag)
        if self.periode_jahr is None:
            self.periode_jahr = self.gueltig_am.year
        if self.periode_monat is None:
            self.periode_monat = self.gueltig_am.month
        if self.periode_jahr != self.gueltig_am.year:
            raise ValueError("periode_jahr muss zum Jahr von gueltig_am passen")
        if self.periode_monat is not None and self.periode_monat != self.gueltig_am.month:
            raise ValueError("periode_monat muss zum Monat von gueltig_am passen")
        return self

    @field_validator("grund")
    @classmethod
    def _clean_grund(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("grund muss mindestens 3 Zeichen haben")
        return cleaned
