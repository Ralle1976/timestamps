"""
TimeStamps Backend - Planung: Maschinenzeiten (MS 9)

/api/v1/planung/maschinenzeiten - actual machine hours on orders and the
per-order costing. Planner only; corrections are stornos, never deletes.
"""
import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, require_planer, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.planung_maschinenzeit_repo import PlanungMaschinenzeitRepo
from app.routers.planung_common import (
    PLANUNG_FEHLER,
    als_http_fehler,
    audit_kontext,
    standard_fenster,
)
from app.schemas.planung_maschinenzeit import (
    MaschinenzeitIn,
    MaschinenzeitOut,
    MaschinenzeitStornoIn,
    NachkalkulationOut,
)
from app.services.planung_mapping import maschinenzeit_out
from app.services.planung_maschinenzeit_service import PlanungMaschinenzeitService

router = APIRouter(prefix="/planung", tags=["Planung"])


@router.get("/maschinenzeiten", response_model=List[MaschinenzeitOut])
@limiter.limit(RATE_LIMITS["history"])
async def maschinenzeiten_liste(
    request: Request,
    von: Optional[datetime] = Query(None),
    bis: Optional[datetime] = Query(None),
    ressource_id: Optional[uuid.UUID] = Query(None),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    von_tag, bis_tag = standard_fenster(von, bis)
    eintraege = await PlanungMaschinenzeitService(db).liste(
        tenant_id=tenant_id, von=von_tag, bis=bis_tag, ressource_id=ressource_id
    )
    return [maschinenzeit_out(eintrag) for eintrag in eintraege]


@router.post("/maschinenzeiten", response_model=MaschinenzeitOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def maschinenzeit_anlegen(
    request: Request,
    data: MaschinenzeitIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        eintrag = await PlanungMaschinenzeitService(db).anlegen(
            tenant_id=tenant_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return maschinenzeit_out(eintrag)


@router.post("/maschinenzeiten/{eintrag_id}/storno", response_model=MaschinenzeitOut)
@limiter.limit(RATE_LIMITS["update"])
async def maschinenzeit_storno(
    request: Request,
    eintrag_id: uuid.UUID,
    data: MaschinenzeitStornoIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    eintrag = await PlanungMaschinenzeitRepo(db).get(tenant_id=tenant_id, eintrag_id=eintrag_id)
    if eintrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Maschinenzeit not found")
    try:
        eintrag = await PlanungMaschinenzeitService(db).stornieren(
            tenant_id=tenant_id,
            eintrag=eintrag,
            grund=data.grund,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return maschinenzeit_out(eintrag)


@router.get("/maschinenzeiten/auftrag/{auftrag_id}", response_model=NachkalkulationOut)
@limiter.limit(RATE_LIMITS["history"])
async def nachkalkulation(
    request: Request,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Actual hours and cost per order (MS 4 input)."""
    try:
        return await PlanungMaschinenzeitService(db).nachkalkulation(
            tenant_id=tenant_id, auftrag_id=auftrag_id
        )
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
