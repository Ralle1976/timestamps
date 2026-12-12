"""TimeStamps Backend - WebAuthn / Passkeys Router (Smartphone Biometrie).

Unterstuetzt drei Flows:
1. Registrierung & Verwaltung durch den Nutzer (Access-Token oder Forced-Setup mfa_token)
2. 2FA-Verifikation mit Passkey/Face ID waehrend des Passwort-Logins (mfa_token)
3. Passwortloser Passkey-Login direkt mit Face ID / Fingerabdruck (unter Beachtung
   der Admin-Portal-Trennung ADMIN_LOGIN_SEPARATE).
"""
from datetime import datetime
from typing import List, Literal, Optional, Tuple
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_user
from app.core.config import settings
from app.core.limiter import limiter
from app.core.public_paths import PUBLIC_TAG
from app.core.rate_limits import RATE_LIMITS
from app.core.security import verify_token
from app.db.database import get_db
from app.models.auth_schemas import TokenPairResponse
from app.routers import mfa as mfa_router
from app.services import auth_service, passkey_service
from app.services.webauthn_crypto import WebAuthnError

router = APIRouter(prefix="/auth/passkeys", tags=["Passkeys (WebAuthn)"])
bearer = HTTPBearer(auto_error=False)


class PasskeyItem(BaseModel):
    id: UUID
    geraete_name: str
    transports: Optional[List[str]] = None
    created_at: datetime
    letzte_nutzung: Optional[datetime] = None


class PasskeyRegisterOptionsRequest(BaseModel):
    geraete_name: Optional[str] = Field(default=None, max_length=80)


class PasskeyRegisterOptionsResponse(BaseModel):
    options: dict
    challenge_token: str


class PasskeyRegisterVerifyRequest(BaseModel):
    challenge_token: str = Field(..., min_length=20)
    raw_id: str = Field(..., min_length=8)
    client_data_json: str = Field(..., min_length=8)
    attestation_object: str = Field(..., min_length=8)
    transports: Optional[List[str]] = None
    geraete_name: Optional[str] = Field(default="Smartphone / Gerät", max_length=80)


class PasskeyMfaOptionsRequest(BaseModel):
    mfa_token: str = Field(..., min_length=20)


class PasskeyLoginOptionsRequest(BaseModel):
    email: Optional[str] = Field(default=None, max_length=255)
    tenant_slug: Optional[str] = Field(default=None, max_length=100)
    portal: Literal["employee", "admin"] = "employee"


class PasskeyAuthOptionsResponse(BaseModel):
    options: dict
    challenge_token: str


class PasskeyAssertionBody(BaseModel):
    challenge_token: str = Field(..., min_length=20)
    raw_id: str = Field(..., min_length=8)
    client_data_json: str = Field(..., min_length=8)
    authenticator_data: str = Field(..., min_length=8)
    signature: str = Field(..., min_length=8)


class PasskeyMfaVerifyRequest(PasskeyAssertionBody):
    mfa_token: str = Field(..., min_length=20)


class PasskeyLoginVerifyRequest(PasskeyAssertionBody):
    portal: Literal["employee", "admin"] = "employee"


def _validate_origin_and_host(request: Request) -> Tuple[Optional[str], Optional[str]]:
    """Reject spoofed Origin/Host headers before deriving WebAuthn RP-ID/origins."""
    configured = [settings.FRONTEND_URL, *settings.BACKEND_CORS_ORIGINS]
    allowed_origins = {o.rstrip("/").lower() for o in configured if o}
    frontend_host = (urlparse(settings.FRONTEND_URL).hostname or "").lower()
    trusted_hosts = {
        (urlparse(o).hostname or "").lower()
        for o in configured
        if o and urlparse(o).hostname
    }
    trusted_hosts.update({"localhost", "127.0.0.1"})
    if settings.ENVIRONMENT != "production":
        trusted_hosts.add("testserver")

    raw_origin = request.headers.get("Origin")
    if raw_origin:
        parsed = urlparse(raw_origin)
        req_host = (parsed.hostname or "").lower()
        req_norm = f"{parsed.scheme}://{parsed.netloc}".rstrip("/").lower()
        is_local = req_host in ("localhost", "127.0.0.1")
        is_subdomain = bool(
            frontend_host
            and (req_host == frontend_host or req_host.endswith(f".{frontend_host}"))
        )
        if not (
            req_norm in allowed_origins
            or is_local
            or (parsed.scheme == "https" and is_subdomain)
        ):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Untrusted Origin header")

    raw_host = request.headers.get("Host")
    if raw_host:
        host_only = raw_host.split(":")[0].strip().lower()
        is_subdomain = bool(
            frontend_host
            and (host_only == frontend_host or host_only.endswith(f".{frontend_host}"))
        )
        if not (host_only in trusted_hosts or is_subdomain):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Untrusted Host header")

    return raw_origin, raw_host


