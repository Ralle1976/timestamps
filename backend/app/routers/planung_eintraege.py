"""
TimeStamps Backend - Planung: Termine, Konflikte, Kapazität (MS 9)

/api/v1/planung/eintraege|konflikte|kapazitaet - the planning board. Planner
only. A draft is always saved; any other status answers a blocking conflict
with 409 unless force=true (which the audit log records).
"""
import uuid
from dataclasses import asdict
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, require_planer, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.routers.planung_common import PLANUNG_FEHLER, als_http_fehler, audit_kontext, fenster
from app.schemas.planung_eintrag import (
    KapazitaetOut,
    KonfliktOut,
    TerminAntwort,
    TerminErsetzenIn,
    TerminIn,
    TerminOut,
    TerminPatch,
    TerminStatusIn,
)
from app.schemas.planung_ressource import RessourceOut
from app.services.planung_abfrage_service import PlanungAbfrageService
from app.services.planung_eintrag_service import PlanungEintragService
from app.services.planung_ersatz_service import PlanungErsatzService
from app.services.planung_kapazitaet_service import PlanungKapazitaetService
from app.services.planung_mapping import konflikt_out, ressource_out, termin_out

router = APIRouter(prefix="/planung", tags=["Planung"])


async def _eintrag_oder_404(db: AsyncSession, tenant_id: uuid.UUID, eintrag_id: uuid.UUID):
    eintrag = await PlanEintragRepo(db).get(tenant_id=tenant_id, eintrag_id=eintrag_id)
    if eintrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Termin not found")
    return eintrag


def _antwort(eintrag, konflikte, weitere=(), hinweise=()) -> dict:
    return {
        "eintrag": termin_out(eintrag),
        "konflikte": [konflikt_out(k) for k in konflikte],
        "weitere": [termin_out(weitere_eintrag) for weitere_eintrag in weitere],
        "hinweise": list(hinweise),
    }


def _ids(verkettet: Optional[str]) -> Optional[List[uuid.UUID]]:
    """Comma-separated resource ids (frontend sends a list joined by commas)."""
    if not verkettet:
        return None
    try:
        return [uuid.UUID(teil) for teil in verkettet.split(",") if teil.strip()]
    except ValueError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail="ressourcen_ids enthält keine gültige ID"
        )


