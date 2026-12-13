"""TimeStamps Backend - Pydantic Schemas for GPS & OpenStreetMap Add-on."""
from __future__ import annotations

from datetime import datetime
import re
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

GpsModus = Literal["aus", "optional", "aussendienst_pflicht", "immer_pflicht_mit_consent"]
GpsStatus = Literal[
    "captured_high_accuracy",
    "captured_coarse_or_fused",
    "permission_denied",
    "signal_unavailable",
    "timeout",
    "not_supported",
    "skipped_by_user",
    "disabled_by_policy",
]
GpsSourceHint = Literal["gnss_candidate", "fused_or_network_possible", "unavailable"]
GpsPlatform = Literal["android", "ios", "desktop"]
GpsZoneStatus = Literal["green", "yellow", "red", "uncertain_accuracy", "unknown"]

GPS_MODI: tuple[str, ...] = ("aus", "optional", "aussendienst_pflicht", "immer_pflicht_mit_consent")
GPS_STATUS_WERTE: tuple[str, ...] = (
    "captured_high_accuracy",
    "captured_coarse_or_fused",
    "permission_denied",
    "signal_unavailable",
    "timeout",
    "not_supported",
    "skipped_by_user",
    "disabled_by_policy",
)
GPS_SOURCE_HINTS: tuple[str, ...] = ("gnss_candidate", "fused_or_network_possible", "unavailable")
GPS_PLATFORMS: tuple[str, ...] = ("android", "ios", "desktop")
GPS_ZONE_STATUS_WERTE: tuple[str, ...] = ("green", "yellow", "red", "uncertain_accuracy", "unknown")


def _clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = re.sub(r"<[^>]+>", "", value).strip()
    return cleaned or None


class GpsCaptureMixin(BaseModel):
    """Shared GPS capture fields for Schicht A & Schicht B punch requests."""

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

    @field_validator("gps_zweck")
    @classmethod
    def _clean_zweck(cls, v: Optional[str]) -> Optional[str]:
        return _clean_text(v)

    @model_validator(mode="after")
    def validate_gps_consent_fields(self) -> "GpsCaptureMixin":
        has_lat = self.gps_lat is not None
        has_lng = self.gps_lng is not None
        if has_lat != has_lng:
            raise ValueError("gps_lat und gps_lng muessen gemeinsam uebermittelt werden")
        if has_lat or has_lng:
            if not self.gps_consent:
                raise ValueError("GPS consent required for location tracking")
            if not self.gps_zweck:
                raise ValueError("GPS purpose (zweck) required for location tracking")
        return self


class GpsSettingsPutRequest(BaseModel):
    """Mandanten-Konfiguration für GPS-Add-on, Radien & Sichtbarkeit (admin only)."""

    gps_addon_aktiv: bool
    gps_modus: GpsModus = "optional"
    gps_default_radius_green_m: int = Field(100, ge=10, le=50000)
    gps_default_radius_yellow_m: int = Field(300, ge=20, le=50000)
    gps_max_accuracy_m: int = Field(150, ge=20, le=5000)
    gps_retention_days: int = Field(90, ge=7, le=3650)
    gps_sichtbar_admin: bool = True
    gps_sichtbar_zentral_hr: bool = True
    gps_sichtbar_abteilungsleiter: bool = True
    gps_sichtbar_mitarbeiter_eigene: bool = True

    @model_validator(mode="after")
    def _radii_valid(self) -> "GpsSettingsPutRequest":
        if self.gps_default_radius_yellow_m <= self.gps_default_radius_green_m:
            raise ValueError("gps_default_radius_yellow_m muss groesser als gps_default_radius_green_m sein")
        return self


class GpsSettingsResponse(GpsSettingsPutRequest):
    """Gespeicherte Mandanten-GPS-Konfiguration."""

    updated_at: Optional[datetime] = None


class GpsPolicyResponse(BaseModel):
    """Leichtgewichtiger Stempel-Vertrag fuer Mitarbeiter & Backoffice."""

    gps_addon_aktiv: bool
    gps_modus: GpsModus
    effective_enabled: bool
    default_radius_green_m: int
    default_radius_yellow_m: int
    max_accuracy_m: int
    can_view_own_map: bool
    can_view_team_map: bool


