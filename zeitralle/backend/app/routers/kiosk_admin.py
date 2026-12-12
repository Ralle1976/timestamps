"""
TimeStamps Backend - Kiosk Verwaltung Router (MS 13), /api/v1/kiosk/verwaltung

PINs, badges and access locks for the terminal. Reserved to the tenant's
'admin' (require_tenant_admin): the kiosk reaches every employee, so it is a
tenant-wide setting, not a shift-lead tool.
"""
import uuid

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.kiosk import (
    KioskBadgeResponse,
    KioskPinSetRequest,
    KioskVerwaltungResponse,
)
from app.services.kiosk_service import KioskFehler
from app.services.kiosk_verwaltung_service import KioskVerwaltungService

logger = structlog.get_logger()

router = APIRouter(prefix="/kiosk/verwaltung", tags=["Kiosk-Verwaltung (MS 13)"])


def _http(exc: KioskFehler) -> HTTPException:
    return HTTPException(exc.status_code, detail={"message": exc.message, **exc.details})


def _kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


async def _fuehre_aus(db, aktion, *, tenant_id, admin_id, request):
    """Runs one administration step, maps domain errors and commits once."""
    try:
        ergebnis = await aktion(
            tenant_id=tenant_id, admin_id=admin_id, **_kontext(request)
        )
        await db.commit()
    except KioskFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("kiosk_verwaltung_failed", tenant_id=str(tenant_id))
        raise
    return ergebnis


@router.get("", response_model=KioskVerwaltungResponse)
@limiter.limit(RATE_LIMITS["history"])
async def zugaenge_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await KioskVerwaltungService(db).zugaenge(tenant_id)


@router.put("/{mitarbeiter_id}/pin", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["admin"])
async def pin_setzen(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    data: KioskPinSetRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Sets a four-digit PIN; a duplicate inside the tenant is refused (422)."""
    await _fuehre_aus(
        db,
        lambda **kwargs: KioskVerwaltungService(db).setze_pin(
            mitarbeiter_id=mitarbeiter_id,
            pin=data.pin.get_secret_value(),
            **kwargs,
        ),
        tenant_id=tenant_id,
        admin_id=current_user.user_id,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{mitarbeiter_id}/pin", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["admin"])
async def pin_entfernen(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await _fuehre_aus(
        db,
        lambda **kwargs: KioskVerwaltungService(db).entferne_pin(
            mitarbeiter_id=mitarbeiter_id, **kwargs
        ),
        tenant_id=tenant_id,
        admin_id=current_user.user_id,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{mitarbeiter_id}/badge",
    response_model=KioskBadgeResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["admin"])
async def badge_ausstellen(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Issues a badge; the token is shown in this answer only and never stored."""
    return await _fuehre_aus(
        db,
        lambda **kwargs: KioskVerwaltungService(db).stelle_badge_aus(
            mitarbeiter_id=mitarbeiter_id, **kwargs
        ),
        tenant_id=tenant_id,
        admin_id=current_user.user_id,
        request=request,
    )


@router.delete("/{mitarbeiter_id}/badge", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["admin"])
async def badge_widerrufen(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await _fuehre_aus(
        db,
        lambda **kwargs: KioskVerwaltungService(db).widerrufe_badge(
            mitarbeiter_id=mitarbeiter_id, **kwargs
        ),
        tenant_id=tenant_id,
        admin_id=current_user.user_id,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{mitarbeiter_id}/sperren", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["admin"])
async def zugang_sperren(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await _fuehre_aus(
        db,
        lambda **kwargs: KioskVerwaltungService(db).sperre_zugang(
            mitarbeiter_id=mitarbeiter_id, **kwargs
        ),
        tenant_id=tenant_id,
        admin_id=current_user.user_id,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{mitarbeiter_id}/entsperren", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["admin"])
async def zugang_entsperren(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await _fuehre_aus(
        db,
        lambda **kwargs: KioskVerwaltungService(db).entsperre_zugang(
            mitarbeiter_id=mitarbeiter_id, **kwargs
        ),
        tenant_id=tenant_id,
        admin_id=current_user.user_id,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
