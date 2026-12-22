"""
TimeStamps Backend - Auth Schemas (self-hosted login)

Request/Response models for the /auth router (email+password login,
refresh rotation, logout, password management). Kept separate from
schemas.py (file-size governance).
"""
from datetime import datetime
from typing import Annotated, Any, Dict, List, Optional
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field

from app.core.passwort_regel import PASSWORD_MAX_LENGTH, MIN_PASSWORD_LENGTH, passwort_regel

GueltigesPasswort = Annotated[
    str,
    Field(min_length=MIN_PASSWORD_LENGTH, max_length=PASSWORD_MAX_LENGTH),
    AfterValidator(passwort_regel),
]


class LoginRequest(BaseModel):
    """Email+password login. tenant_slug disambiguates emails that
    exist in more than one tenant (email is only unique per tenant).

    email is a plain str (NOT EmailStr): the seeded demo admin uses
    admin@demo.local, which email-validator rejects as special-use
    domain — the DB lookup decides validity either way."""

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1)
    tenant_slug: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class LogoutResponse(BaseModel):
    message: str


class AuthUserResponse(BaseModel):
    id: UUID
    email: str
    vorname: Optional[str] = None
    nachname: Optional[str] = None
    rolle: Optional[str] = None
    tenant_id: UUID
    kolonne_id: Optional[UUID] = None
    # TimeStamps v2 (MS 1): Stempel-Zugang ist entkoppelt von der Rolle —
    # FALSE blendet "Meine Zeit" aus (strict check im Frontend).
    erfasst_eigene_zeit: bool = False
    erfassungsmodus: str = "kommen_gehen"
    kolonnen: List[UUID] = []
    preferred_locale: str = "de"
    effektive_berechtigungen: Optional[Dict[str, Any]] = None


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: AuthUserResponse


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=1)
    new_password: GueltigesPasswort


class AdminResetPasswordRequest(BaseModel):
    user_id: UUID
    new_password: GueltigesPasswort


class PasswordResetRequest(BaseModel):
    """Self-service reset request (S7). Same conventions as LoginRequest:
    plain str email (demo .local addresses must pass), tenant_slug
    disambiguates emails that exist in more than one tenant."""

    email: str = Field(min_length=3, max_length=255)
    tenant_slug: Optional[str] = None


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=1, max_length=4096)
    new_password: GueltigesPasswort


class PasswordResetResponse(BaseModel):
    message: str


class DemoStatusResponse(BaseModel):
    demo_mode: bool
    reset_interval: str = "stündlich"
    shared_tenant_slug: Optional[str] = None
    shared_tenant_name: Optional[str] = None
    sandbox_active: bool = False
    sandbox_slug: Optional[str] = None
    sandbox_expires_at: Optional[datetime] = None
    sandbox_ttl_sec: Optional[int] = None
    privacy_notice: str = (
        "Ihre private Test-Sandbox zur Visualisierung — bitte keine echten "
        "personenbezogenen Daten eingeben; automatische Löschung nach 60 Min."
    )


class DemoSandboxStartRequest(BaseModel):
    rolle: Optional[str] = Field(
        default=None,
        pattern=r"^(admin|kolonnenführer|kolonnenfuehrer|kolonnenfuehrer_multi|mitarbeiter|mitarbeiter_auftrag|"
        r"disponent|projektleiter|sachbearbeiter_lohn|pruefer_readonly)$",
    )


class DemoSandboxResponse(BaseModel):
    demo_mode: bool = True
    sandbox_active: bool = True
    sandbox_id: UUID
    sandbox_slug: str
    sandbox_name: Optional[str] = None
    sandbox_expires_at: datetime
    sandbox_ttl_sec: int = 3600
    clone_duration_ms: float = 0.0
    privacy_notice: str
    tokens: Optional[TokenPairResponse] = None


class DemoLoginRequest(BaseModel):
    rolle: str = Field(
        pattern=r"^(admin|kolonnenführer|kolonnenfuehrer|kolonnenfuehrer_multi|mitarbeiter|mitarbeiter_auftrag|"
        r"disponent|projektleiter|sachbearbeiter_lohn|pruefer_readonly)$"
    )
    sandbox: Optional[bool] = None
