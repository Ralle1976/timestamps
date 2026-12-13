"""
TimeStamps Backend - Pydantic Schemas
Secure input validation models for all API endpoints
"""
from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator, EmailStr, ConfigDict, ValidationInfo
from typing import Optional, List, TYPE_CHECKING
from datetime import datetime, date, time, timedelta
from enum import Enum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import uuid
import re

from app.schemas.gps import (
    AuftragStandortCreateRequest,
    AuftragStandortResponse,
    GpsPlatform,
    GpsSourceHint,
    GpsStatus,
)


# =============================================================================
# ENUMS
# =============================================================================


class ZeitTyp(str, Enum):
    """Allowed time entry types"""

    KOMMEN = "kommen"
    GEHEN = "gehen"
    PAUSE_START = "pause_start"
    PAUSE_ENDE = "pause_ende"
    DIENSTGANG = "dienstgang"


class RundungsTyp(str, Enum):
    """Rounding types"""

    KEINE = "keine"
    FUENF_MIN = "5_min"
    FUENFZEHN_MIN = "15_min"
    DREISSIG_MIN = "30_min"


from app.models.antrag_typen import AntragTyp, AntragStatus  # noqa: F401 (re-export, Abwärtskompatibilität)
from app.models.rollen import MitarbeiterRolle  # noqa: F401 (re-export, Abwärtskompatibility)


# =============================================================================
# ZEITERFASSUNG SCHEMAS
# =============================================================================


class ClockInRequest(BaseModel):
    """Request schema for clock-in/out"""
    model_config = ConfigDict(use_enum_values=True)

    typ: ZeitTyp
    auftrag_id: Optional[uuid.UUID] = None
    kolonne_id: Optional[uuid.UUID] = None
    notiz: Optional[str] = Field(None, max_length=500)
    intern_notiz: Optional[str] = Field(None, max_length=500)
    kunden_leistungsbeschreibung: Optional[str] = Field(None, max_length=500)
    occurred_at_utc: Optional[datetime] = Field(
        None,
        description="Device-recorded UTC timestamp (e.g. from offline queue)",
    )
    client_sent_at_utc: Optional[datetime] = Field(
        None,
        description="Device UTC clock right at HTTP transmission for drift telemetry",
    )
    event_timezone: Optional[str] = Field(
        None,
        max_length=64,
        description="IANA timezone reported at punch time",
    )

    # GPS location (optional, requires consent)
    gps_lat: Optional[float] = Field(None, ge=-90, le=90)
    gps_lng: Optional[float] = Field(None, ge=-180, le=180)
    gps_accuracy_m: Optional[float] = Field(None, ge=0, le=500000)
    gps_status: Optional[GpsStatus] = None
    gps_source_hint: Optional[GpsSourceHint] = None
    gps_platform: Optional[GpsPlatform] = Field(
        None,
        validation_alias=AliasChoices("gps_platform", "location_platform"),
    )
    gps_consent: Optional[bool] = False
    gps_zweck: Optional[str] = Field(None, max_length=200)

    @field_validator("event_timezone")
    @classmethod
    def validate_event_timezone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("event_timezone darf nicht leer sein")
        try:
            ZoneInfo(cleaned)
        except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
            raise ValueError(f"Ungueltige IANA-Zeitzone: {cleaned}") from exc
        return cleaned

    @field_validator("notiz", "intern_notiz", "kunden_leistungsbeschreibung")
    @classmethod
    def sanitize_notiz(cls, v):
        """Sanitize notiz to prevent XSS"""
        if v is None:
            return v
        v = re.sub(r"<[^>]+>", "", v)
        v = re.sub(r'[<>"\'&]', "", v)
        return v.strip()

    @model_validator(mode='after')
    def validate_gps_consent(self) -> 'ClockInRequest':
        """Ensure GPS consent is given if GPS data provided"""
        # Check if GPS data is provided
        if self.gps_lat is not None or self.gps_lng is not None:
            # GPS data provided, consent is required
            if not self.gps_consent:
                raise ValueError("GPS consent required for location tracking")
            if not self.gps_zweck:
                raise ValueError("GPS purpose (zweck) required for location tracking")
        return self


