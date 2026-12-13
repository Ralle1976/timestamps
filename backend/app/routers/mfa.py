"""TimeStamps Backend - MFA (TOTP) Router (MS 7).

Pflicht-2FA: Setup/Bestaetigung (auch im Forced-Setup-Flow mit dem
kurzlebigen mfa-Token), Login-Verifikation, Recovery-Codes und Status.
Der Admin-Reset laeuft ueber den generischen Vier-Augen-Endpunkt
(aktion=mfa_reset) - keine eigene privilegierte Route noetig.
"""
import structlog
from datetime import timedelta
from typing import Optional
from uuid import UUID

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, TokenPayload
from app.core.limiter import limiter
from app.core.public_paths import PUBLIC_TAG
from app.core.rate_limits import RATE_LIMITS
from app.core.security import create_access_token, verify_token
from app.db.database import get_db
from app.models.auth_schemas import AuthUserResponse, TokenPairResponse
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant, TenantSettings
from app.schemas.mfa import (
    MfaLoginChallengeResponse,
    MfaRecoveryLoginRequest,
    MfaSetupResponse,
    MfaStatusResponse,
    MfaVerifyLoginRequest,
    MfaVerifyLoginResponse,
    MfaVerifyRequest,
    MfaVerifyResponse,
)
from app.services import auth_service, mfa_service, passkey_service

logger = structlog.get_logger()

router = APIRouter(prefix="/auth/mfa", tags=["MFA"])

bearer = HTTPBearer(auto_error=False)

MFA_TOKEN_MINUTEN = 5


def _user_response(m: Mitarbeiter) -> AuthUserResponse:
    """Kopiertes _user_response-Muster aus routers/auth.py (kolonnen-Liste)."""
    kolonnen: list = []
    if m.kolonne_id:
        kolonnen.append(m.kolonne_id)
    for mitgliedschaft in m.__dict__.get("kolonne_mitgliedschaften") or []:
        if mitgliedschaft.kolonne_id not in kolonnen:
            kolonnen.append(mitgliedschaft.kolonne_id)
    return AuthUserResponse(
        id=m.id,
        email=m.email,
        vorname=m.vorname,
        nachname=m.nachname,
        rolle=m.rolle,
        tenant_id=m.tenant_id,
        kolonne_id=m.kolonne_id,
        erfasst_eigene_zeit=bool(m.erfasst_eigene_zeit),
        kolonnen=kolonnen,
        preferred_locale=getattr(m, "preferred_locale", "de") or "de",
    )


def _token_pair_antwort(mitarbeiter, tokens) -> MfaVerifyLoginResponse:
    return MfaVerifyLoginResponse(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token_type=tokens.get("token_type", "bearer"),
        user=_user_response(mitarbeiter),
    )


def mfa_token_stellen(mitarbeiter: Mitarbeiter) -> str:
    """5-Minuten-JWT (type=mfa) nach erfolgreichem Passwort-Check."""
    return create_access_token(
        data={
            "sub": str(mitarbeiter.id),
            "tenant_id": str(mitarbeiter.tenant_id),
            "type": "mfa",
        },
        expires_delta=timedelta(minutes=MFA_TOKEN_MINUTEN),
    )


async def login_herausforderung(
    db: AsyncSession, mitarbeiter: Mitarbeiter
) -> Optional[MfaLoginChallengeResponse]:
    """Login-Gate: None = keine Pflicht-2FA (normaler Token-Pair-Flow)."""
    einstellungen = await _settings_laden(db, mitarbeiter.tenant_id)
    if not mfa_service.mfa_erforderlich(mitarbeiter.rolle, einstellungen):
        return None
    zeile = await mfa_service.lade_totp(db, mitarbeiter.id)
    totp_aktiv = zeile is not None and zeile.enabled
    passkey_anzahl = await passkey_service.zaehle_fuer_mitarbeiter(db, mitarbeiter.id)

    methoden: list = []
    if passkey_anzahl > 0:
        methoden.append("passkey")
    if totp_aktiv:
        methoden.append("totp")

    if totp_aktiv:
        challenge = "totp"
    elif passkey_anzahl > 0:
        challenge = "passkey"
    else:
        challenge = "setup_required"

    return MfaLoginChallengeResponse(
        mfa_required=challenge,
        mfa_token=mfa_token_stellen(mitarbeiter),
        verfuegbare_methoden=methoden,
    )


async def _settings_laden(db: AsyncSession, tenant_id: UUID) -> TenantSettings:
    """Mandanten-Einstellungen; 500 wenn fehlend (Seed-/Migrationsfehler)."""
    erg = await db.execute(
        select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
    )
    einstellungen = erg.scalar_one_or_none()
    if einstellungen is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "tenant settings missing"
        )
    return einstellungen


