"""
TimeStamps Backend - Pydantic Schemas
Secure input validation models for all API endpoints
"""
from pydantic import BaseModel, Field, field_validator, model_validator, EmailStr, ConfigDict, ValidationInfo
from typing import Any, Dict, List, Optional
from datetime import datetime, date, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import uuid
import re

from app.schemas.gps import (
    AuftragStandortCreateRequest,
    AuftragStandortResponse,
)


from app.models.antrag_typen import AntragTyp, AntragStatus  # noqa: F401 (re-export, Abwärtskompatibilität)
from app.models.rollen import MitarbeiterRolle  # noqa: F401 (re-export, Abwärtskompatibility)

# Wave 6: Zeiterfassungs-Schemas leben in schemas_zeiterfassung.py (Single
# Responsibility, File-Size-Regel); Re-Export haelt Importpfade stabil.
from app.models.schemas_zeiterfassung import (  # noqa: E402,F401
    ClockInRequest,
    ClockInResponse,
    RundungsTyp,
    ZeitTyp,
    ZeitHistoryRequest,
    ZeitEintragResponse,
    StornoResponse,
)

# =============================================================================
# ANTRÄGE (LEAVE REQUESTS) SCHEMAS
# =============================================================================


MAX_ABWESENHEIT_TAGE = 366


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
        if (self.bis_datum - self.von_datum).days + 1 > MAX_ABWESENHEIT_TAGE:
            raise ValueError(f"Zeitraum max. {MAX_ABWESENHEIT_TAGE} Tage")
        two_years_ago = date.today() - timedelta(days=730)
        if self.von_datum < two_years_ago:
            raise ValueError("Cannot create request more than 2 years in the past")
        return self


class AntragResponse(BaseModel):
    """Response schema for leave request"""

    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    mitarbeiter_name: Optional[str] = None
    mitarbeiter_aktiv: Optional[bool] = None
    mitarbeiter_austrittsdatum: Optional[date] = None
    typ: str
    von_datum: date
    bis_datum: date
    dauer_stunden: Optional[float]
    grund: Optional[str]
    status: str
    genehmigt_von: Optional[uuid.UUID]
    genehmigt_am: Optional[datetime]
    ablehnungsgrund: Optional[str]
    storniert_von: Optional[uuid.UUID] = None
    storniert_am: Optional[datetime] = None
    storno_grund: Optional[str] = None
    gegenvorschlag_von_datum: Optional[date] = None
    gegenvorschlag_bis_datum: Optional[date] = None
    gegenvorschlag_typ: Optional[str] = None
    gegenvorschlag_grund: Optional[str] = None
    gegenvorschlag_von: Optional[uuid.UUID] = None
    gegenvorschlag_am: Optional[datetime] = None
    warnungen: List[str] = Field(default_factory=list)
    efzg_hinweis: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        orm_mode = True


class AntragKollisionItem(BaseModel):
    """Team collision entry for request approval context"""

    user_id: uuid.UUID
    name: str
    typ: str
    von_datum: date
    bis_datum: date
    ist_vertreter: bool = False


class AntragPruefKontextResponse(BaseModel):
    """Approval context for a leave request (leave balance, employment status, collisions)"""

    antrag_id: uuid.UUID
    mitarbeiter_id: uuid.UUID
    mitarbeiter_name: str
    mitarbeiter_aktiv: bool
    eintrittsdatum: Optional[date] = None
    austrittsdatum: Optional[date] = None
    ausgeschieden: bool = False
    beschaeftigungsstatus: str
    antrag_nach_austritt: bool = False
    urlaubskonto_vorhanden: bool = False
    jahr: int
    jahresanspruch_tage: Optional[float] = None
    verbraucht_tage: Optional[float] = None
    resturlaub_tage: Optional[float] = None
    beantragte_arbeitstage: float = 0.0
    geschaetzte_stunden: float = 0.0
    resturlaub_nach_genehmigung: Optional[float] = None
    resturlaub_ueberschritten: bool = False
    # Own absence already booked on these days: an approval is refused with 409.
    genehmigung_geblockt: bool = False
    # Employment refuses filing and approval with 409: inactive or exited employee,
    # or days outside the employment window. None when nothing blocks.
    beschaeftigungs_sperre_grund: Optional[str] = None
    kollisionen: List[AntragKollisionItem] = Field(default_factory=list)
    warnungen: List[str] = Field(default_factory=list)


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


class AntragStornoRequest(BaseModel):
    """Request schema for cancelling/revoking an approved leave request (GoBD)."""

    grund: str = Field(..., min_length=5, max_length=500)

    @field_validator("grund")
    @classmethod
    def _clean_grund(cls, v: str) -> str:
        cleaned = re.sub(r"<[^>]+>", "", v).strip()
        if len(cleaned) < 5:
            raise ValueError("Begründung muss mindestens 5 Zeichen enthalten")
        return cleaned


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
        # min_length counts before the strip: a name of blanks is no name
        if not v.strip():
            raise ValueError("Name must not be blank")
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
    # Wave 6: ArbZG-Auswertungszeitzone (IANA) fuer diesen Auftrag;
    # None = Mandanten-Setting erben (Fallback Europe/Berlin)
    arbzg_zeitzone: Optional[str] = Field(None, max_length=64)
    # Optional primary OSM pin on creation
    standort: Optional[AuftragStandortCreateRequest] = None

    @field_validator("arbzg_zeitzone")
    @classmethod
    def validate_arbzg_zeitzone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("arbzg_zeitzone darf nicht leer sein")
        try:
            ZoneInfo(cleaned)
        except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
            raise ValueError(f"Ungueltige IANA-Zeitzone: {cleaned}") from exc
        return cleaned[:64]

    @field_validator("name", "kunde", "adresse")
    @classmethod
    def sanitize_text(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize text fields"""
        if v is None:
            return v
        v = re.sub(r"<[^>]+>", "", v)
        return v.strip()

    # after sanitize_text (definition order): sees the stripped name
    @field_validator("name")
    @classmethod
    def validate_name_gefuellt(cls, v: str) -> str:
        """min_length counts before the sanitiser strips: a name of blanks is no name."""
        if not v:
            raise ValueError("name darf nicht leer sein")
        return v

    @field_validator("nummer")
    @classmethod
    def validate_nummer(cls, v: Optional[str]) -> Optional[str]:
        """Ensure nummer is alphanumeric"""
        if v is None:
            return v
        if not re.match(r"^[a-zA-Z0-9\-_]+$", v):
            raise ValueError("Nummer can only contain letters, numbers, hyphens, and underscores")
        return v.strip()

    @model_validator(mode="after")
    def validate_zeitraum(self) -> "AuftragCreateRequest":
        """An order cannot end before it starts (same rule as the membership window)."""
        if (
            self.start_datum is not None
            and self.ende_datum is not None
            and self.ende_datum < self.start_datum
        ):
            raise ValueError("start_datum must not be after ende_datum")
        return self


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
    # Wave 6: ArbZG-Auswertungszeitzone des Auftrags (None = Mandanten-Setting)
    arbzg_zeitzone: Optional[str] = None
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