class ClockInResponse(BaseModel):
    """Response schema for clock-in/out"""

    id: uuid.UUID
    typ: str
    timestamp: datetime
    timestamp_gerundet: datetime
    notiz: Optional[str]
    differenz_sekunden: float
    auftrag_id: Optional[uuid.UUID]
    kolonne_id: Optional[uuid.UUID]
    occurred_at_utc: Optional[datetime] = None
    server_received_at_utc: Optional[datetime] = None
    event_timezone: str = "Europe/Berlin"
    client_clock_drift_sec: Optional[int] = None
    gps_status: Optional[str] = None
    gps_zone_status: Optional[str] = None
    distance_to_target_m: Optional[float] = None
    gps_accuracy_m: Optional[float] = None
    gps_source_hint: Optional[str] = None
    gps_platform: Optional[str] = None
    matched_standort_id: Optional[uuid.UUID] = None

    class Config:
        orm_mode = True
        json_encoders = {datetime: lambda v: v.isoformat()}


class ZeitHistoryRequest(BaseModel):
    """Request schema for time entry history"""

    von_datum: Optional[date] = None
    bis_datum: Optional[date] = None
    typ: Optional[ZeitTyp] = None
    limit: int = Field(100, ge=1, le=1000)
    offset: int = Field(0, ge=0)

    @field_validator("bis_datum")
    @classmethod
    def validate_date_range(cls, v: Optional[date], info: ValidationInfo) -> Optional[date]:
        """Ensure bis_datum is after von_datum"""
        if v is not None:
            data = info.data
            von_datum = data.get("von_datum")
            if von_datum and v < von_datum:
                raise ValueError("bis_datum must be after von_datum")
        return v


class ZeitEintragResponse(BaseModel):
    """Response schema for time entry"""

    id: uuid.UUID
    user_id: uuid.UUID
    typ: str
    timestamp: datetime
    timestamp_gerundet: datetime
    notiz: Optional[str]
    intern_notiz: Optional[str] = None
    kunden_leistungsbeschreibung: Optional[str] = None
    auftrag_id: Optional[uuid.UUID]
    kolonne_id: Optional[uuid.UUID]
    is_manual: bool
    event_timezone: Optional[str] = None
    created_at: datetime

    class Config:
        orm_mode = True


class StornoResponse(BaseModel):
    """Response schema for storno (GoBD: DELETE wird zum stornierten Eintrag)"""

    id: uuid.UUID
    storniert: bool
    grund: str
    storniert_am: datetime


# =============================================================================
# ANTRÄGE (LEAVE REQUESTS) SCHEMAS
# =============================================================================


class AntragCreateRequest(BaseModel):
    """Request schema for creating leave request"""
    model_config = ConfigDict(use_enum_values=True)

    typ: AntragTyp
    von_datum: date
    bis_datum: date
    grund: Optional[str] = Field(None, max_length=1000)
    region: Optional[str] = Field(None, max_length=20)
    mitarbeiter_id: Optional[uuid.UUID] = None

    @field_validator("grund")
    @classmethod
    def sanitize_grund(cls, v):
        if v is None:
            return v
        return re.sub(r"<[^>]+>", "", v).strip()

    @model_validator(mode='after')
    def validate_dates(self) -> 'AntragCreateRequest':
        """Validate date range"""
        if self.bis_datum < self.von_datum:
            raise ValueError("bis_datum must be after or equal to von_datum")
        two_years_ago = date.today() - timedelta(days=730)
        if self.von_datum < two_years_ago:
            raise ValueError("Cannot create request more than 2 years in the past")
        return self


class AntragResponse(BaseModel):
    """Response schema for leave request"""

    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    mitarbeiter_name: Optional[str] = None
    typ: str
    von_datum: date
    bis_datum: date
    dauer_stunden: Optional[float]
    grund: Optional[str]
    status: str
    genehmigt_von: Optional[uuid.UUID]
    genehmigt_am: Optional[datetime]
    ablehnungsgrund: Optional[str]
    gegenvorschlag_von_datum: Optional[date] = None
    gegenvorschlag_bis_datum: Optional[date] = None
    gegenvorschlag_typ: Optional[str] = None
    gegenvorschlag_grund: Optional[str] = None
    gegenvorschlag_von: Optional[uuid.UUID] = None
    gegenvorschlag_am: Optional[datetime] = None
    created_at: datetime

    class Config:
        orm_mode = True


