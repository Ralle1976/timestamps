"""
TimeStamps Backend - Planung: Ressourcen-Router (MS 9)

/api/v1/planung/ressourcen - employees, machines and external workers.
Planner only. Resources are never deleted (entries, rates and machine hours
hang on them), only deactivated; the employee sync is explicit.
"""
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, require_planer, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.planung_ressource import (
    MitarbeiterSyncIn,
    MitarbeiterSyncOut,
    RessourceDetailOut,
    RessourceIn,
    RessourceOut,
    RessourcePatch,
    RessourceTyp,
)
from app.routers.planung_common import PLANUNG_FEHLER, als_http_fehler, audit_kontext
from app.services.planung_fehler import RegelVerletzt
from app.services.planung_mapping import ressource_out
from app.services.planung_ressource_details_service import PlanungRessourceDetailsService
from app.services.planung_stammdaten_service import PlanungStammdatenService

router = APIRouter(prefix="/planung", tags=["Planung"])


@router.get("/ressourcen", response_model=List[RessourceOut])
@limiter.limit(RATE_LIMITS["history"])
async def ressourcen_liste(
    request: Request,
    typ: Optional[RessourceTyp] = Query(None),
    ist_aktiv: Optional[bool] = Query(None),
    kolonne_id: Optional[uuid.UUID] = Query(None),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    ressourcen = await PlanungStammdatenService(db).ressourcen_liste(
        tenant_id=tenant_id,
        typ=typ.value if typ else None,
        ist_aktiv=ist_aktiv,
        kolonne_id=kolonne_id,
    )
    return [ressource_out(r) for r in ressourcen]


@router.post("/ressourcen", response_model=RessourceOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def ressource_anlegen(
    request: Request,
    data: RessourceIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        ressource = await PlanungStammdatenService(db).ressource_anlegen(
            tenant_id=tenant_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    except IntegrityError:
        await db.rollback()
        raise als_http_fehler(
            RegelVerletzt("Für diesen Mitarbeiter existiert bereits eine Ressource")
        )
    return ressource_out(ressource)


@router.post("/ressourcen/mitarbeiter/sync", response_model=MitarbeiterSyncOut)
@limiter.limit(RATE_LIMITS["admin_bulk"])
async def mitarbeiter_sync(
    request: Request,
    data: MitarbeiterSyncIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """One resource per employee without one; a blind call creates nothing."""
    try:
        erstellt = await PlanungStammdatenService(db).mitarbeiter_sync(
            tenant_id=tenant_id,
            bestaetigt=data.bestaetigt,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return {"erstellt": erstellt}


@router.get("/ressourcen/{ressource_id}", response_model=RessourceDetailOut)
@limiter.limit(RATE_LIMITS["history"])
async def ressource_detail(
    request: Request,
    ressource_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await PlanungRessourceDetailsService(db).detail(
            tenant_id=tenant_id, ressource_id=ressource_id
        )
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler


@router.patch("/ressourcen/{ressource_id}", response_model=RessourceDetailOut)
@limiter.limit(RATE_LIMITS["update"])
async def ressource_aendern(
    request: Request,
    ressource_id: uuid.UUID,
    data: RessourcePatch,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    stammdaten = PlanungStammdatenService(db)
    details = PlanungRessourceDetailsService(db)
    try:
        await stammdaten.ressource_aendern(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
        return await details.detail(tenant_id=tenant_id, ressource_id=ressource_id)
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
