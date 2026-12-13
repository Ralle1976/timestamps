"""
TimeStamps Backend - Arbeitszeitkalender Router
Admin-API für den Soll-Arbeitszeitkalender pro Tenant und die
tenant-eigenen Feiertage

Persistenzpfad (Phase 2): schreibt Kalender/Feiertage + AuditLog in
derselben Transaktion (GoBD). Die Soll-Berechnung für einen Zeitraum
stellt der SollArbeitszeitService bereit; der Ist-Abgleich ist ein
eigenständiger Folgetask.
"""
from datetime import date
from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from app.core.limiter import limiter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, get_current_tenant_id, require_admin, TokenPayload
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.repositories.audit_repo import AuditRepo
from app.schemas.arbeitszeitkalender import (
    ArbeitszeitkalenderPutRequest,
    ArbeitszeitkalenderResponse,
    FeiertagCreateRequest,
    FeiertagResponse,
    FeiertagVorschlagResponse,
    FeiertagsImportRequest,
    FeiertagsImportResponse,
    KalenderMitFeiertagenResponse,
)
from app.services.feiertagskalender import (
    feiertage_fuer_jahr,
    region_gueltig,
    regionen,
)
from app.services.soll_arbeitszeit_service import SollArbeitszeitService
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/arbeitszeitkalender", tags=["Arbeitszeitkalender"])


def _kalender_response(kalender: Arbeitszeitkalender) -> ArbeitszeitkalenderResponse:
    """Map an ORM calendar to its API response schema."""
    return ArbeitszeitkalenderResponse(
        id=kalender.id,
        tenant_id=kalender.tenant_id,
        arbeitstage=kalender.arbeitstage_liste,
        soll_wochenstunden=kalender.soll_wochenstunden,
        tages_soll=kalender.tages_soll,
        gueltig_ab=kalender.gueltig_ab,
        created_at=kalender.created_at,
        updated_at=kalender.updated_at,
    )


def _feiertag_response(feiertag: Feiertag) -> FeiertagResponse:
    """Map an ORM holiday to its API response schema."""
    return FeiertagResponse(
        id=feiertag.id,
        tenant_id=feiertag.tenant_id,
        datum=feiertag.datum,
        bezeichnung=feiertag.bezeichnung,
        halber_tag=feiertag.halber_tag,
        created_at=feiertag.created_at,
    )


# =============================================================================
# READ ACTIVE CALENDAR
# =============================================================================


