"""
TimeStamps Backend - Einstellungen (Admin)
Mailversand (SMTP) und Mindestlohn des Mandanten - /api/v1/settings

The SMTP password only comes in (PUT, test delivery) and never goes out:
the answer merely says whether one is stored. Changes and their audit entry
share one transaction.

Only the tenant's role 'admin' (require_tenant_admin): these settings affect
the whole tenant - kolonnenführer does not get them.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import get_current_tenant_id, require_tenant_admin, TokenPayload
from app.core.config import settings
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.settings_crypto import SecretEncryptionUnavailable
from app.db.database import get_db
from app.models.rollen import MitarbeiterRolle
from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.schemas.settings import (
    ArbzgZeitzonePutRequest,
    ArbzgZeitzoneResponse,
    BrandingSettingsPutRequest,
    BrandingSettingsResponse,
    ClockDriftPolicyPutRequest,
    ClockDriftPolicyResponse,
    MailSettingsPutRequest,
    MailSettingsResponse,
    MailTestResponse,
    MfaPolicyPutRequest,
    MfaPolicyResponse,
    MindestlohnPutRequest,
    MindestlohnResponse,
)
from app.services import mfa_service
from app.services.branding_service import (
    BrandingSettingsInvalid,
    lese_branding,
    setze_branding,
)
from app.services.milog_service import lese_mindestlohn, setze_mindestlohn
from app.schemas.aussendienst import (
    AussendienstSettingsPutRequest,
    AussendienstSettingsResponse,
)
from app.services.aussendienst_presets import (
    lese_aussendienst_settings,
    setze_aussendienst_flag,
    wende_preset_an,
)
from app.services.aussendienst_service import AussendienstError
from app.services.tenant_settings_service import (
    MailSettingsInvalid,
    MailSettingsService,
    MailTestFailed,
    mail_response,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/settings", tags=["Einstellungen"])


def _audit_kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


def _admin_email(current_user: TokenPayload) -> str:
    mitarbeiter = current_user.mitarbeiter
    return mitarbeiter.email if mitarbeiter is not None else current_user.email


@router.get("/mail", response_model=MailSettingsResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def mail_settings_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Stored mail server settings (without the password)."""
    return await MailSettingsService(db).view(tenant_id)