@router.get("/eintraege", response_model=List[TerminOut])
@limiter.limit(RATE_LIMITS["history"])
async def eintraege_liste(
    request: Request,
    von: datetime = Query(...),
    bis: datetime = Query(...),
    kolonne_id: Optional[uuid.UUID] = Query(None),
    auftrag_id: Optional[uuid.UUID] = Query(None),
    ressource_id: Optional[uuid.UUID] = Query(None),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    von_tag, bis_tag = fenster(von, bis)
    eintraege = await PlanungAbfrageService(db).eintraege(
        tenant_id=tenant_id,
        von=von_tag,
        bis=bis_tag,
        kolonne_id=kolonne_id,
        auftrag_id=auftrag_id,
        ressource_id=ressource_id,
    )
    return [termin_out(eintrag) for eintrag in eintraege]


@router.post("/eintraege", response_model=TerminAntwort, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def eintrag_anlegen(
    request: Request,
    data: TerminIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        eintrag, weitere, konflikte, hinweise = await PlanungEintragService(db).anlegen(
            tenant_id=tenant_id,
            data=data,
            created_by=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return _antwort(eintrag, konflikte, weitere, hinweise)


@router.get("/eintraege/{eintrag_id}", response_model=TerminOut)
@limiter.limit(RATE_LIMITS["history"])
async def eintrag_lesen(
    request: Request,
    eintrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    eintrag = await _eintrag_oder_404(db, tenant_id, eintrag_id)
    return termin_out(eintrag)


@router.patch("/eintraege/{eintrag_id}", response_model=TerminAntwort)
@limiter.limit(RATE_LIMITS["update"])
async def eintrag_aendern(
    request: Request,
    eintrag_id: uuid.UUID,
    data: TerminPatch,
    force: bool = Query(False),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    eintrag = await _eintrag_oder_404(db, tenant_id, eintrag_id)
    try:
        eintrag, konflikte = await PlanungEintragService(db).aendern(
            tenant_id=tenant_id,
            eintrag=eintrag,
            data=data,
            force=force,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return _antwort(eintrag, konflikte)


@router.post("/eintraege/{eintrag_id}/status", response_model=TerminAntwort)
@limiter.limit(RATE_LIMITS["update"])
async def eintrag_status(
    request: Request,
    eintrag_id: uuid.UUID,
    data: TerminStatusIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    eintrag = await _eintrag_oder_404(db, tenant_id, eintrag_id)
    try:
        eintrag, konflikte = await PlanungEintragService(db).status_aendern(
            tenant_id=tenant_id,
            eintrag=eintrag,
            data=data,
            force=data.force,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return _antwort(eintrag, konflikte)


@router.post("/eintraege/{eintrag_id}/ersetzen", response_model=TerminAntwort)
@limiter.limit(RATE_LIMITS["update"])
async def eintrag_ersetzen(
    request: Request,
    eintrag_id: uuid.UUID,
    data: TerminErsetzenIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    eintrag = await _eintrag_oder_404(db, tenant_id, eintrag_id)
    try:
        eintrag, konflikte = await PlanungEintragService(db).ersetzen(
            tenant_id=tenant_id,
            eintrag=eintrag,
            ressource_id=data.ressource_id,
            ersatz_ressource_id=data.ersatz_ressource_id,
            force=data.force,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return _antwort(eintrag, konflikte)


@router.get("/eintraege/{eintrag_id}/konflikte", response_model=List[KonfliktOut])
@limiter.limit(RATE_LIMITS["history"])
async def eintrag_konflikte(
    request: Request,
    eintrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    eintrag = await _eintrag_oder_404(db, tenant_id, eintrag_id)
    konflikte = await PlanungEintragService(db).konflikte(tenant_id=tenant_id, eintrag=eintrag)
    return [konflikt_out(k) for k in konflikte]


@router.get("/eintraege/{eintrag_id}/ersatz", response_model=List[RessourceOut])
@limiter.limit(RATE_LIMITS["history"])
async def eintrag_ersatz(
    request: Request,
    eintrag_id: uuid.UUID,
    ressource_id: uuid.UUID = Query(...),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    eintrag = await _eintrag_oder_404(db, tenant_id, eintrag_id)
    try:
        kandidaten = await PlanungErsatzService(db).vorschlaege(
            tenant_id=tenant_id, eintrag=eintrag, ressource_id=ressource_id
        )
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    return [ressource_out(ressource) for ressource in kandidaten]


@router.get("/konflikte", response_model=List[KonfliktOut])
@limiter.limit(RATE_LIMITS["history"])
async def konflikte_liste(
    request: Request,
    von: datetime = Query(...),
    bis: datetime = Query(...),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    von_tag, bis_tag = fenster(von, bis)
    konflikte = await PlanungAbfrageService(db).konflikte(
        tenant_id=tenant_id, von=von_tag, bis=bis_tag
    )
    return [konflikt_out(k) for k in konflikte]


@router.get("/kapazitaet", response_model=KapazitaetOut)
@limiter.limit(RATE_LIMITS["history"])
async def kapazitaet(
    request: Request,
    von: datetime = Query(...),
    bis: datetime = Query(...),
    kolonne_id: Optional[uuid.UUID] = Query(None),
    ressource_ids: Optional[str] = Query(None),
    mitarbeiter_anzahl: Optional[int] = Query(None, ge=0, le=1000),
    maschinen_anzahl: Optional[int] = Query(None, ge=0, le=1000),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    von_tag, bis_tag = fenster(von, bis)
    kapazitaet = await PlanungKapazitaetService(db).kapazitaet(
        tenant_id=tenant_id,
        von=von_tag,
        bis=bis_tag,
        kolonne_id=kolonne_id,
        ressourcen_ids=_ids(ressource_ids),
        mitarbeiter_anzahl=mitarbeiter_anzahl,
        maschinen_anzahl=maschinen_anzahl,
    )
    return asdict(kapazitaet)