@router.get("", response_model=KalenderMitFeiertagenResponse)
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_kalender(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktiven Kalender + Feiertagsliste des eigenen Tenants lesen
    (Auth, Tenant-Isolation: tenant_id kommt ausschließlich aus dem JWT)"""
    logger.info("get_arbeitszeitkalender", user_id=str(current_user.user_id), tenant_id=str(tenant_id))

    service = SollArbeitszeitService(db)
    kalender = await service.lade_kalender(tenant_id=tenant_id)
    if kalender is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Kein Arbeitszeitkalender konfiguriert",
        )

    feiertage = await service.repo.list_feiertage(tenant_id=tenant_id)
    return KalenderMitFeiertagenResponse(
        kalender=_kalender_response(kalender),
        feiertage=[_feiertag_response(f) for f in feiertage],
    )


# =============================================================================
# UPSERT CALENDAR (ADMIN)
# =============================================================================


@router.put("", response_model=ArbeitszeitkalenderResponse)
@limiter.limit(RATE_LIMITS["admin"])  # Max 100 requests/minute (admin)
async def kalender_setzen(
    request: Request,
    data: ArbeitszeitkalenderPutRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Kalender setzen/aktualisieren (Admin, Upsert); require_admin liest die
    Rolle DB-backed, Validierung (Tage, 0 < Wochenstunden <= 60) via Schema"""
    logger.info(
        "put_arbeitszeitkalender",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        arbeitstage=data.arbeitstage,
        soll_wochenstunden=str(data.soll_wochenstunden),
    )

    repo = ArbeitszeitkalenderRepo(db)
    try:
        kalender = await repo.upsert_kalender(
            tenant_id=tenant_id,
            arbeitstage=",".join(data.arbeitstage),
            soll_wochenstunden=data.soll_wochenstunden,
            gueltig_ab=data.gueltig_ab or date.today(),
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="kalender_update",
            entitaet_typ="arbeitszeitkalender",
            entitaet_id=kalender.id,
            alt_wert=None,
            neuer_wert={
                "arbeitstage": kalender.arbeitstage,
                "soll_wochenstunden": str(kalender.soll_wochenstunden),
                "gueltig_ab": kalender.gueltig_ab.isoformat(),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "kalender_update_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_kalender_update", tenant_id=str(tenant_id), kalender_id=str(kalender.id))
    return _kalender_response(kalender)


# =============================================================================
# HOLIDAYS (ADMIN)
# =============================================================================


@router.post("/feiertage", response_model=FeiertagResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])  # Max 30 requests/minute
async def feiertag_anlegen(
    request: Request,
    data: FeiertagCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Feiertag anlegen (Admin); Konflikt bei vorhandenem (tenant, datum) → 409
    (Pre-Check + DB-Unique-Constraint als Schutz gegen Race)"""
    logger.info(
        "create_feiertag",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        datum=str(data.datum),
    )

    repo = ArbeitszeitkalenderRepo(db)
    if await repo.get_feiertag(tenant_id=tenant_id, datum=data.datum) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Für dieses Datum existiert bereits ein Feiertag",
        )

    try:
        feiertag = await repo.create_feiertag(
            tenant_id=tenant_id,
            datum=data.datum,
            bezeichnung=data.bezeichnung,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_feiertag",
            entitaet_typ="feiertag",
            entitaet_id=feiertag.id,
            alt_wert=None,
            neuer_wert={
                "datum": data.datum.isoformat(),
                "bezeichnung": data.bezeichnung,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except IntegrityError:
        # Unique-Constraint (tenant_id, datum): Race zwischen Pre-Check und Insert
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Für dieses Datum existiert bereits ein Feiertag",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "create_feiertag_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_create_feiertag", tenant_id=str(tenant_id), feiertag_id=str(feiertag.id))
    return _feiertag_response(feiertag)


@router.delete("/feiertage/{datum}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])  # Max 10 requests/minute
async def feiertag_loeschen(
    request: Request,
    datum: date,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Feiertag löschen (Admin); 404 wenn nicht vorhanden"""
    logger.info(
        "delete_feiertag",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        datum=str(datum),
    )

    repo = ArbeitszeitkalenderRepo(db)
    feiertag = await repo.delete_feiertag(tenant_id=tenant_id, datum=datum)
    if feiertag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feiertag nicht gefunden")

    try:
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="delete_feiertag",
            entitaet_typ="feiertag",
            entitaet_id=feiertag.id,
            alt_wert={
                "datum": feiertag.datum.isoformat(),
                "bezeichnung": feiertag.bezeichnung,
            },
            neuer_wert=None,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "delete_feiertag_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_delete_feiertag", tenant_id=str(tenant_id), datum=str(datum))


# =============================================================================
# FEIERTAGSVORSCHLAG + BULK-IMPORT (DACH)
# =============================================================================


@router.get("/feiertagsvorschlag", response_model=List[FeiertagVorschlagResponse])
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_feiertagsvorschlag(
    request: Request,
    region: str = Query(..., min_length=2, max_length=10),
    jahr: int = Query(..., ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Vorschau der Feiertage einer DACH-Region für ein Jahr (ohne
    Tenant-Daten zu ändern): 16 DE-Bundesländer + AT/CH inkl. halber
    Feiertage (24.12./31.12.)"""
    logger.info(
        "get_feiertagsvorschlag",
        user_id=str(current_user.user_id),
        region=region,
        jahr=jahr,
    )
    if not region_gueltig(region):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unbekannte Feiertags-Region")
    vorschlag = feiertage_fuer_jahr(region, jahr)
    return [
        FeiertagVorschlagResponse(
            datum=f.datum,
            bezeichnung=f.bezeichnung,
            halber_tag=f.halber_tag,
        )
        for f in vorschlag
    ]


@router.post("/feiertage/importieren", response_model=FeiertagsImportResponse)
@limiter.limit(RATE_LIMITS["create"])  # Max 30 requests/minute
async def import_feiertage(
    request: Request,
    data: FeiertagsImportRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Feiertage einer DACH-Region für ein Jahr importieren (Admin);
    idempotent — existierende Feiertage (inkl. Mandant-Anpassungen)
    bleiben unangetastet, nur fehlende Daten werden angelegt"""
    logger.info(
        "import_feiertage",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        region=data.region,
        jahr=data.jahr,
    )
    if not region_gueltig(data.region):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unbekannte Feiertags-Region")

    eintraege = [
        (f.datum, f.bezeichnung, f.halber_tag)
        for f in feiertage_fuer_jahr(data.region, data.jahr)
    ]
    try:
        importiert = await ArbeitszeitkalenderRepo(db).feiertage_bulk_importieren(
            tenant_id=tenant_id,
            eintraege=eintraege,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="feiertage_importieren",
            entitaet_typ="feiertag",
            entitaet_id=uuid.uuid4(),  # Batch marker: multiple rows per import
            alt_wert=None,
            neuer_wert={
                "region": data.region,
                "jahr": data.jahr,
                "importiert": importiert,
                "gesamt": len(eintraege),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "import_feiertage_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info(
        "audit_feiertage_importieren",
        tenant_id=str(tenant_id),
        region=data.region,
        jahr=data.jahr,
        importiert=importiert,
    )
    return FeiertagsImportResponse(
        region=data.region,
        jahr=data.jahr,
        importiert=importiert,
        gesamt=len(eintraege),
    )
