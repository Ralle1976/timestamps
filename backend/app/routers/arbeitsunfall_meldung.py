"""TimeStamps Backend - Arbeitsunfall-Lifecycle-Router (MS 15).

BG-Meldung, Abschluss, Melde-PDF und Storno statt Loeschung (GoBD) fuer
die Arbeitsunfall-Dokumentation. Schreiben: admin/kolonnenfuehrer; das
Melde-PDF ist Backoffice- und Betroffenen-zugaenglich und wird als
GoBD-Beleg (bytea + SHA-256) je Unfall hinterlegt.
"""
import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import (
    get_current_tenant_id,
    get_current_user,
    require_admin,
    TokenPayload,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.tenant import Tenant
from app.routers.arbeitsunfaelle import ist_backoffice, require_arbeitsunfall_schreiber
from app.repositories.audit_repo import AuditRepo
from app.schemas.arbeitsunfall import (
    ArbeitsunfallMeldungRequest,
    ArbeitsunfallResponse,
    arbeitsunfall_response,
)
from app.services.arbeitsunfall_pdf import arbeitsunfall_pdf
from app.services.arbeitsunfall_service import ArbeitsunfallError, ArbeitsunfallService
from app.utils.download_headers import content_disposition

logger = structlog.get_logger()

# Gleiche Prefix wie der CRUD-Router (arbeitsunfaelle.py) - Pfade sind
# disjunkt, FastAPI erlaubt mehrere Router mit derselben Prefix.
router = APIRouter(prefix="/arbeitsunfaelle", tags=["Arbeitsunfaelle (MS 15)"])


async def _raise_error(db: AsyncSession, exc: ArbeitsunfallError) -> None:
    await db.rollback()
    raise HTTPException(exc.status_code, detail=exc.meldung)


def _pdf_versand(pdf: bytes, dateiname: str) -> Response:
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(dateiname)},
    )


@router.post("/{unfall_id}/meldung", response_model=ArbeitsunfallResponse)
@limiter.limit(RATE_LIMITS["update"])
async def melde_arbeitsunfall(
    request: Request,
    unfall_id: uuid.UUID,
    data: ArbeitsunfallMeldungRequest,
    current_user: TokenPayload = Depends(require_arbeitsunfall_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """BG-Meldung registrieren: erfasst -> gemeldet (unveränderlich)."""
    service = ArbeitsunfallService(db)
    try:
        unfall = await service.melden(
            tenant_id=tenant_id,
            unfall_id=unfall_id,
            data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="arbeitsunfall_bg_meldung",
            entitaet_typ="arbeitsunfall",
            entitaet_id=unfall_id,
            neuer_wert={
                "unfall_nummer": unfall.unfall_nummer,
                "bg_gemeldet_am": unfall.bg_gemeldet_am.isoformat(),
                "bg_aktenzeichen": unfall.bg_aktenzeichen,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "arbeitsunfall_meldung_persist_failed",
            tenant_id=str(tenant_id),
            unfall_id=str(unfall_id),
        )
        raise
    return arbeitsunfall_response(unfall)


@router.post("/{unfall_id}/abschluss", response_model=ArbeitsunfallResponse)
@limiter.limit(RATE_LIMITS["update"])
async def schliesse_arbeitsunfall_ab(
    request: Request,
    unfall_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_arbeitsunfall_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Abschluss der Doku: erfasst|gemeldet -> abgeschlossen."""
    service = ArbeitsunfallService(db)
    try:
        unfall = await service.abschliessen(
            tenant_id=tenant_id,
            unfall_id=unfall_id,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="arbeitsunfall_abgeschlossen",
            entitaet_typ="arbeitsunfall",
            entitaet_id=unfall_id,
            neuer_wert={"unfall_nummer": unfall.unfall_nummer},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "arbeitsunfall_abschluss_persist_failed",
            tenant_id=str(tenant_id),
            unfall_id=str(unfall_id),
        )
        raise
    return arbeitsunfall_response(unfall)


@router.get("/{unfall_id}/pdf", response_class=Response)
@limiter.limit(RATE_LIMITS["download"])
async def arbeitsunfall_pdf_download(
    request: Request,
    unfall_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Melde-PDF herunterladen; erzeugte Bytes werden je Unfall als
    GoBD-Beleg (bytea + SHA-256) hinterlegt. Backoffice oder betroffene
    Person."""
    try:
        unfall = await ArbeitsunfallService(db).laden(tenant_id, unfall_id)
        if not ist_backoffice(current_user) and unfall.mitarbeiter_id != current_user.user_id:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Kein Zugriff auf fremde Unfall-Dokumentation",
            )
        firma = (await db.execute(
            select(Tenant.name).where(Tenant.id == tenant_id)
        )).scalar_one_or_none() or ""
        pdf = arbeitsunfall_pdf(unfall, firma)
        unfall.pdf_bytes = pdf
        unfall.pdf_hash = hashlib.sha256(pdf).hexdigest()
        unfall.updated_at = datetime.now(timezone.utc)
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="arbeitsunfall_pdf_erzeugt",
            entitaet_typ="arbeitsunfall",
            entitaet_id=unfall_id,
            neuer_wert={
                "unfall_nummer": unfall.unfall_nummer,
                "pdf_hash": unfall.pdf_hash,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return _pdf_versand(pdf, "unfallanzeige-" + unfall.unfall_nummer + ".pdf")
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "arbeitsunfall_pdf_persist_failed",
            tenant_id=str(tenant_id),
            unfall_id=str(unfall_id),
        )
        raise


@router.delete("/{unfall_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def storno_arbeitsunfall(
    request: Request,
    unfall_id: uuid.UUID,
    grund: str = Query(..., min_length=5, max_length=1000),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Storno statt Loeschung (GoBD) - admin/kolonnenfuehrer mit Pflicht-Grund."""
    service = ArbeitsunfallService(db)
    try:
        unfall = await service.stornieren(
            tenant_id=tenant_id,
            unfall_id=unfall_id,
            user_id=current_user.user_id,
            grund=grund,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="arbeitsunfall_storniert",
            entitaet_typ="arbeitsunfall",
            entitaet_id=unfall_id,
            neuer_wert={"unfall_nummer": unfall.unfall_nummer},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "arbeitsunfall_storno_persist_failed",
            tenant_id=str(tenant_id),
            unfall_id=str(unfall_id),
        )
        raise
