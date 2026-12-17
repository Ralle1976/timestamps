"""
TimeStamps Backend - Planung: Serientermine (MS 9)

/api/v1/planung/serien - template, preview and generation of recurring
appointments. Planner only; generation is idempotent over the series slot
and only replaces drafts.
"""
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, require_planer, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.planung_common import PLANUNG_FEHLER, als_http_fehler, audit_kontext
from app.schemas.planung_serie import (
    SerieGenerierenIn,
    SerieGenerierenOut,
    SerieIn,
    SerieOut,
    SeriePatch,
    SerieVorschauIn,
    SerieVorschauOut,
    SerienterminOut,
)
from app.services.planung_arbeitstage import arbzg_hinweise
from app.services.planung_mapping import serie_out
from app.services.planung_serie_service import PlanungSerieService

router = APIRouter(prefix="/planung", tags=["Planung"])


@router.get("/serien", response_model=List[SerieOut])
@limiter.limit(RATE_LIMITS["history"])
async def serien_liste(
    request: Request,
    ist_aktiv: Optional[bool] = Query(None),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    serien = await PlanungSerieService(db).liste(tenant_id=tenant_id, ist_aktiv=ist_aktiv)
    return [serie_out(serie) for serie in serien]


@router.post("/serien", response_model=SerieOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def serie_anlegen(
    request: Request,
    data: SerieIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        serie = await PlanungSerieService(db).anlegen(
            tenant_id=tenant_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return serie_out(serie)


@router.get("/serien/{serie_id}", response_model=SerieOut)
@limiter.limit(RATE_LIMITS["history"])
async def serie_lesen(
    request: Request,
    serie_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        serie = await PlanungSerieService(db).serie(tenant_id=tenant_id, serie_id=serie_id)
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return serie_out(serie)


@router.patch("/serien/{serie_id}", response_model=SerieOut)
@limiter.limit(RATE_LIMITS["update"])
async def serie_aendern(
    request: Request,
    serie_id: uuid.UUID,
    data: SeriePatch,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungSerieService(db)
    try:
        serie = await service.serie(tenant_id=tenant_id, serie_id=serie_id)
        serie = await service.aendern(
            tenant_id=tenant_id,
            serie=serie,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return serie_out(serie)


@router.post("/serien/{serie_id}/vorschau", response_model=SerieVorschauOut)
@limiter.limit(RATE_LIMITS["history"])
async def serie_vorschau(
    request: Request,
    serie_id: uuid.UUID,
    data: SerieVorschauIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        serie = await PlanungSerieService(db).serie(tenant_id=tenant_id, serie_id=serie_id)
        termine, vorhanden = await PlanungSerieService(db).vorschau(
            tenant_id=tenant_id, serie=serie, bis=data.bis, ab=data.ab
        )
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return {
        "anzahl": sum(1 for termin in termine if termin.wird_angelegt),
        "termine": [
            SerienterminOut(
                serie_start=termin.serie_start,
                start=termin.start,
                ende=termin.ende,
                feiertag=termin.feiertag,
                verschoben=termin.verschoben,
                wird_angelegt=termin.wird_angelegt,
                hindernis=termin.hindernis,
                existiert=termin.serie_start in vorhanden,
            )
            for termin in termine
        ],
        "hinweise": arbzg_hinweise(
            include_sundays=serie.include_sundays,
            include_holidays=serie.include_holidays,
            verschoben=any(termin.verschoben for termin in termine),
        ),
    }


@router.post("/serien/{serie_id}/generieren", response_model=SerieGenerierenOut)
@limiter.limit(RATE_LIMITS["create"])
async def serie_generieren(
    request: Request,
    serie_id: uuid.UUID,
    data: SerieGenerierenIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungSerieService(db)
    try:
        serie = await service.serie(tenant_id=tenant_id, serie_id=serie_id)
        ergebnis = await service.generieren(
            tenant_id=tenant_id,
            serie=serie,
            bis=data.bis,
            ab=data.ab,
            entwuerfe_ersetzen=data.entwuerfe_ersetzen,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return ergebnis