class AuftragStandortBase(BaseModel):
    """Eingabefelder fuer einen Auftrags-Standort (OSM-Pin + Geofence-Radien)."""

    name: str = Field(..., min_length=1, max_length=120)
    adresse: Optional[str] = Field(None, max_length=500)
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    radius_green_m: Optional[int] = Field(None, ge=10, le=50000)
    radius_yellow_m: Optional[int] = Field(None, ge=20, le=50000)
    is_primary: bool = False

    @field_validator("name", "adresse")
    @classmethod
    def _clean_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_text(v)

    @model_validator(mode="after")
    def _radii_order(self) -> "AuftragStandortBase":
        if (
            self.radius_green_m is not None
            and self.radius_yellow_m is not None
            and self.radius_yellow_m <= self.radius_green_m
        ):
            raise ValueError("radius_yellow_m muss groesser als radius_green_m sein")
        return self


class AuftragStandortCreateRequest(AuftragStandortBase):
    """Neuen Standort-Pin am Auftrag anlegen."""


class AuftragStandortUpdateRequest(BaseModel):
    """Teil-Update eines Auftrags-Standorts."""

    name: Optional[str] = Field(None, min_length=1, max_length=120)
    adresse: Optional[str] = Field(None, max_length=500)
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lng: Optional[float] = Field(None, ge=-180, le=180)
    radius_green_m: Optional[int] = Field(None, ge=10, le=50000)
    radius_yellow_m: Optional[int] = Field(None, ge=20, le=50000)
    is_primary: Optional[bool] = None
    clear_radii: bool = False

    @field_validator("name", "adresse")
    @classmethod
    def _clean_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_text(v)

    @model_validator(mode="after")
    def _radii_order(self) -> "AuftragStandortUpdateRequest":
        if (
            self.radius_green_m is not None
            and self.radius_yellow_m is not None
            and self.radius_yellow_m <= self.radius_green_m
        ):
            raise ValueError("radius_yellow_m muss groesser als radius_green_m sein")
        return self


class AuftragStandortResponse(BaseModel):
    """Gespeicherter Standort-Pin eines Auftrags."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    auftrag_id: UUID
    name: str
    adresse: Optional[str] = None
    lat: float
    lng: float
    radius_green_m: Optional[int] = None
    radius_yellow_m: Optional[int] = None
    is_primary: bool
    is_active: bool
    created_at: datetime


class GeocodeResultItem(BaseModel):
    """Treffer aus der OpenStreetMap-Nominatim-Adresssuche."""

    display_name: str
    lat: float
    lng: float
    osm_type: Optional[str] = None
    osm_id: Optional[str] = None


class GeocodeSearchResponse(BaseModel):
    """Antwort der OpenStreetMap-Adresssuche inkl. Erreichbarkeitshinweis."""

    results: List[GeocodeResultItem] = []
    service_reachable: bool = True
    message: Optional[str] = None


class GpsSchichtStandortItem(BaseModel):
    """Standort-Pin inkl. effektiver Zonen-Radien fuer die Schichtkarte."""

    id: UUID
    auftrag_id: UUID
    auftrag_name: str
    name: str
    adresse: Optional[str] = None
    lat: float
    lng: float
    effective_radius_green_m: int
    effective_radius_yellow_m: int
    is_primary: bool


class GpsWegpunktItem(BaseModel):
    """Chronologischer Wegpunkt einer Schicht (Anstempeln, Umstempeln, Abstempeln)."""

    id: str
    quelle: Literal["zeiteintrag", "zeitbuchung_start", "zeitbuchung_ende"]
    ereignis_typ: str
    timestamp: datetime
    auftrag_id: Optional[UUID] = None
    auftrag_name: Optional[str] = None
    notiz: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    gps_accuracy_m: Optional[float] = None
    gps_status: Optional[str] = None
    gps_source_hint: Optional[str] = None
    gps_platform: Optional[str] = None
    gps_zone_status: Optional[str] = None
    distance_to_target_m: Optional[float] = None
    matched_standort_id: Optional[UUID] = None
    matched_standort_name: Optional[str] = None
    segment_distance_from_prev_m: Optional[float] = None
    fused_warning: bool = False
    gps_redacted: bool = False
    event_timezone: Optional[str] = None


class GpsSchichtAuswertungResponse(BaseModel):
    """Schicht-Wegpunkt- & Routen-Auswertung (unter Department-RBAC & Sichtbarkeit)."""

    user_id: UUID
    user_name: str
    abteilung: Optional[str] = None
    von: datetime
    bis: datetime
    gps_addon_aktiv: bool
    gps_modus: GpsModus
    gps_sichtbar: bool
    gps_redacted: bool
    max_accuracy_m: int
    default_radius_green_m: int
    default_radius_yellow_m: int
    wegpunkte: List[GpsWegpunktItem] = []
    standorte: List[GpsSchichtStandortItem] = []
    total_route_distance_m: float = 0.0
    fused_warning_count: int = 0
    zone_summary: dict[str, int] = {}