@router.put("/mail", response_model=MailSettingsResponse)
@limiter.limit(RATE_LIMITS["update"])
async def mail_settings_speichern(
    request: Request,
    data: MailSettingsPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Store the mail server (upsert). smtp_password absent = keep the stored
    password, "" = clear it."""
    try:
        row = await MailSettingsService(db).save(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            **_audit_kontext(request),
        )
        response = mail_response(row)
        await db.commit()
    except MailSettingsInvalid as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": exc.message})
    except SecretEncryptionUnavailable:
        # fail closed: a password is never stored in plain text
        await db.rollback()
        logger.error("mail_settings_no_encryption_key", tenant_id=str(tenant_id))
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Der Server kann kein Passwort verschlüsseln (SETTINGS_ENCRYPTION_KEY fehlt). "
                "Bitte an den Betreiber wenden.",
                "grund": "verschluesselung",
            },
        )
    except Exception:
        await db.rollback()
        logger.error(
            "mail_settings_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return response


@router.delete("/mail", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def mail_settings_loeschen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Back to the server defaults."""
    try:
        await MailSettingsService(db).delete(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            **_audit_kontext(request),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "mail_settings_delete_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise


@router.post("/mail/test", response_model=MailTestResponse)
@limiter.limit(RATE_LIMITS["mail_test"])
async def mail_settings_test(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
    data: Optional[MailSettingsPutRequest] = None,
):
    """Test mail to the admin's own address - with the sent values or,
    without a body, with the stored resp. the server mail server."""
    if settings.DEMO_MODE:
        return MailTestResponse(
            message="Demo-Modus: E-Mail-Versand ist deaktiviert (sichere Vorschau, kein SMTP-Versand)."
        )
    try:
        message = await MailSettingsService(db).send_test(
            tenant_id=tenant_id,
            recipient=_admin_email(current_user),
            data=data,
        )
    except MailTestFailed as exc:
        # a missing password is something the admin enters; nothing configured
        # is a server condition; everything else is the mail server's answer
        code = {"passwort": 422, "nicht_konfiguriert": 503}.get(exc.grund, 502)
        raise HTTPException(code, detail={"message": exc.message, "grund": exc.grund})
    return MailTestResponse(message=message)


@router.get("/mindestlohn", response_model=MindestlohnResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def mindestlohn_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """The tenant's threshold and the effective value."""
    return await lese_mindestlohn(db, tenant_id)


@router.put("/mindestlohn", response_model=MindestlohnResponse)
@limiter.limit(RATE_LIMITS["update"])
async def mindestlohn_speichern(
    request: Request,
    data: MindestlohnPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Set the threshold; null = server default."""
    try:
        response = await setze_mindestlohn(
            db,
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            wert=data.mindestlohn_eur,
            **_audit_kontext(request),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "mindestlohn_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return response


# MS 7: 2FA-Pflicht des Mandanten (Policy verwalten, Enforcement am Login).
_ROLLEN_WERTE = frozenset(r.value for r in MitarbeiterRolle)


@router.get("/mfa-policy", response_model=MfaPolicyResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def mfa_policy_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktuelle 2FA-Pflicht des Mandanten."""
    erg = await db.execute(
        select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
    )
    row = erg.scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "tenant settings missing"
        )
    return MfaPolicyResponse(
        mfa_pflicht_aktiv=row.mfa_pflicht_aktiv,
        mfa_pflicht_alle_rollen=row.mfa_pflicht_alle_rollen,
        mfa_pflicht_rollen=list(
            row.mfa_pflicht_rollen or mfa_service.MFA_DEFAULT_ROLLEN
        ),
    )


@router.put("/mfa-policy", response_model=MfaPolicyResponse)
@limiter.limit(RATE_LIMITS["update"])
async def mfa_policy_speichern(
    request: Request,
    data: MfaPolicyPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """2FA-Pflicht setzen: Schalter + Rollenliste (Rollen werden gegen das
    Rollen-Modell validiert); Audit-Eintrag in derselben Transaktion."""
    ungueltig = [
        r for r in (data.mfa_pflicht_rollen or []) if r not in _ROLLEN_WERTE
    ]
    if ungueltig:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": f"Unbekannte Rollen: {', '.join(ungueltig)}"},
        )
    erg = await db.execute(
        select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
    )
    row = erg.scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "tenant settings missing"
        )
    neu = {
        "mfa_pflicht_aktiv": data.mfa_pflicht_aktiv,
        "mfa_pflicht_alle_rollen": data.mfa_pflicht_alle_rollen,
        "mfa_pflicht_rollen": data.mfa_pflicht_rollen,
    }
    row.mfa_pflicht_aktiv = neu["mfa_pflicht_aktiv"]
    row.mfa_pflicht_alle_rollen = neu["mfa_pflicht_alle_rollen"]
    row.mfa_pflicht_rollen = neu["mfa_pflicht_rollen"]
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="mfa_policy_aktualisiert",
        entitaet_typ="tenant_settings",
        entitaet_id=tenant_id,
        neuer_wert=neu,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return MfaPolicyResponse(
        mfa_pflicht_aktiv=row.mfa_pflicht_aktiv,
        mfa_pflicht_alle_rollen=row.mfa_pflicht_alle_rollen,
        mfa_pflicht_rollen=list(
            row.mfa_pflicht_rollen or mfa_service.MFA_DEFAULT_ROLLEN
        ),
    )


@router.get("/aussendienst", response_model=AussendienstSettingsResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def aussendienst_settings_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Modul-Flag + verfuegbare Branchen-Presets."""
    return await lese_aussendienst_settings(db, tenant_id)


@router.put("/aussendienst", response_model=AussendienstSettingsResponse)
@limiter.limit(RATE_LIMITS["update"])
async def aussendienst_settings_speichern(
    request: Request,
    data: AussendienstSettingsPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aussendienst Pro ein-/ausschalten (Default AUS, opt-in)."""
    try:
        response = await setze_aussendienst_flag(
            db,
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktiv=data.aussendienst_pro_aktiv,
            **_audit_kontext(request),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "aussendienst_settings_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return response


@router.post("/aussendienst/preset/{key}", response_model=AussendienstSettingsResponse)
@limiter.limit(RATE_LIMITS["update"])
async def aussendienst_preset_anwenden(
    request: Request,
    key: str,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Branchen-Preset anwenden (setzt das Modul-Flag vor)."""
    try:
        response = await wende_preset_an(
            db,
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            key=key,
            **_audit_kontext(request),
        )
        await db.commit()
    except AussendienstError as exc:
        await db.rollback()
        code = exc.status_code if exc.status_code in (403, 404) else 422
        raise HTTPException(code, detail={"message": exc.message if hasattr(exc, 'message') else exc.meldung})
    except Exception:
        await db.rollback()
        logger.error(
            "aussendienst_preset_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return response


@router.get("/branding", response_model=BrandingSettingsResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def branding_settings_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktuelles Mandanten-Branding und Theme-Presets."""
    return await lese_branding(db, tenant_id)


@router.put("/branding", response_model=BrandingSettingsResponse)
@limiter.limit(RATE_LIMITS["update"])
async def branding_settings_speichern(
    request: Request,
    data: BrandingSettingsPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Mandanten-Branding und Theme-Preset speichern (inkl. WCAG-AA-Kontrastprüfung)."""
    try:
        response = await setze_branding(
            db,
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            **_audit_kontext(request),
        )
        await db.commit()
    except BrandingSettingsInvalid as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": exc.message},
        )
    except Exception:
        await db.rollback()
        logger.error(
            "branding_settings_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return response
