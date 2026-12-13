"""
TimeStamps Backend - Planung: Mitarbeiter-Terminansicht (MS 9)

/api/v1/planung/meine-termine und /horizont. Every authenticated employee
sees only their own appointments: status released or later, start not beyond
the visibility horizon. No planner role, no role switch - default deny.
"""
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.planung_common import PLANUNG_FEHLER, als_http_fehler, audit_kontext, standard_fenster
from app.schemas.planung_eintrag import HorizontOut, TerminOut, TerminStatusIn
from app.services.planung_abfrage_service import PlanungAbfrageService
from app.services.planung_eintrag_service import PlanungEintragService
from app.services.planung_einstellung_service import (
    PlanungEinstellungService,
    sichtbar_bis_iso,
)
from app.services.planung_mapping import termin_out

router = APIRouter(prefix="/planung", tags=["Planung"])


async def _kolonne_id(db: AsyncSession, current_user: TokenPayload) -> Optional[uuid.UUID]:
    mitarbeiter = current_user.mitarbeiter
    return mitarbeiter.kolonne_id if mitarbeiter is not None else None


@router.get("/meine-termine", response_model=List[TerminOut])
@limiter.limit(RATE_LIMITS["history"])
async def meine_termine(
    request: Request,
    von: Optional[datetime] = Query(None),
    bis: Optional[datetime] = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Own released appointments inside the horizon (default today + horizon)."""
    horizont = await PlanungEinstellungService(db).wirksam(
        tenant_id=tenant_id, kolonne_id=await _kolonne_id(db, current_user)
    )
    if von is None and bis is None:
        heute = date.today()
        # the default window follows the horizon but never exceeds the cap
        bis_tag, von_tag = heute + timedelta(days=min(horizont, 92)), heute
    else:
        von_tag, bis_tag = standard_fenster(von, bis, tage=horizont)

    grenze = datetime.now(timezone.utc) + timedelta(days=horizont)
    termine = await PlanungAbfrageService(db).meine_termine(
        tenant_id=tenant_id,
        mitarbeiter_id=current_user.user_id,
        von=von_tag,
        bis=bis_tag,
        sichtbar_bis=grenze,
    )
    return [termin_out(termin) for termin in termine]


@router.post("/meine-termine/{eintrag_id}/bestaetigen", response_model=TerminOut)
@limiter.limit(RATE_LIMITS["update"])
async def termin_bestaetigen(
    request: Request,
    eintrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Only the employee's own entry, only from freigegeben."""
    abfrage = PlanungAbfrageService(db)
    eintrag = await abfrage.eigener_termin(
        tenant_id=tenant_id, mitarbeiter_id=current_user.user_id, eintrag_id=eintrag_id
    )
    if eintrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Termin not found")
    if eintrag.status != "freigegeben":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Nur freigegebene Termine lassen sich bestätigen",
        )
    try:
        eintrag, _ = await PlanungEintragService(db).status_aendern(
            tenant_id=tenant_id,
            eintrag=eintrag,
            data=TerminStatusIn(status="bestaetigt"),
            force=False,
            user_id=current_user.user_id,
            aktion="planung_eintrag_bestaetigt",
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return termin_out(eintrag)


@router.get("/horizont", response_model=HorizontOut)
@limiter.limit(RATE_LIMITS["history"])
async def horizont(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    tage = await PlanungEinstellungService(db).wirksam(
        tenant_id=tenant_id, kolonne_id=await _kolonne_id(db, current_user)
    )
    return {"sichtbarkeits_horizont_tage": tage, "sichtbar_bis": sichtbar_bis_iso(tage)}
