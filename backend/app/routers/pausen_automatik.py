"""
TimeStamps Backend - Pausenautomatik Router (MS 13), /api/v1/pausen-automatik

Settings for the tenant admin; preview (writes nothing) and run for the
backoffice. The run documents the statutory break of closed shifts as marked
manual pauses - it never touches a shift that already has enough break.
"""
import uuid
from datetime import date, datetime, timedelta, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
    require_tenant_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.pausen_automatik import (
    PausenEinstellungen,
    PausenEinstellungenPut,
    PausenErgebnis,
    PausenLaufRequest,
)
from app.services.pausen_automatik_service import PausenAutomatikService, PausenUngueltig
from app.utils.schichtpaarung import LOKALE_ZEITZONE

logger = structlog.get_logger()

router = APIRouter(prefix="/pausen-automatik", tags=["Pausenautomatik (MS 13)"])


def _audit_kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


def _zeitraum(data: PausenLaufRequest) -> tuple[date, date]:
    """Without a period: yesterday to today (local time)."""
    heute = datetime.now(timezone.utc).astimezone(LOKALE_ZEITZONE).date()
    von = data.von or heute - timedelta(days=1)
    bis = data.bis or heute
    return von, bis


@router.get("/einstellungen", response_model=PausenEinstellungen)
@limiter.limit(RATE_LIMITS["history"])
async def einstellungen_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await PausenAutomatikService(db).einstellungen(tenant_id)


@router.put("/einstellungen", response_model=PausenEinstellungen)
@limiter.limit(RATE_LIMITS["update"])
async def einstellungen_speichern(
    request: Request,
    data: PausenEinstellungenPut,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Activates the automation and stores duration, placement and fixed time."""
    try:
        view = await PausenAutomatikService(db).speichere_einstellungen(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            **_audit_kontext(request),
        )
        await db.commit()
    except PausenUngueltig as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": exc.message})
    except Exception:
        await db.rollback()
        logger.error("pausen_automatik_einstellungen_failed", tenant_id=str(tenant_id))
        raise
    return view


@router.post("/vorschau", response_model=PausenErgebnis)
@limiter.limit(RATE_LIMITS["report_generate"])
async def vorschau(
    request: Request,
    data: PausenLaufRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """What the run would add - without writing anything."""
    von, bis = _zeitraum(data)
    try:
        ergebnis = await PausenAutomatikService(db).ergaenze_fuer_zeitraum(
            tenant_id=tenant_id,
            user_ids=[data.user_id] if data.user_id else None,
            von=von,
            bis=bis,
            trockenlauf=True,
        )
        await db.rollback()
    except PausenUngueltig as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": exc.message})
    return ergebnis


@router.post("/ausfuehren", response_model=PausenErgebnis)
@limiter.limit(RATE_LIMITS["report_generate"])
async def ausfuehren(
    request: Request,
    data: PausenLaufRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Writes the missing breaks of the period as manual, audited pause pairs."""
    von, bis = _zeitraum(data)
    try:
        ergebnis = await PausenAutomatikService(db).ergaenze_fuer_zeitraum(
            tenant_id=tenant_id,
            user_ids=[data.user_id] if data.user_id else None,
            von=von,
            bis=bis,
            ausloeser_user_id=current_user.user_id,
            trockenlauf=False,
        )
        await db.commit()
    except PausenUngueltig as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": exc.message})
    except Exception:
        await db.rollback()
        logger.error("pausen_automatik_ausfuehren_failed", tenant_id=str(tenant_id))
        raise
    return ergebnis
