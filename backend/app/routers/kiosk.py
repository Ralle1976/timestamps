"""
TimeStamps Backend - Kiosk Terminal Router (MS 13), /api/v1/kiosk

Tokenless paths for the shared wall device: the device has no user login, so
these routes are in PUBLIC_PATHS and carry PUBLIC_TAG. After the PIN/badge
check the terminal holds a five-minute kiosk token that opens nothing else
(get_kiosk_session).

The tenant is part of the body of /session - the device knows which company it
stands in; everything else follows from the token.
"""

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.kiosk_auth import KIOSK_TOKEN_EXPIRES_IN, get_kiosk_session
from app.core.limiter import limiter
from app.core.public_paths import PUBLIC_TAG
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.schemas.kiosk import (
    KioskAuftrag,
    KioskSessionRequest,
    KioskSessionResponse,
    KioskStatusResponse,
    KioskStempelRequest,
    KioskStempelResponse,
)
from app.services.kiosk_service import KioskFehler, KioskService, mitarbeiter_kurz
from app.services.kiosk_terminal_service import KioskTerminalService
from app.services.mitarbeiter_foto_service import load_mitarbeiter_foto

logger = structlog.get_logger()

router = APIRouter(prefix="/kiosk", tags=["Kiosk-Terminal (MS 13)"])


def _http(exc: KioskFehler) -> HTTPException:
    return HTTPException(exc.status_code, detail={"message": exc.message, **exc.details})


def _kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


@router.post("/session", response_model=KioskSessionResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["kiosk_login"])
async def session_oeffnen(
    request: Request,
    data: KioskSessionRequest,
    db: AsyncSession = Depends(get_db),
):
    """PIN or badge against the tenant's accesses; 429 while the login lock runs."""
    pin = data.pin.get_secret_value() if data.pin is not None else None
    badge = data.badge.get_secret_value() if data.badge is not None else None
    try:
        mitarbeiter, token = await KioskService(db).oeffne_session(
            data.tenant_id, pin=pin, badge=badge
        )
    except KioskFehler as exc:
        raise _http(exc)
    return KioskSessionResponse(
        token=token,
        expires_in=KIOSK_TOKEN_EXPIRES_IN,
        mitarbeiter=mitarbeiter_kurz(mitarbeiter),
    )


@router.get("/status", response_model=KioskStatusResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["kiosk_stempeln"])
async def status_lesen(
    request: Request,
    mitarbeiter: Mitarbeiter = Depends(get_kiosk_session),
    db: AsyncSession = Depends(get_db),
):
    """Open shift, running break, last stamp and the legal next step."""
    return await KioskTerminalService(db).status(mitarbeiter)


@router.get("/auftraege", response_model=list[KioskAuftrag], tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["kiosk_stempeln"])
async def auftraege_lesen(
    request: Request,
    mitarbeiter: Mitarbeiter = Depends(get_kiosk_session),
    db: AsyncSession = Depends(get_db),
):
    """Active orders of the tenant for the order button (at most 200)."""
    return await KioskTerminalService(db).auftraege(mitarbeiter.tenant_id)


@router.post("/stempeln", response_model=KioskStempelResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["kiosk_stempeln"])
async def stempeln(
    request: Request,
    data: KioskStempelRequest,
    mitarbeiter: Mitarbeiter = Depends(get_kiosk_session),
    db: AsyncSession = Depends(get_db),
):
    """Kommen/pause_start/pause_ende/gehen for the identified employee."""
    try:
        ergebnis = await KioskTerminalService(db).stempeln(
            mitarbeiter,
            typ=data.typ,
            auftrag_id=data.auftrag_id,
            **_kontext(request),
        )
    except KioskFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error(
            "kiosk_stempeln_failed",
            tenant_id=str(mitarbeiter.tenant_id),
            user_id=str(mitarbeiter.id),
        )
        raise
    return ergebnis


@router.get("/mitarbeiter/foto", tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["kiosk_stempeln"])
async def kiosk_eigenes_foto(
    request: Request,
    mitarbeiter: Mitarbeiter = Depends(get_kiosk_session),
):
    """Liefert ausschließlich das optionale Profilfoto des am Terminal angemeldeten Mitarbeiters."""
    raw = load_mitarbeiter_foto(getattr(mitarbeiter, "foto_storage_key", None))
    if not raw:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Kein Profilfoto hinterlegt")
    return Response(
        content=raw,
        media_type="image/webp",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/session", status_code=status.HTTP_204_NO_CONTENT, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["kiosk_stempeln"])
async def session_beenden(
    request: Request,
    mitarbeiter: Mitarbeiter = Depends(get_kiosk_session),
):
    """The terminal drops its token; the server holds no session state."""
    return Response(status_code=status.HTTP_204_NO_CONTENT)
