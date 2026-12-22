"""
TimeStamps Backend - GDPR Pydantic Schemas
DSGVO-konforme Löschung & Pseudonymisierung (Art. 17 DSGVO)
"""
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from enum import Enum
import uuid


# =============================================================================
# ENUMS
# =============================================================================


class DeletionStatus(str, Enum):
    """Status of deletion request"""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


# =============================================================================
# GDPR DELETION REQUEST SCHEMAS
# =============================================================================


class DeletionRequest(BaseModel):
    """Request schema for user data deletion (Art. 17 DSGVO)"""

    reason: str = Field(
        ...,
        min_length=10,
        max_length=1000,
        description="Reason for deletion request (required by Art. 17 DSGVO)"
    )

    @validator("reason")
    def sanitize_reason(cls, v):
        """Sanitize reason to prevent XSS"""
        import re
        if v:
            # Remove HTML tags
            v = re.sub(r"<[^>]+>", "", v)
            # Remove potentially dangerous characters
            v = re.sub(r'[<>"\'&]', "", v)
            v = v.strip()
        return v

    class Config:
        use_enum_values = True


class DeletionApproval(BaseModel):
    """Admin approval/rejection of deletion request"""

    approved: bool = Field(..., description="Approve (true) or reject (false) deletion")
    reason: Optional[str] = Field(
        None,
        max_length=1000,
        description="Reason for decision (required if rejected)"
    )

    @validator("reason")
    def validate_reason_if_rejected(cls, v, values):
        """Require reason if rejecting"""
        if not values.get("approved") and not v:
            raise ValueError("Reason required when rejecting deletion request (Art. 17(3) DSGVO)")
        return v

    @validator("reason")
    def sanitize_reason(cls, v):
        """Sanitize reason to prevent XSS"""
        import re
        if v:
            v = re.sub(r"<[^>]+>", "", v)
            v = re.sub(r'[<>"\'&]', "", v)
            v = v.strip()
        return v


class DeletionRequestResponse(BaseModel):
    """Response schema for deletion request"""

    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    requested_at: datetime
    requested_reason: str
    status: DeletionStatus
    admin_id: Optional[uuid.UUID] = None
    admin_decision_at: Optional[datetime] = None
    admin_decision_reason: Optional[str] = None
    executed_at: Optional[datetime] = None

    # Additional computed fields
    user_email: Optional[str] = None
    user_name: Optional[str] = None
    admin_email: Optional[str] = None
    admin_name: Optional[str] = None

    class Config:
        orm_mode = True
        use_enum_values = True
        json_encoders = {datetime: lambda v: v.isoformat()}


class DeletionRequestListResponse(BaseModel):
    """Response schema for list of deletion requests"""

    total: int
    requests: list[DeletionRequestResponse]


class PseudonymizationResult(BaseModel):
    """Result of pseudonymization operation"""

    user_id: uuid.UUID
    pseudonymized_at: datetime
    tables_affected: list[str]
    records_modified: dict[str, int]  # table_name -> record_count

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =============================================================================
# GDPR DATA EXPORT SCHEMAS (Art. 15 & 20 DSGVO - Data Access & Portability)
# =============================================================================


class GDPRExportFormat(str, Enum):
    """Supported export formats for GDPR data export"""
    JSON = "json"
    CSV = "csv"
    PDF = "pdf"


class GDPRDataCategory(str, Enum):
    """GDPR data categories for selective export"""
    STAMMDATEN = "stammdaten"
    ZEITERFASSUNG = "zeiterfassung"
    ANTRAEGE = "antraege"
    ARBEITSZEITKONTO = "arbeitszeitkonto"
    URLAUBSKONTO = "urlaubskonto"
    AUDIT_LOG = "audit_log"
    GPS_CONSENT = "gps_consent"


class DataExportRequest(BaseModel):
    """Request schema for data export (Art. 20 DSGVO) - Legacy"""

    format: str = Field(
        "json",
        pattern="^(json|csv|xml)$",
        description="Export format: json, csv, or xml"
    )
    include_audit_log: bool = Field(
        False,
        description="Include audit log in export"
    )


