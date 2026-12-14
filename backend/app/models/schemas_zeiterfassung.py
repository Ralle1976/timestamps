"""
TimeStamps Backend - Pydantic Schemas (Zeiterfassung)
Zeiterfassungs-Schemas, aus schemas.py ausgelagert (File-Size-Regel).
Importpfade bleiben stabil: app.models.schemas re-exportiert diese Namen.
"""
from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator, ConfigDict, ValidationInfo
from typing import Optional
from datetime import datetime, date
from enum import Enum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import uuid
import re

from app.schemas.gps import GpsPlatform, GpsSourceHint, GpsStatus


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
    # Wave 6: nutzerlesbare Drift-Warnung, wenn die Geraeteuhr die
    # mandantenweite Warn-Schwelle ueberschreitet (Stempel geht durch).
    clock_drift_warnung: Optional[str] = None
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