@router.get("", response_model=List[PasskeyItem])
@limiter.limit(RATE_LIMITS["history"])
async def passkeys_auflisten(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Eigene registrierte Smartphones/Passkeys auflisten (nur Metadaten)."""
    rows = await passkey_service.liste_fuer_mitarbeiter(db, current_user.user_id)
    return [
        PasskeyItem(
            id=r.id,
            geraete_name=r.geraete_name,
            transports=r.transports,
            created_at=r.created_at,
            letzte_nutzung=r.letzte_nutzung,
        )
        for r in rows
    ]


@router.delete("/{passkey_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def passkey_entfernen(
    request: Request,
    passkey_id: UUID,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Eigenen Passkey entfernen (mit Audit-Eintrag)."""
    entfernt = await passkey_service.loesche_passkey(
        db, passkey_id=passkey_id, mitarbeiter=current_user.mitarbeiter
    )
    if not entfernt:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Passkey nicht gefunden.")
    await db.commit()


@router.post("/register/options", response_model=PasskeyRegisterOptionsResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["update"])
async def passkey_register_options(
    request: Request,
    db: AsyncSession = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
):
    """WebAuthn-Registrierungs-Challenge erzeugen (Access-Token oder mfa-Token)."""
    mitarbeiter = await mfa_router._mitarbeiter_von_token(
        db, credentials, akzeptiere_mfa_token=True
    )
    origin, host = _validate_origin_and_host(request)
    rp_id, origins = passkey_service.resolve_rp_and_origins(origin, host)
    options, challenge_token = await passkey_service.registrierung_starten(
        db, mitarbeiter=mitarbeiter, rp_id=rp_id, origins=origins
    )
    return PasskeyRegisterOptionsResponse(options=options, challenge_token=challenge_token)


@router.post("/register/verify", response_model=PasskeyItem, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["update"])
async def passkey_register_verify(
    request: Request,
    data: PasskeyRegisterVerifyRequest,
    db: AsyncSession = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
):
    """Registrierungs-Signatur pruefen und Public Key speichern."""
    mitarbeiter = await mfa_router._mitarbeiter_von_token(
        db, credentials, akzeptiere_mfa_token=True
    )
    try:
        row = await passkey_service.registrierung_abschliessen(
            db,
            mitarbeiter=mitarbeiter,
            challenge_token=data.challenge_token,
            raw_id=data.raw_id,
            client_data_json=data.client_data_json,
            attestation_object=data.attestation_object,
            transports=data.transports,
            geraete_name=data.geraete_name or "Smartphone / Gerät",
        )
        await db.commit()
    except WebAuthnError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return PasskeyItem(
        id=row.id,
        geraete_name=row.geraete_name,
        transports=row.transports,
        created_at=row.created_at,
        letzte_nutzung=row.letzte_nutzung,
    )


@router.post("/mfa/options", response_model=PasskeyAuthOptionsResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def passkey_mfa_options(
    request: Request,
    data: PasskeyMfaOptionsRequest,
    db: AsyncSession = Depends(get_db),
):
    """2FA-Challenge fuer Passkey nach erfolgreichem Passwort-Check."""
    payload = verify_token(data.mfa_token, expected_type="mfa")
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="mfa token invalid or expired")
    try:
        sub_id = UUID(str(payload.get("sub")))
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")
    mitarbeiter = await auth_service.load_by_sub(db, sub_id)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Unknown account")

    passkeys = await passkey_service.liste_fuer_mitarbeiter(db, mitarbeiter.id)
    if not passkeys:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Kein Passkey hinterlegt.")

    origin, host = _validate_origin_and_host(request)
    rp_id, origins = passkey_service.resolve_rp_and_origins(origin, host)
    options, challenge_token = await passkey_service.authentifizierung_starten(
        db,
        purpose="mfa",
        rp_id=rp_id,
        origins=origins,
        mitarbeiter_id=mitarbeiter.id,
        allowed_ids=passkeys,
    )
    return PasskeyAuthOptionsResponse(options=options, challenge_token=challenge_token)


@router.post("/mfa/verify", response_model=TokenPairResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def passkey_mfa_verify(
    request: Request,
    data: PasskeyMfaVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    """2FA-Schritt mit Passkey/Face ID abschliessen -> Token-Pair."""
    payload = verify_token(data.mfa_token, expected_type="mfa")
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="mfa token invalid or expired")
    try:
        mitarbeiter = await passkey_service.authentifizierung_abschliessen(
            db,
            challenge_token=data.challenge_token,
            raw_id=data.raw_id,
            client_data_json=data.client_data_json,
            authenticator_data=data.authenticator_data,
            signature=data.signature,
            expected_purpose="mfa",
        )
        if str(mitarbeiter.id) != str(payload.get("sub")):
            raise WebAuthnError("Passkey passt nicht zum Anmeldevorgang.")
        await db.commit()
    except WebAuthnError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=mfa_router._user_response(mitarbeiter))


@router.post("/login/options", response_model=PasskeyAuthOptionsResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def passkey_login_options(
    request: Request,
    data: PasskeyLoginOptionsRequest,
    db: AsyncSession = Depends(get_db),
):
    """Challenge fuer direkten Passkey-Login (mit optionaler E-Mail oder Discoverable Passkey)."""
    origin, host = _validate_origin_and_host(request)
    rp_id, origins = passkey_service.resolve_rp_and_origins(origin, host)
    allowed = None
    mid = None
    if data.email:
        liste = await auth_service.find_by_email(db, data.email, tenant_slug=data.tenant_slug)
        if len(liste) == 1:
            mid = liste[0].id
            allowed = await passkey_service.liste_fuer_mitarbeiter(db, mid)
    options, challenge_token = await passkey_service.authentifizierung_starten(
        db,
        purpose="login",
        rp_id=rp_id,
        origins=origins,
        mitarbeiter_id=mid,
        allowed_ids=allowed,
    )
    return PasskeyAuthOptionsResponse(options=options, challenge_token=challenge_token)


@router.post("/login/verify", response_model=TokenPairResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def passkey_login_verify(
    request: Request,
    data: PasskeyLoginVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    """Direkter Passkey-Login (Face ID / Fingerabdruck), respektiert Admin-Portal-Trennung."""
    try:
        mitarbeiter = await passkey_service.authentifizierung_abschliessen(
            db,
            challenge_token=data.challenge_token,
            raw_id=data.raw_id,
            client_data_json=data.client_data_json,
            authenticator_data=data.authenticator_data,
            signature=data.signature,
            expected_purpose="login",
        )
    except WebAuthnError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    if data.portal == "admin" and mitarbeiter.rolle != "admin":
        await db.rollback()
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Dieser Zugang ist ausschließlich für Administratoren reserviert.",
                "code": "admin_role_required",
            },
        )
    if data.portal == "employee" and settings.ADMIN_LOGIN_SEPARATE and mitarbeiter.rolle == "admin":
        await db.rollback()
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Administratoren melden sich ausschließlich über das separate Admin-Portal an.",
                "code": "admin_portal_required",
                "admin_login_path": settings.ADMIN_LOGIN_PATH,
            },
        )

    await db.commit()
    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=mfa_router._user_response(mitarbeiter))