async def _mitarbeiter_von_token(
    db: AsyncSession,
    credentials: Optional[HTTPAuthorizationCredentials],
    akzeptiere_mfa_token: bool,
) -> Mitarbeiter:
    """Access-Token ODER mfa-Token (Forced-Setup-Flow); sonst 401."""
    if credentials is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = verify_token(credentials.credentials, expected_type="access")
    if payload is None and akzeptiere_mfa_token:
        payload = verify_token(credentials.credentials, expected_type="mfa")
    if payload is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        sub_id = UUID(str(payload.get("sub")))
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token subject")
    mitarbeiter = await auth_service.load_by_sub(db, sub_id)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown or inactive account")
    return mitarbeiter


@router.post("/setup", response_model=MfaSetupResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def mfa_setup(
    request: Request,
    db: AsyncSession = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
):
    """Secret + otpauth-URI. Access-Token (freiwilliges Setup) oder
    mfa-Token (Forced-Setup an der Anmeldung). Aktives TOTP -> 409."""
    mitarbeiter = await _mitarbeiter_von_token(db, credentials, akzeptiere_mfa_token=True)
    tenant_name = await db.scalar(
        select(Tenant.name).where(Tenant.id == mitarbeiter.tenant_id)
    ) or "TimeStamps"
    try:
        secret, uri = await mfa_service.setup_starten(
            db, mitarbeiter.id, mitarbeiter.tenant_id, mitarbeiter.email, tenant_name
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    await db.commit()
    return MfaSetupResponse(secret=secret, otpauth_uri=uri)


@router.post("/verify", response_model=MfaVerifyResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def mfa_verify(
    request: Request,
    data: MfaVerifyRequest,
    db: AsyncSession = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
):
    """Ersten gueltigen Code einreichen: aktiviert TOTP, liefert die
    Recovery-Codes EINMALIG im Klartext."""
    mitarbeiter = await _mitarbeiter_von_token(db, credentials, akzeptiere_mfa_token=True)
    try:
        codes = await mfa_service.bestaetigen(db, mitarbeiter.id, data.code)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
    await db.commit()
    return MfaVerifyResponse(message="MFA aktiviert", recovery_codes=codes)


@router.post("/verify-login", response_model=MfaVerifyLoginResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def mfa_verify_login(
    request: Request,
    data: MfaVerifyLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """2FA-Schritt nach dem Login: mfa-Token + TOTP-Code -> Token-Pair."""
    payload = verify_token(data.mfa_token, expected_type="mfa")
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "mfa token invalid or expired")
    try:
        sub_id = UUID(str(payload.get("sub")))
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token subject")
    mitarbeiter = await auth_service.load_by_sub(db, sub_id)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown account")
    if not await mfa_service.verify_login(db, mitarbeiter.id, data.code):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Code ungueltig")
    await db.commit()  # Replay-Step persistieren (letzte genutzte TOTP-Epoche)
    tokens = auth_service.build_token_pair(mitarbeiter)
    return _token_pair_antwort(mitarbeiter, tokens)


@router.post("/recovery-login", response_model=MfaVerifyLoginResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def mfa_recovery_login(
    request: Request,
    data: MfaRecoveryLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """2FA-Schritt mit einmaligem Recovery-Code statt TOTP."""
    payload = verify_token(data.mfa_token, expected_type="mfa")
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "mfa token invalid or expired")
    try:
        sub_id = UUID(str(payload.get("sub")))
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token subject")
    mitarbeiter = await auth_service.load_by_sub(db, sub_id)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown account")
    if not await mfa_service.recovery_verbrauchen(db, mitarbeiter.id, data.recovery_code):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Recovery-Code ungueltig")
    await db.commit()  # Einmal-Code-Verbrauch persistieren (Replay-Schutz)
    tokens = auth_service.build_token_pair(mitarbeiter)
    return _token_pair_antwort(mitarbeiter, tokens)


@router.get("/status", response_model=MfaStatusResponse)
async def mfa_status(
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Status fuer die Einstellungs-/Sicherheits-Seite: Pflicht? aktiv?"""
    mitarbeiter = current_user.mitarbeiter
    einstellungen = await _settings_laden(db, mitarbeiter.tenant_id)
    zeile = await mfa_service.lade_totp(db, mitarbeiter.id)
    passkey_anzahl = await passkey_service.zaehle_fuer_mitarbeiter(db, mitarbeiter.id)
    return MfaStatusResponse(
        pflicht=mfa_service.mfa_erforderlich(mitarbeiter.rolle, einstellungen),
        enabled=zeile is not None and zeile.enabled,
        pflicht_rollen=list(mfa_service.pflicht_rollen(einstellungen)),
        has_passkey=passkey_anzahl > 0,
        passkey_anzahl=passkey_anzahl,
    )