class AntragApprovalRequest(BaseModel):
    """Request schema for approving/rejecting leave request"""
    model_config = ConfigDict(use_enum_values=True)

    status: AntragStatus
    ablehnungsgrund: Optional[str] = Field(None, max_length=500)

    @model_validator(mode='after')
    def validate_rejection_reason(self) -> 'AntragApprovalRequest':
        """Require reason if rejecting"""
        # status is already a string due to use_enum_values=True
        if self.status == AntragStatus.ABGELEHNT and not self.ablehnungsgrund:
            raise ValueError("Ablehnungsgrund required when rejecting")
        return self


# =============================================================================
# KOLONNEN SCHEMAS
# =============================================================================


class KolonneCreateRequest(BaseModel):
    """Request schema for creating Kolonne"""

    name: str = Field(..., min_length=1, max_length=100)
    beschreibung: Optional[str] = Field(None, max_length=500)
    kolonnenführer_id: Optional[uuid.UUID] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Ensure name contains only letters (incl. German umlauts), digits, spaces, hyphens, underscores"""
        if not re.match(r"^[a-zA-Z0-9äöüÄÖÜß\s\-_]+$", v):
            raise ValueError("Name must be alphanumeric: only letters, numbers, spaces, hyphens, and underscores allowed")
        return v.strip()


class KolonneMitgliedAddRequest(BaseModel):
    """Request schema for adding a member to a Kolonne (ORG-014)"""

    user_id: uuid.UUID
    rolle: str = Field("mitglied", pattern="^(mitglied|fuehrer)$")
    ist_haupt: bool = False
    gueltig_von: Optional[date] = None
    gueltig_bis: Optional[date] = None

    @model_validator(mode="after")
    def validate_zeitraum(self) -> "KolonneMitgliedAddRequest":
        """Membership window must be a valid range"""
        if (
            self.gueltig_von is not None
            and self.gueltig_bis is not None
            and self.gueltig_von > self.gueltig_bis
        ):
            raise ValueError("gueltig_von must not be after gueltig_bis")
        return self


class KolonneMitgliedResponse(BaseModel):
    """Response schema for a Kolonne membership (kolonne_mitglied)"""

    id: uuid.UUID
    kolonne_id: uuid.UUID
    user_id: uuid.UUID
    name: str
    rolle: str
    ist_haupt: bool
    gueltig_von: Optional[date]
    gueltig_bis: Optional[date]
    created_at: datetime


class KolonneResponse(BaseModel):
    """Response schema for Kolonne"""

    id: uuid.UUID
    name: str
    beschreibung: Optional[str]
    kolonnenführer_id: Optional[uuid.UUID]
    is_active: bool
    created_at: datetime
    # Additiv (D3): Mitgliedschaften, nur beim Einzelabruf gefüllt
    mitglieder: Optional[List[KolonneMitgliedResponse]] = None

    class Config:
        orm_mode = True


# =============================================================================
# AUFTRÄGE SCHEMAS
# =============================================================================


class AuftragCreateRequest(BaseModel):
    """Request schema for creating Auftrag"""

    name: str = Field(..., min_length=1, max_length=200)
    nummer: Optional[str] = Field(None, max_length=50)
    beschreibung: Optional[str] = Field(None, max_length=1000)
    kunde: Optional[str] = Field(None, max_length=200)
    adresse: Optional[str] = Field(None, max_length=500)
    start_datum: Optional[date] = None
    ende_datum: Optional[date] = None
    budget_stunden: Optional[float] = Field(None, ge=0)
    # Additiv (D3, AUF-023): Kolonnen-Zuweisung
    kolonne_id: Optional[uuid.UUID] = None
    # Optional primary OSM pin on creation
    standort: Optional[AuftragStandortCreateRequest] = None

    @field_validator("name", "kunde", "adresse")
    @classmethod
    def sanitize_text(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize text fields"""
        if v is None:
            return v
        v = re.sub(r"<[^>]+>", "", v)
        return v.strip()

    @field_validator("nummer")
    @classmethod
    def validate_nummer(cls, v: Optional[str]) -> Optional[str]:
        """Ensure nummer is alphanumeric"""
        if v is None:
            return v
        if not re.match(r"^[a-zA-Z0-9\-_]+$", v):
            raise ValueError("Nummer can only contain letters, numbers, hyphens, and underscores")
        return v.strip()


