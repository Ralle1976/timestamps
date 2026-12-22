"""
TimeStamps Backend - Projekt-Stundenzettel Router (MS 13), /api/v1/stundenzettel

Weekly matrix order x Monday-Sunday for office and trust-based working time.
Drafts and submission belong to the owner (stamp permission); approval,
return and storno to the backoffice (admin/kolonnenfuehrer) with four eyes.
The customer evidence of an order is a PDF from approved rows only.

Route order matters: /inbox and /kundennachweis are declared before /{id}.
"""
import uuid
from datetime import date, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user, require_admin, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.stempel_gate import require_stempel_berechtigung
from app.db.database import get_db
from app.repositories.stundenzettel_repo import PositionEingabe
from app.schemas.stundenzettel import (
    StundenzettelAnlegenRequest,
    StundenzettelDetail,
    StundenzettelKopf,
    StundenzettelNotizRequest,
    StundenzettelPositionenRequest,
)
from app.services.stundennachweis_pdf import erzeuge_kundennachweis_pdf
from app.services.stundenzettel_regeln import StundenzettelFehler
from app.services.stundenzettel_service import StundenzettelService
from app.services.stundenzettel_workflow import StundenzettelWorkflow
from app.utils.download_headers import content_disposition
from app.utils.schichtpaarung import LOKALE_ZEITZONE
from datetime import datetime

logger = structlog.get_logger()

router = APIRouter(prefix="/stundenzettel", tags=["Stundenzettel (MS 13)"])


def _audit_kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


def _http(exc: StundenzettelFehler) -> HTTPException:
    return HTTPException(
        exc.status_code, detail={"message": exc.message, **exc.zusatz}
    )


async def _eigener_bogen(
    db: AsyncSession, tenant_id: uuid.UUID, bogen_id: uuid.UUID, user_id: uuid.UUID, *,
    admin: bool,
) -> None:
    """404 when the sheet is not of this tenant; 403 when a foreign employee
    tries to touch it (an admin may read and approve, never edit)."""
    try:
        bogen = await StundenzettelService(db).bogen_oder_404(tenant_id, bogen_id)
    except StundenzettelFehler as exc:
        raise _http(exc)
    if bogen.user_id != user_id and not admin:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={"message": "Dieser Stundenzettel gehört zu einem anderen Mitarbeiter."},
        )


