"""
TimeStamps Backend - Settings (admin): mail delivery + minimum wage
Pydantic schemas for /api/v1/settings
"""
from decimal import Decimal
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator, model_validator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import settings
from app.services.zeitserver_service import (
    DEFAULT_ZEITQUELLE_MODUS,
    DEFAULT_ZEITSERVER_HOSTS,
    parse_zeitserver_hosts,
    validate_zeitserver_hosts,
)


class SmtpSecurity(str, Enum):
    """How the connection to the mail server is encrypted."""

    STARTTLS = "starttls"
    SSL = "ssl"
    NONE = "none"


class MailSettingsPutRequest(BaseModel):
    """The tenant's mail server. smtp_password: None/absent keeps the stored
    password (for the same account only, see the service), "" clears it."""

    # host and container names only: no spaces, no control characters (they
    # would end up in the SMTP dialogue or in a log line)
    smtp_host: str = Field(min_length=1, max_length=255, pattern=r"^[A-Za-z0-9._-]+$")
    smtp_port: int = Field(ge=1, le=65535)
    # empty = the mail server does not ask for a login
    smtp_user: str = Field(default="", max_length=255)
    # SecretStr keeps the value out of repr and logs. The length is checked
    # in the service: a schema constraint would report a too long input back
    # to the caller in plain text.
    smtp_password: Optional[SecretStr] = None
    smtp_from: EmailStr
    smtp_security: SmtpSecurity = SmtpSecurity.STARTTLS

    @field_validator("smtp_user")
    @classmethod
    def _keine_steuerzeichen(cls, value: str) -> str:
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("smtp_user darf keine Steuerzeichen enthalten")
        return value

    @model_validator(mode="after")
    def _unverschluesselt_nur_intern(self):
        # without the flag "none" would be a login in plain text over the
        # internet: password and reset links would be readable on the way
        if self.smtp_security is SmtpSecurity.NONE and not settings.SMTP_ALLOW_PRIVATE_HOSTS:
            raise ValueError("Unverschlüsselter Versand ist nur für interne Mailserver möglich")
        return self


class MailSettingsResponse(BaseModel):
    """The stored state. The password is never returned, only whether one
    exists and is readable."""

    quelle: str = Field(description="'mandant' = settings stored, 'server' = server defaults")
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_from: Optional[str] = None
    smtp_security: Optional[SmtpSecurity] = None
    passwort_gesetzt: bool = False
    updated_at: Optional[str] = None
    unverschluesselt_erlaubt: bool = Field(
        default=False, description="whether the server accepts unencrypted delivery"
    )


class MailTestRequest(MailSettingsPutRequest):
    """Test delivery with the current form values."""


class MailTestResponse(BaseModel):
    message: str


class MindestlohnPutRequest(BaseModel):
    """None = use the server default (DEFAULT_MINDESTLOHN_EUR)."""

    mindestlohn_eur: Optional[Decimal] = Field(
        default=None, ge=Decimal("1.00"), le=Decimal("100.00"), decimal_places=2
    )


class MindestlohnResponse(BaseModel):
    mindestlohn_eur: Optional[str] = None
    wirksam_eur: str
    quelle: str = Field(description="'mandant' or 'server'")


def mindestlohn_response(gespeichert: Optional[Decimal]) -> MindestlohnResponse:
    """Response from the stored value; effective is stored or default."""
    if gespeichert is None:
        return MindestlohnResponse(
            mindestlohn_eur=None,
            wirksam_eur=f"{settings.DEFAULT_MINDESTLOHN_EUR:.2f}",
            quelle="server",
        )
    return MindestlohnResponse(
        mindestlohn_eur=f"{gespeichert:.2f}",
        wirksam_eur=f"{gespeichert:.2f}",
        quelle="mandant",
    )


class MfaPolicyPutRequest(BaseModel):
    """2FA-Pflicht des Mandanten; rollen=None = Server-Default-Set."""

    mfa_pflicht_aktiv: bool = True
    mfa_pflicht_alle_rollen: bool = False
    mfa_pflicht_rollen: Optional[List[str]] = Field(
        default=None,
        description="Gueltige Rollenwerte oder None (=Server-Default-Set)",
    )


class MfaPolicyResponse(BaseModel):
    mfa_pflicht_aktiv: bool
    mfa_pflicht_alle_rollen: bool
    mfa_pflicht_rollen: List[str]


class ThemePreset(str, Enum):
    """Vordefinierte UI-Theme-Presets für Mandanten."""

    BAU_ORANGE = "bau_orange"
    INDUSTRIE_BLAU = "industrie_blau"
    BUERO_SMARAGD = "buero_smaragd"
    OBSIDIAN_GOLD = "obsidian_gold"
    ALPIN_GRAPHIT = "alpin_graphit"