class AuftragResponse(BaseModel):
    """Response schema for Auftrag"""

    id: uuid.UUID
    name: str
    nummer: Optional[str]
    beschreibung: Optional[str]
    kunde: Optional[str]
    adresse: Optional[str]
    start_datum: Optional[date]
    ende_datum: Optional[date]
    status: str
    budget_stunden: Optional[float]
    is_active: bool
    created_at: datetime
    # Additiv (D3, AUF-023): Kolonnen-Zuweisung
    kolonne_id: Optional[uuid.UUID] = None
    # Optional primary OSM pin on creation
    standort: Optional[AuftragStandortCreateRequest] = None
    # MS 2
    typ: str = "kunde"  # kunde | intern (interner Gemeinkosten-Sammelauftrag)
    standorte: List[AuftragStandortResponse] = Field(default_factory=list)

    class Config:
        orm_mode = True


# =============================================================================
# MITARBEITER SCHEMAS
# =============================================================================


class MitarbeiterCreateRequest(BaseModel):
    """Request schema for creating Mitarbeiter (Admin only)"""
    model_config = ConfigDict(use_enum_values=True)

    email: EmailStr
    name: str = Field(..., min_length=1, max_length=200)
    vorname: Optional[str] = Field(None, max_length=100)
    nachname: Optional[str] = Field(None, max_length=100)
    personalnummer: Optional[str] = Field(None, max_length=50)
    rolle: MitarbeiterRolle = MitarbeiterRolle.MITARBEITER
    kolonne_id: Optional[uuid.UUID] = None
    telefon: Optional[str] = Field(None, max_length=50)

    @field_validator("telefon")
    @classmethod
    def validate_telefon(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not re.match(r"^[\d\s\+\-\(\)\/]+$", v):
            raise ValueError("Invalid phone number format")
        return v.strip()


class MitarbeiterResponse(BaseModel):
    """Response schema for Mitarbeiter"""

    id: uuid.UUID
    email: str
    name: str
    vorname: Optional[str]
    nachname: Optional[str]
    personalnummer: Optional[str]
    rolle: str
    kolonne_id: Optional[uuid.UUID]
    telefon: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        orm_mode = True


# =============================================================================
# CSV EXPORT SCHEMAS
# =============================================================================


class CSVExportRequest(BaseModel):
    """Request schema for CSV export"""

    von_datum: date
    bis_datum: date
    format: str = Field("datev", pattern="^(datev|simple|excel)$")
    user_ids: Optional[List[uuid.UUID]] = None

    @field_validator("bis_datum")
    @classmethod
    def validate_date_range(cls, v: date, info: ValidationInfo) -> date:
        if v is not None:
            von_datum = info.data.get("von_datum")
            if von_datum:
                if v < von_datum:
                    raise ValueError("bis_datum must be after von_datum")
                if (v - von_datum).days > 365:
                    raise ValueError("Export range cannot exceed 1 year")
        return v


# TENANT SETTINGS SCHEMAS
class TenantSettingsUpdateRequest(BaseModel):
    rundung: Optional[RundungsTyp] = None
    auto_ausstempelung: Optional[bool] = None
    auto_ausstempelung_zeit: Optional[time] = None
    pause_automatisch: Optional[bool] = None
    erlaubte_edit_tage: Optional[int] = Field(None, ge=0, le=365)


class TenantSettingsResponse(BaseModel):
    rundung: str
    auto_ausstempelung: bool
    auto_ausstempelung_zeit: Optional[time]
    pause_automatisch: bool
    pause_dauer: Optional[str]
    erlaubte_edit_tage: int

    class Config:
        orm_mode = True
