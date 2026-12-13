"""
TimeStamps Backend - DATEV Router (MS 6)

Lohnimportdatenservice-Anbindung je Mandant: Einstellungen speichern
(Client-Secret nie im Klartext - Fernet via SETTINGS_ENCRYPTION_KEY),
Status, Upload mit lokaler Formatpruefung (fail-closed). Audit atomar
in derselben Transaktion. Live-Uploads braucht DATEV-Zertifizierung.
"""
from uuid import UUID

import structlog
from fastapi import (
    APIRouter, Depends, File, HTTPException, Request, UploadFile, status
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload, get_current_tenant_id, require_tenant_admin
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.core.settings_crypto import decrypt_secret, encrypt_secret
from app.schemas.datev import DatevEinstellungenRequest, DatevStatusResponse
from app.services.datev_hr_files import DatevKonfigFehler, DatevHrFilesClient
from app.services.datev_paket import pruefe_format

logger = structlog.get_logger()

router = APIRouter(prefix="/datev", tags=["DATEV"])


async def _einstellungen_holen(
    db: AsyncSession, tenant_id: UUID
) -> TenantSettings:
    stmt = select(TenantSettings).where(
        TenantSettings.tenant_id == tenant_id
    )
    result = await db.execute(stmt)
    settings_zeile = result.scalar_one_or_none()
    if settings_zeile is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="TenantSettings-Zeile fehlt (Bootstrap-Problem).",
        )
    return settings_zeile


async def _client_bauen(
    db: AsyncSession, tenant_id: UUID
) -> DatevHrFilesClient:
    settings_zeile = await _einstellungen_holen(db, tenant_id)
    if not settings_zeile.datev_client_id or not settings_zeile.datev_client_secret_enc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=(
                "DATEV ist nicht konfiguriert: erst client_id + client_secret "
                "hinterlegen (PUT /datev/einstellungen)."
            ),
        )
    secret = decrypt_secret(settings_zeile.datev_client_secret_enc)
    if secret is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="DATEV-Secret entschluesselt nicht (Schluessel gewechselt?).",
        )
    return DatevHrFilesClient(
        client_id=settings_zeile.datev_client_id,
        client_secret=secret,
        customer_id=settings_zeile.datev_customer_id or "",
        umgebung=settings_zeile.datev_umgebung or "sandbox",
        token_url=settings_zeile.datev_token_url,
        upload_url=settings_zeile.datev_upload_url or None,
        transport=None,
    )


# =============================================================================
# STATUS
# =============================================================================


@router.get("/status", response_model=DatevStatusResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def status_endpoint(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """DATEV-Konfigurationsstand des Mandanten (Secret nie im Response)."""
    settings_zeile = await _einstellungen_holen(db, tenant_id)
    return DatevStatusResponse(
        konfiguriert=bool(
            settings_zeile.datev_client_id
            and settings_zeile.datev_client_secret_enc
        ),
        umgebung=settings_zeile.datev_umgebung,
        client_id=settings_zeile.datev_client_id,
        customer_id=settings_zeile.datev_customer_id,
        token_url=settings_zeile.datev_token_url,
        upload_url=settings_zeile.datev_upload_url,
    )


# =============================================================================
# EINSTELLUNGEN SPEICHERN (TENANT-ADMIN)
# =============================================================================


@router.put("/einstellungen", response_model=DatevStatusResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def einstellungen_speichern(
    request: Request,
    daten: DatevEinstellungenRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """DATEV-Zugangsdaten je Mandant hinterlegen. Secret wird mit dem
    Tenant-Encryption-Key verschluesselt gespeichert (wie Mail-Passwort);
    es ist im Response nie enthalten."""
    settings_zeile = await _einstellungen_holen(db, tenant_id)

    # URL-Overrides auf *.datev.de deckeln (fail-closed, vor dem Commit).
    try:
        from app.services.datev_hr_files import datev_urls
        datev_urls(daten.umgebung, token_url=daten.token_url, upload_url=daten.upload_url)
    except DatevKonfigFehler as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.grund
        )

    settings_zeile.datev_client_id = daten.client_id
    settings_zeile.datev_client_secret_enc = encrypt_secret(daten.client_secret)
    settings_zeile.datev_customer_id = daten.customer_id
    settings_zeile.datev_umgebung = daten.umgebung
    settings_zeile.datev_token_url = daten.token_url
    settings_zeile.datev_upload_url = daten.upload_url

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="datev_einstellungen_gespeichert",
        entitaet_typ="tenant_settings",
        entitaet_id=tenant_id,
        neuer_wert={
            "umgebung": daten.umgebung,
            "client_id": daten.client_id,
            "customer_id": daten.customer_id,
            "secret_rotated": True,
        },
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    logger.info("datev_einstellungen_gespeichert", tenant_id=str(tenant_id))
    return DatevStatusResponse(
        konfiguriert=True,
        umgebung=daten.umgebung,
        client_id=daten.client_id,
        customer_id=daten.customer_id,
        token_url=daten.token_url,
        upload_url=daten.upload_url,
    )


# =============================================================================
# UPLOAD (TENANT-ADMIN, fail-closed Formatpruefung)
# =============================================================================


@router.post("/upload")
@limiter.limit(RATE_LIMITS["admin"])
async def upload_lohndaten(
    request: Request,
    datei: UploadFile = File(...),
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Lohndaten-Paket hochladen: lokale Formatpruefung (DATEV-Kriterien,
    fail-closed) vor jedem Upload; anschliessend Chunks <= 3 MiB ueber
    hr:files. Antwort enthaelt den Job-Status von DATEV."""
    paket = await datei.read()
    findings = pruefe_format(paket)
    if findings:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "meldung": "DATEV-Formatpruefung fehlgeschlagen (nicht hochgeladen).",
                "findings": findings,
            },
        )
    client = await _client_bauen(db, tenant_id)
    try:
        job = await client.upload_paket(paket, datei.filename or "lohn.csv")
    except DatevKonfigFehler as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=exc.grund)
    finally:
        await client.aclose()

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="datev_upload",
        entitaet_typ="datev_upload",
        entitaet_id=tenant_id,
        neuer_wert={"dateiname": datei.filename, "bytes": len(paket)},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return job