class UiVariant(str, Enum):
    """Strukturelle optische UI-Varianten (Form, Dichte, Kontrast & Oberflaeche)."""

    WERKBANK_KLAR = "werkbank_klar"
    SAAS_MODERN = "saas_modern"
    LEITSTAND_KOMPAKT = "leitstand_kompakt"
    KONTRAST_BARRIEREFREI = "kontrast_barrierefrei"
    BRUSHED_GRAPHITE = "brushed_graphite"


class BrandingPresetInfo(BaseModel):
    """Metadaten und Farbwerte eines vordefinierten Themes."""

    key: ThemePreset
    label: str
    accent_light: str
    accent_dark: str
    canvas_light: str
    canvas_dark: str
    contrast_on_white: float = 0.0


class BrandingVariantInfo(BaseModel):
    """Metadaten einer optischen UI-Stilvariante."""

    key: UiVariant
    label: str
    description: str
    radius_px: int
    density: str


class BrandingSettingsPutRequest(BaseModel):
    """Mandanten-Branding aktualisieren. theme_preset ist Pflichtfeld; ui_variant optional (Default werkbank_klar)."""

    theme_preset: ThemePreset
    brand_accent_hex: Optional[str] = None
    brand_name_override: Optional[str] = Field(default=None, max_length=64)
    ui_variant: UiVariant = UiVariant.WERKBANK_KLAR


class BrandingSettingsResponse(BaseModel):
    """Gespeichertes und effektives Branding inklusive verfuegbarer Presets & optischer Varianten."""

    theme_preset: ThemePreset
    brand_accent_hex: Optional[str] = None
    brand_name_override: Optional[str] = None
    ui_variant: UiVariant = UiVariant.WERKBANK_KLAR
    effective_accent_hex: str
    effective_brand_name: str
    contrast_on_white: float
    presets: List[BrandingPresetInfo]
    variants: List[BrandingVariantInfo] = Field(default_factory=list)


class ArbzgZeitzonePutRequest(BaseModel):
    """ArbZG-Auswertungszeitzone des Mandanten; Pflichtfeld, IANA-validiert.
    Zuruecksetzen auf den Default: 'Europe/Berlin' senden."""

    arbzg_zeitzone: str = Field(min_length=1, max_length=64)

    @field_validator("arbzg_zeitzone")
    @classmethod
    def _gueltige_iana_zeitzone(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("arbzg_zeitzone darf nicht leer sein")
        try:
            ZoneInfo(cleaned)
        except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
            raise ValueError(f"Ungueltige IANA-Zeitzone: {cleaned}") from exc
        return cleaned


class ArbzgZeitzoneResponse(BaseModel):
    arbzg_zeitzone: str


class ClockDriftPolicyPutRequest(BaseModel):
    """Clock-Drift-Schwellen in Sekunden (Geraeteuhr vs. Serverzeit);
    None = Stufe deaktiviert. DB-Constraints spiegeln die Grenzen:
    warn >= 10, block >= 30, warn < block."""

    clock_drift_warn_sec: Optional[int] = Field(default=None, ge=10)
    clock_drift_block_sec: Optional[int] = Field(default=None, ge=30)

    @model_validator(mode="after")
    def _warn_kleiner_block(self):
        if (
            self.clock_drift_warn_sec is not None
            and self.clock_drift_block_sec is not None
            and self.clock_drift_warn_sec >= self.clock_drift_block_sec
        ):
            raise ValueError(
                "clock_drift_warn_sec muss kleiner als clock_drift_block_sec sein"
            )
        return self


class ClockDriftPolicyResponse(BaseModel):
    clock_drift_warn_sec: Optional[int] = None
    clock_drift_block_sec: Optional[int] = None


class ZeitquelleSettingsPutRequest(BaseModel):
    """Konfigurierbare Zeitquelle + oeffentliche NTP-Server des Mandanten."""

    zeitquelle_modus: Literal["system_ntp", "ntp_abgleich"] = DEFAULT_ZEITQUELLE_MODUS
    zeitserver_hosts: Optional[str] = Field(
        default=", ".join(DEFAULT_ZEITSERVER_HOSTS), max_length=255
    )

    @field_validator("zeitserver_hosts")
    @classmethod
    def _validate_hosts(cls, v: Optional[str]) -> str:
        return validate_zeitserver_hosts(v)


class ZeitquelleSettingsResponse(BaseModel):
    zeitquelle_modus: str = DEFAULT_ZEITQUELLE_MODUS
    zeitserver_hosts: str
    hosts_liste: List[str] = Field(default_factory=list)


class ZeitquelleTestRequest(BaseModel):
    zeitserver_hosts: Optional[str] = Field(default=None, max_length=255)

    @field_validator("zeitserver_hosts")
    @classmethod
    def _validate_optional_hosts(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return validate_zeitserver_hosts(v)


class ZeitquelleTestResponse(BaseModel):
    erreichbar: bool
    abgleich_quelle: Optional[str] = None
    drift_ms: Optional[int] = None
    ntp_utc: Optional[str] = None
    server_utc: str
    fehler: Optional[str] = None
    gepruefte_hosts: List[str] = Field(default_factory=lambda: parse_zeitserver_hosts(None))