class GDPRExportRequest(BaseModel):
    """Enhanced request schema for GDPR data export (Art. 15 DSGVO)"""

    format: GDPRExportFormat = Field(
        default=GDPRExportFormat.JSON,
        description="Export format: json, csv, or pdf"
    )

    categories: Optional[list[GDPRDataCategory]] = Field(
        default=None,
        description="Specific data categories to export (default: all)"
    )

    date_from: Optional[datetime] = Field(
        default=None,
        description="Start date for time entries (optional)"
    )

    date_to: Optional[datetime] = Field(
        default=None,
        description="End date for time entries (optional)"
    )

    @validator("date_to")
    def validate_date_range(cls, v, values):
        """Ensure date_to is after date_from"""
        if v and values.get("date_from"):
            if v < values["date_from"]:
                raise ValueError("date_to must be after date_from")
        return v

    class Config:
        use_enum_values = True


# =============================================================================
# GDPR EXPORT DATA SCHEMAS - Individual Categories
# =============================================================================


class GDPRStammdaten(BaseModel):
    """Personal master data (from mitarbeiter table)"""

    user_id: uuid.UUID
    tenant_id: uuid.UUID
    personalnummer: Optional[str]
    vorname: str
    nachname: str
    email: str
    telefon: Optional[str]
    rolle: str
    kolonne_id: Optional[uuid.UUID]
    kolonne_name: Optional[str]
    aktiv: bool
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRZeiteintrag(BaseModel):
    """Time entry data (from zeiteintrag table)"""

    id: uuid.UUID
    timestamp: datetime
    timestamp_gerundet: datetime
    typ: str
    notiz: Optional[str]
    auftrag_id: Optional[uuid.UUID]
    auftrag_name: Optional[str]
    kolonne_id: Optional[uuid.UUID]
    kolonne_name: Optional[str]

    # GPS data (if consent given)
    gps_lat: Optional[float]
    gps_lng: Optional[float]
    gps_consent: Optional[bool]
    gps_zweck: Optional[str]

    created_at: datetime

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRAntrag(BaseModel):
    """Leave request data (from antrag table)"""

    id: uuid.UUID
    typ: str
    von_datum: datetime
    bis_datum: datetime
    anzahl_tage: float
    grund: Optional[str]
    status: str
    genehmigt_von_id: Optional[uuid.UUID]
    genehmigt_von_name: Optional[str]
    genehmigt_am: Optional[datetime]
    ablehnungsgrund: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRArbeitszeitkonto(BaseModel):
    """Working time account data (from arbeitszeitkonto table)"""

    id: uuid.UUID
    monat: datetime
    soll_stunden: float
    ist_stunden: float
    ueberstunden: float
    ueberstunden_kumuliert: float
    urlaub_genommen: float
    krank_tage: float
    created_at: datetime

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRUrlaubskonto(BaseModel):
    """Vacation account data (from urlaubskonten table)"""

    id: uuid.UUID
    jahr: int
    jahresanspruch_tage: float
    uebertrag_tage: float
    eintrittsdatum: Optional[datetime] = None
    austrittsdatum: Optional[datetime] = None
    verfallen_am: datetime
    verreichte_tage_snapshot: Optional[float] = None
    vertreter_id: Optional[uuid.UUID] = None
    notiz: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRKontoBewegung(BaseModel):
    """Account ledger movement (from konto_bewegungen table)"""

    id: uuid.UUID
    konto_typ: str
    vorgangsart: str
    betrag: float
    periode_jahr: int
    periode_monat: Optional[int] = None
    gueltig_am: datetime
    grund: str
    storniert_bewegung_id: Optional[uuid.UUID] = None
    created_at: datetime

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRAuditLog(BaseModel):
    """Audit log entry (from audit_log table)"""

    id: uuid.UUID
    timestamp: datetime
    action: str
    resource_type: str
    resource_id: Optional[uuid.UUID]
    details: Optional[dict]
    ip_address: Optional[str]
    user_agent: Optional[str]

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRGPSConsent(BaseModel):
    """GPS consent records"""

    id: uuid.UUID
    consent_given: bool
    zweck: str
    timestamp: datetime
    revoked_at: Optional[datetime]

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


