"""
TimeStamps Backend - Planung: Ressourcen-Details (MS 9)

/api/v1/planung/ressourcen/{id}/... - qualifications with expiry dates,
time-valid hourly rates and blocked days. Planner only.
"""
import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, require_planer, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.planung_ressource import (
    RessourceQualifikationIn,
    RessourceQualifikationOut,
    RessourceSperrzeitIn,
    RessourceSperrzeitOut,
    RessourceStundensatzIn,
    RessourceStundensatzOut,
)
from app.routers.planung_common import PLANUNG_FEHLER, als_http_fehler, audit_kontext
from app.services.planung_mapping import nachweis_out, sperrzeit_out, stundensatz_out
from app.services.planung_ressource_details_service import PlanungRessourceDetailsService

router = APIRouter(prefix="/planung", tags=["Planung"])


@router.post(
    "/ressourcen/{ressource_id}/qualifikationen",
    response_model=RessourceQualifikationOut,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def nachweis_anlegen(
    request: Request,
    ressource_id: uuid.UUID,
    data: RessourceQualifikationIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        nachweis = await PlanungRessourceDetailsService(db).nachweis_anlegen(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return nachweis_out(nachweis)


@router.delete("/ressourcen/{ressource_id}/qualifikationen/{qualifikation_id}", status_code=204)
@limiter.limit(RATE_LIMITS["delete"])
async def nachweis_entfernen(
    request: Request,
    ressource_id: uuid.UUID,
    qualifikation_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        await PlanungRessourceDetailsService(db).nachweis_entfernen(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            qualifikation_id=qualifikation_id,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return Response(status_code=204)


@router.post(
    "/ressourcen/{ressource_id}/stundensaetze",
    response_model=RessourceStundensatzOut,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def satz_anlegen(
    request: Request,
    ressource_id: uuid.UUID,
    data: RessourceStundensatzIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        satz = await PlanungRessourceDetailsService(db).satz_anlegen(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return stundensatz_out(satz)


@router.delete("/ressourcen/{ressource_id}/stundensaetze/{satz_id}", status_code=204)
@limiter.limit(RATE_LIMITS["delete"])
async def satz_entfernen(
    request: Request,
    ressource_id: uuid.UUID,
    satz_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        await PlanungRessourceDetailsService(db).satz_entfernen(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            satz_id=satz_id,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return Response(status_code=204)


@router.post(
    "/ressourcen/{ressource_id}/sperrzeiten",
    response_model=RessourceSperrzeitOut,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def sperrzeit_anlegen(
    request: Request,
    ressource_id: uuid.UUID,
    data: RessourceSperrzeitIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        sperrzeit = await PlanungRessourceDetailsService(db).sperrzeit_anlegen(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return sperrzeit_out(sperrzeit)


@router.delete("/ressourcen/{ressource_id}/sperrzeiten/{sperrzeit_id}", status_code=204)
@limiter.limit(RATE_LIMITS["delete"])
async def sperrzeit_entfernen(
    request: Request,
    ressource_id: uuid.UUID,
    sperrzeit_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        await PlanungRessourceDetailsService(db).sperrzeit_entfernen(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            sperrzeit_id=sperrzeit_id,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return Response(status_code=204)
