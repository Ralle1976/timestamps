"""
TimeStamps Backend - Hinweise Router (MS 13), /api/v1/hinweise

Proactive notices for every signed-in user (own stamps, own requests, own
account) and for the backoffice (everything, including certificates and order
budgets). The hints are computed per read; quittieren hides one for seven days.
"""
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_tenant_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.hinweise import (
    HinweisQuittierenRequest,
    HinweisRegelnPutRequest,
    HinweisRegelnResponse,
    HinweisUebersichtMailResponse,
    HinweisZaehler,
    HinweiseResponse,
    HinweisRegelnUngueltig,
)
from app.services.hinweis_mail_service import HinweisMailNichtKonfiguriert, HinweisMailService
from app.services.hinweis_service import HinweisService, als_items, zaehler_view

logger = structlog.get_logger()

router = APIRouter(prefix="/hinweise", tags=["Hinweise (MS 13)"])


def _kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


def _rolle(current_user: TokenPayload) -> Optional[str]:
    return current_user.mitarbeiter.rolle if current_user.mitarbeiter else None


@router.get("", response_model=HinweiseResponse)
@limiter.limit(RATE_LIMITS["history"])
async def hinweise_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """All visible hints, critical first, plus the rules they were judged by."""
    hinweise, zaehler, regeln, zeitpunkt = await HinweisService(db).liste(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        rolle=_rolle(current_user),
    )
    return HinweiseResponse(
        hinweise=als_items(hinweise),
        zaehler=zaehler_view(zaehler),
        regeln=regeln,
        zeitpunkt=zeitpunkt,
    )


@router.get("/zaehler", response_model=HinweisZaehler)
@limiter.limit(RATE_LIMITS["history"])
async def zaehler_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Only the counts - the header bell asks for them often."""
    zaehler = await HinweisService(db).zaehler(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        rolle=_rolle(current_user),
    )
    return zaehler_view(zaehler)


@router.post("/quittieren", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["update"])
async def quittieren(
    request: Request,
    data: HinweisQuittierenRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Hides one hint for seven days; an unknown key is 404."""
    try:
        await HinweisService(db).quittiere(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            rolle=_rolle(current_user),
            schluessel=data.schluessel,
            grund=data.grund,
        )
        await db.commit()
    except LookupError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"message": str(exc)})
    except Exception:
        await db.rollback()
        logger.error("hinweis_quittieren_failed", tenant_id=str(tenant_id))
        raise
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/einstellungen", response_model=HinweisRegelnResponse)
@limiter.limit(RATE_LIMITS["history"])
async def regeln_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return HinweisRegelnResponse(regeln=await HinweisService(db).regeln(tenant_id))


@router.put("/einstellungen", response_model=HinweisRegelnResponse)
@limiter.limit(RATE_LIMITS["update"])
async def regeln_speichern(
    request: Request,
    data: HinweisRegelnPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """The complete rule set; unknown keys or values out of range are 422."""
    try:
        regeln = await HinweisService(db).speichere_regeln(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            **_kontext(request),
        )
        await db.commit()
    except HinweisRegelnUngueltig as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": exc.message, "feld": exc.feld},
        )
    except Exception:
        await db.rollback()
        logger.error("hinweis_regeln_failed", tenant_id=str(tenant_id))
        raise
    return HinweisRegelnResponse(regeln=regeln)


@router.post("/uebersicht-mail", response_model=HinweisUebersichtMailResponse)
@limiter.limit(RATE_LIMITS["mail_test"])
async def uebersicht_mail(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Sends the open hints to the admin's own address; 422 without a mail server."""
    mitarbeiter = current_user.mitarbeiter
    try:
        ergebnis = await HinweisMailService(db).sende_uebersicht(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            rolle=_rolle(current_user),
            email=mitarbeiter.email if mitarbeiter else None,
            **_kontext(request),
        )
        await db.commit()
    except HinweisMailNichtKonfiguriert as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(exc)}
        )
    except Exception:
        await db.rollback()
        logger.error("hinweis_uebersicht_mail_failed", tenant_id=str(tenant_id))
        raise
    return HinweisUebersichtMailResponse(**ergebnis)
