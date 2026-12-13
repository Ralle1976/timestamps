"""
TimeStamps Backend - Vier-Augen-Freigaben (MS 4) - /api/v1/vier-augen

Anfordern -> entscheiden (zweite Person; DB-CHECK erzwingt fremd) ->
ausfuehren. Nur Mandanten-Admins: alle vier Aktionen betreffen GoBD-
kritische oder personenbezogene Daten.
"""
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    get_current_tenant_id,
    require_admin_oder_pruefer,
    require_tenant_admin,
    TokenPayload,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.schemas.vier_augen import (
    FreigabeAnfordern,
    FreigabeAusfuehrungResponse,
    FreigabeEntscheidung,
    FreigabeListeResponse,
    FreigabeResponse,
    VierAugenStatus,
)
from app.services import vier_augen_service
from app.services.vier_augen_service import (
    AktionUnbekannt,
    FreigabeAbgelaufen,
    FreigabeBereitsEntschieden,
    FreigabeNichtFreigegeben,
    FreigabeNichtGefunden,
    SelbstfreigabeVerboten,
)

router = APIRouter(prefix="/vier-augen", tags=["Vier-Augen"])


async def _namen_laden(db: AsyncSession, tenant_id: uuid.UUID, ids: set) -> dict:
    ids = {i for i in ids if i is not None}
    if not ids:
        return {}
    rows = (
        await db.scalars(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id.in_(ids)
            )
        )
    ).all()
    return {r.id: r for r in rows}


async def _freigabe_antwort(
    db: AsyncSession, tenant_id: uuid.UUID, freigabe
) -> FreigabeResponse:
    personen = await _namen_laden(
        db, tenant_id, {freigabe.angefordert_von, freigabe.freigegeben_von}
    )
    antrag = personen.get(freigabe.angefordert_von)
    freigeber = personen.get(freigabe.freigegeben_von)

    def _name(p) -> Optional[str]:
        if p is None:
            return None
        if p.vorname and p.nachname:
            return f"{p.vorname} {p.nachname}"
        return p.name

    return FreigabeResponse(
        id=freigabe.id,
        aktion=freigabe.aktion,
        ziel_referenz=freigabe.ziel_referenz,
        payload=freigabe.payload,
        grund=freigabe.grund,
        angefordert_von=freigabe.angefordert_von,
        freigegeben_von=freigabe.freigegeben_von,
        antragsteller_name=_name(antrag),
        freigeber_name=_name(freigeber),
        status=freigabe.status,
        ablehnungsgrund=freigabe.ablehnungsgrund,
        ausfuehrung_ergbnis=freigabe.ausfuehrung_ergbnis,
        angefordert_am=freigabe.angefordert_am,
        entschieden_am=freigabe.entschieden_am,
        ablauf_am=freigabe.ablauf_am,
    )


@router.post("/anfordern", response_model=FreigabeResponse,
             status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["update"])
async def freigabe_anfordern(
    request: Request,
    data: FreigabeAnfordern,
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    freigabe = await vier_augen_service.anfordern(
        db, current_user.tenant_id, current_user.user_id, data
    )
    await db.commit()
    return await _freigabe_antwort(db, current_user.tenant_id, freigabe)


@router.get("", response_model=FreigabeListeResponse)
@limiter.limit(RATE_LIMITS["history"])
async def freigaben_lesen(
    request: Request,
    nur_offen: bool = False,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    db: AsyncSession = Depends(get_db),
):
    rows = await vier_augen_service.auflisten(
        db, current_user.tenant_id, nur_offen
    )
    return FreigabeListeResponse(
        anforderungen=[
            await _freigabe_antwort(db, current_user.tenant_id, f) for f in rows
        ]
    )


@router.post("/{freigabe_id}/entscheiden", response_model=FreigabeResponse)
@limiter.limit(RATE_LIMITS["update"])
async def freigabe_entscheiden(
    request: Request,
    freigabe_id: uuid.UUID,
    data: FreigabeEntscheidung,
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        freigabe = await vier_augen_service.entscheiden(
            db, current_user.tenant_id, current_user.user_id,
            freigabe_id, data,
        )
        await db.commit()
    except FreigabeNichtGefunden:
        await db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Freigabe nicht gefunden")
    except SelbstfreigabeVerboten:
        await db.rollback()
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Selbstfreigabe ist verboten")
    except FreigabeBereitsEntschieden as f:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(f))
    except FreigabeAbgelaufen:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Anforderung ist abgelaufen")
    return await _freigabe_antwort(db, current_user.tenant_id, freigabe)


@router.post("/{freigabe_id}/ausfuehren", response_model=FreigabeAusfuehrungResponse)
@limiter.limit(RATE_LIMITS["update"])
async def freigabe_ausfuehren(
    request: Request,
    freigabe_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        freigabe, ergebnis = await vier_augen_service.ausfuehren(
            db, current_user.tenant_id, current_user.user_id, freigabe_id
        )
        await db.commit()
    except FreigabeNichtGefunden:
        await db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Freigabe nicht gefunden")
    except FreigabeNichtFreigegeben:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Ausfuehren erst nach Freigabe durch eine zweite Person",
        )
    except AktionUnbekannt as f:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(f))
    return FreigabeAusfuehrungResponse(
        freigabe=await _freigabe_antwort(db, current_user.tenant_id, freigabe),
        ergebnis=ergebnis,
    )
