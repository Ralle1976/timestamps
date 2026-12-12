"""TimeStamps Backend - MFA (TOTP) Schemas.

Requests/Responses fuer /api/v1/auth/mfa/*: Setup (Secret + otpauth-URI),
Bestaetigung (Recovery-Codes EINMALIG), Login-Verifikation und Status.
"""
from typing import List, Optional, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.auth_schemas import AuthUserResponse

ChallengeTyp = Literal["setup_required", "totp", "passkey"]
MfaMethode = Literal["totp", "passkey"]


class MfaLoginChallengeResponse(BaseModel):
    """Antwort des /login, wenn Pflicht-2FA greift (KEINE Tokens!)."""
    mfa_required: ChallengeTyp
    mfa_token: str = Field(description="Kurzlebiger mfa-Token (5 min)")
    verfuegbare_methoden: List[MfaMethode] = Field(default_factory=list)


class MfaVerifyLoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: AuthUserResponse


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MfaVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class MfaVerifyResponse(BaseModel):
    message: str
    recovery_codes: List[str]


class MfaVerifyLoginRequest(BaseModel):
    mfa_token: str = Field(min_length=20)
    code: str = Field(min_length=6, max_length=8)


class MfaRecoveryLoginRequest(BaseModel):
    mfa_token: str = Field(min_length=20)
    recovery_code: str = Field(min_length=8, max_length=12)


class MfaStatusResponse(BaseModel):
    pflicht: bool
    enabled: bool
    pflicht_rollen: List[str]
    has_passkey: bool = False
    passkey_anzahl: int = 0


class MfaPolicyResponse(BaseModel):
    mfa_pflicht_aktiv: bool
    mfa_pflicht_alle_rollen: bool
    mfa_pflicht_rollen: Optional[List[str]] = None
