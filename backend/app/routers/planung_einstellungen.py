"""
TimeStamps Backend - Planung: Sichtbarkeits-Horizont (MS 9)

/api/v1/planung/einstellungen - planners read the effective value, only the
tenant's role 'admin' writes it. A crew row wins over the tenant row.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    get_current_tenant_id,
    require_planer,
    require_tenant_admin,
    TokenPayload,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.planung_common import PLANUNG_FEHLER, als_http_fehler, audit_kontext
from app.schemas.planung_eintrag import PlanEinstellungIn, PlanEinstellungOut
from app.services.planung_einstellung_service import PlanungEinstellungService

router = APIRouter(prefix="/planung", tags=["Planung"])


@router.get("/einstellungen", response_model=PlanEinstellungOut)
@limiter.limit(RATE_LIMITS["history"])
async def einstellungen_lesen(
    request: Request,
    kolonne_id: Optional[uuid.UUID] = Query(None),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await PlanungEinstellungService(db).lesen(
        tenant_id=tenant_id, kolonne_id=kolonne_id
    )


@router.put("/einstellungen", response_model=PlanEinstellungOut)
@limiter.limit(RATE_LIMITS["admin"])
async def einstellungen_speichern(
    request: Request,
    data: PlanEinstellungIn,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        antwort = await PlanungEinstellungService(db).speichern(
            tenant_id=tenant_id,
            kolonne_id=data.kolonne_id,
            horizont_tage=data.sichtbarkeits_horizont_tage,
            updated_by=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Horizont wurde parallel geändert – bitte erneut laden",
        )
    return antwort