# =============================================================================
# GDPR COMPLETE USER DATA EXPORT SCHEMA
# =============================================================================


class GDPRUserData(BaseModel):
    """
    Complete GDPR user data export

    This contains ALL personal data stored about a user
    in compliance with Art. 15 DSGVO (Right to data access)
    """

    # Meta information
    export_timestamp: datetime = Field(
        description="When this export was generated"
    )
    export_format: str = Field(
        description="Export format (json, csv, pdf)"
    )
    user_id: uuid.UUID = Field(
        description="User ID of the exported data"
    )
    tenant_id: uuid.UUID = Field(
        description="Tenant ID"
    )

    # Data categories
    stammdaten: Optional[GDPRStammdaten] = Field(
        description="Personal master data (name, email, role, etc.)"
    )

    zeiterfassung: list[GDPRZeiteintrag] = Field(
        default=[],
        description="All time tracking entries"
    )

    antraege: list[GDPRAntrag] = Field(
        default=[],
        description="All leave requests (vacation, sick leave, etc.)"
    )

    arbeitszeitkonto: list[GDPRArbeitszeitkonto] = Field(
        default=[],
        description="Working time account history (monthly)"
    )

    urlaubskonto: list[GDPRUrlaubskonto] = Field(
        default=[],
        description="Annual vacation accounts"
    )

    konto_bewegungen: list[GDPRKontoBewegung] = Field(
        default=[],
        description="Vacation and overtime ledger movements"
    )

    audit_log: list[GDPRAuditLog] = Field(
        default=[],
        description="Audit trail of user actions"
    )

    gps_consents: list[GDPRGPSConsent] = Field(
        default=[],
        description="GPS consent history"
    )

    # Statistics
    total_time_entries: int = Field(
        default=0,
        description="Total number of time entries"
    )
    total_leave_requests: int = Field(
        default=0,
        description="Total number of leave requests"
    )
    total_audit_entries: int = Field(
        default=0,
        description="Total number of audit log entries"
    )

    # GDPR information
    data_retention_info: Optional[dict[str, str]] = Field(
        default=None,
        description="Information about data retention periods"
    )

    legal_basis: Optional[dict[str, str]] = Field(
        default=None,
        description="Legal basis for data processing (GDPR Art. 6)"
    )

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            uuid.UUID: lambda v: str(v)
        }


class GDPRDataUsageInfo(BaseModel):
    """
    Information about what data is stored and why
    (GDPR Art. 13/14 - Information obligation)
    """

    categories: list[dict] = Field(
        description="Data categories with purpose and legal basis"
    )

    retention_periods: dict[str, str] = Field(
        description="Data retention periods per category"
    )

    recipients: list[str] = Field(
        description="Who has access to the data"
    )

    rights: list[str] = Field(
        description="User rights under GDPR"
    )

    contact: dict[str, str] = Field(
        description="Contact information for data protection officer"
    )

    last_updated: datetime = Field(
        description="When this information was last updated"
    )

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class DataExportResponse(BaseModel):
    """Response schema for data export - Legacy"""

    user_id: uuid.UUID
    exported_at: datetime
    format: str
    data_url: str  # Pre-signed download URL
    expires_at: datetime

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# =============================================================================
# GDPR CONSENT SCHEMAS (Art. 7 DSGVO)
# =============================================================================


class ConsentUpdate(BaseModel):
    """Update user consent for data processing"""

    gps_tracking_consent: Optional[bool] = Field(
        None,
        description="Consent for GPS location tracking"
    )
    marketing_consent: Optional[bool] = Field(
        None,
        description="Consent for marketing communications"
    )
    data_processing_consent: Optional[bool] = Field(
        None,
        description="Consent for general data processing"
    )


class ConsentResponse(BaseModel):
    """Response schema for user consents"""

    user_id: uuid.UUID
    gps_tracking_consent: bool
    gps_tracking_consent_date: Optional[datetime]
    marketing_consent: bool
    marketing_consent_date: Optional[datetime]
    data_processing_consent: bool
    data_processing_consent_date: Optional[datetime]
    last_updated: datetime

    class Config:
        orm_mode = True
        json_encoders = {datetime: lambda v: v.isoformat()}