@router.get("/", response_model=list[StundenzettelKopf])
@limiter.limit(RATE_LIMITS["history"])
async def liste(
    request: Request,
    jahr: int = Query(..., ge=2000, le=2100),
    user_id: Optional[uuid.UUID] = Query(default=None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    _stempel_gate: None = Depends(require_stempel_berechtigung),
    db: AsyncSession = Depends(get_db),
):
    """Sheets of the year. user_id only for admins; everyone else sees their own."""
    if user_id is not None and user_id != current_user.user_id:
        await require_admin(current_user)
    ziel = user_id or current_user.user_id
    return await StundenzettelService(db).liste(tenant_id=tenant_id, user_id=ziel, jahr=jahr)


@router.get("/inbox", response_model=list[StundenzettelKopf])
@limiter.limit(RATE_LIMITS["history"])
async def inbox(
    request: Request,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Submitted sheets waiting for approval, oldest first."""
    return await StundenzettelService(db).inbox(tenant_id=tenant_id)


@router.get("/kundennachweis")
@limiter.limit(RATE_LIMITS["export"])
async def kundennachweis(
    request: Request,
    auftrag_id: uuid.UUID = Query(...),
    von: date = Query(...),
    bis: date = Query(...),
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """PDF of the approved hours on one order; 404 without any."""
    try:
        daten = await StundenzettelService(db).kundennachweis(
            tenant_id=tenant_id, auftrag_id=auftrag_id, von=von, bis=bis
        )
    except StundenzettelFehler as exc:
        raise _http(exc)
    pdf = erzeuge_kundennachweis_pdf(daten, erstellt_am=datetime.now(LOKALE_ZEITZONE))
    dateiname = f"stundennachweis-{daten.auftrag_nummer or str(auftrag_id)[:8]}-{von}-{bis}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(dateiname)},
    )


@router.post("/", response_model=StundenzettelDetail, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def anlegen(
    request: Request,
    data: StundenzettelAnlegenRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    _stempel_gate: None = Depends(require_stempel_berechtigung),
    db: AsyncSession = Depends(get_db),
):
    """Creates the draft of one week (kw_start must be a Monday)."""
    try:
        detail = await StundenzettelService(db).anlegen(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            kw_start=data.kw_start,
            heute=datetime.now(timezone.utc).astimezone(LOKALE_ZEITZONE).date(),
            **_audit_kontext(request),
        )
        await db.commit()
    except StundenzettelFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error(
            "stundenzettel_anlegen_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return detail


@router.get("/{bogen_id}", response_model=StundenzettelDetail)
@limiter.limit(RATE_LIMITS["history"])
async def detail(
    request: Request,
    bogen_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Owner or backoffice."""
    ist_admin = current_user.mitarbeiter is not None and current_user.mitarbeiter.rolle in (
        "admin", "kolonnenführer",
    )
    await _eigener_bogen(db, tenant_id, bogen_id, current_user.user_id, admin=ist_admin)
    try:
        return await StundenzettelService(db).hole(tenant_id=tenant_id, bogen_id=bogen_id)
    except StundenzettelFehler as exc:
        raise _http(exc)


@router.put("/{bogen_id}/positionen", response_model=StundenzettelDetail)
@limiter.limit(RATE_LIMITS["update"])
async def positionen_setzen(
    request: Request,
    bogen_id: uuid.UUID,
    data: StundenzettelPositionenRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    _stempel_gate: None = Depends(require_stempel_berechtigung),
    db: AsyncSession = Depends(get_db),
):
    """Replaces the whole matrix of an own draft; hours of 0 are dropped."""
    await _eigener_bogen(db, tenant_id, bogen_id, current_user.user_id, admin=False)
    eingaben = [
        PositionEingabe(
            auftrag_id=position.auftrag_id,
            wochentag=position.wochentag,
            stunden=position.stunden,
            notiz=position.notiz,
        )
        for position in data.positionen
    ]
    try:
        detail = await StundenzettelService(db).setze_positionen(
            tenant_id=tenant_id,
            bogen_id=bogen_id,
            user_id=current_user.user_id,
            positionen=eingaben,
            **_audit_kontext(request),
        )
        await db.commit()
    except StundenzettelFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error(
            "stundenzettel_positionen_failed",
            tenant_id=str(tenant_id),
            bogen_id=str(bogen_id),
        )
        raise
    return detail


@router.post("/{bogen_id}/abgeben", response_model=StundenzettelDetail)
@limiter.limit(RATE_LIMITS["update"])
async def abgeben(
    request: Request,
    bogen_id: uuid.UUID,
    data: StundenzettelNotizRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    _stempel_gate: None = Depends(require_stempel_berechtigung),
    db: AsyncSession = Depends(get_db),
):
    await _eigener_bogen(db, tenant_id, bogen_id, current_user.user_id, admin=False)
    try:
        detail = await StundenzettelWorkflow(db).abgeben(
            tenant_id=tenant_id,
            bogen_id=bogen_id,
            user_id=current_user.user_id,
            notiz=data.notiz,
            **_audit_kontext(request),
        )
        await db.commit()
    except StundenzettelFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("stundenzettel_abgeben_failed", bogen_id=str(bogen_id))
        raise
    return detail


async def _workflow_aktion(db, aktion, *, tenant_id, bogen_id, user_id, request, **kwargs):
    """Runs an approval transition, maps domain errors and commits once.
    Used by the decision router (stundenzettel_entscheidung)."""
    try:
        detail = await aktion(
            tenant_id=tenant_id,
            bogen_id=bogen_id,
            user_id=user_id,
            **_audit_kontext(request),
            **kwargs,
        )
        await db.commit()
    except StundenzettelFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("stundenzettel_workflow_failed", bogen_id=str(bogen_id))
        raise
    return detail
