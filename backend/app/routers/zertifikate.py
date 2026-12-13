"""
TimeStamps Backend - Zertifikat Router (MS 13), /api/v1/zertifikate

TUEV/UVV, first aid and training certificates of the employees with their
expiry. Reserved to admin and shift lead (require_admin) - the same boundary
the certificate hint uses for the backoffice. A certificate is deactivated,
never deleted.
"""
import uuid
from datetime import datetime
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.hinweise import (
    ZertifikatCreateRequest,
    ZertifikatPatchRequest,
    ZertifikatResponse,
)
from app.services.zertifikat_service import ZertifikatFehler, ZertifikatService
from app.utils.schichtpaarung import LOKALE_ZEITZONE

logger = structlog.get_logger()

router = APIRouter(prefix="/zertifikate", tags=["Zertifikate (MS 13)"])


def _heute():
    return datetime.now(LOKALE_ZEITZONE).date()


def _kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


def _http(exc: ZertifikatFehler) -> HTTPException:
    return HTTPException(exc.status_code, detail={"message": exc.message})


@router.get("", response_model=list[ZertifikatResponse])
@limiter.limit(RATE_LIMITS["history"])
async def liste(
    request: Request,
    mitarbeiter_id: Optional[uuid.UUID] = Query(default=None),
    ablaufend_in_tage: Optional[int] = Query(default=None, ge=0, le=3650),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """All certificates; optional by employee or expiring within N days."""
    return await ZertifikatService(db).liste(
        tenant_id=tenant_id,
        heute=_heute(),
        mitarbeiter_id=mitarbeiter_id,
        ablaufend_in_tage=ablaufend_in_tage,
    )


@router.post("", response_model=ZertifikatResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def anlegen(
    request: Request,
    data: ZertifikatCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        zertifikat = await ZertifikatService(db).anlegen(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            heute=_heute(),
            **_kontext(request),
        )
        await db.commit()
    except ZertifikatFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("zertifikat_anlegen_failed", tenant_id=str(tenant_id))
        raise
    return zertifikat


@router.patch("/{zertifikat_id}", response_model=ZertifikatResponse)
@limiter.limit(RATE_LIMITS["update"])
async def aendern(
    request: Request,
    zertifikat_id: uuid.UUID,
    data: ZertifikatPatchRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Only the fields that are sent change; null clears a date or the note."""
    try:
        zertifikat = await ZertifikatService(db).aendern(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            zertifikat_id=zertifikat_id,
            data=data,
            heute=_heute(),
            **_kontext(request),
        )
        await db.commit()
    except ZertifikatFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("zertifikat_aendern_failed", tenant_id=str(tenant_id))
        raise
    return zertifikat


@router.delete("/{zertifikat_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def deaktivieren(
    request: Request,
    zertifikat_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Sets is_active = false; the row stays."""
    try:
        await ZertifikatService(db).deaktivieren(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            zertifikat_id=zertifikat_id,
            **_kontext(request),
        )
        await db.commit()
    except ZertifikatFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("zertifikat_deaktivieren_failed", tenant_id=str(tenant_id))
        raise
    return Response(status_code=status.HTTP_204_NO_CONTENT)
