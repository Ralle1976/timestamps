"""
TimeStamps Backend - Cockpit Router (MS 11)

GET /cockpit/kpi — die Kennzahlen des Verwaltungs-Cockpits in einem Abruf.

Der Cockpit ist die Startroute aller Verwaltungsrollen (admin, projektleiter,
sachbearbeiter_lohn, pruefer_readonly). Er bleibt deshalb ueber require_backoffice
offen, nicht nur fuer Admins — der Zugriff ist mandant- und rollengebunden.
"""
import uuid

import structlog
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    require_backoffice,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.cockpit import CockpitKpiResponse
from app.services.cockpit_service import cockpit_kpi

logger = structlog.get_logger()

router = APIRouter(prefix="/cockpit", tags=["Cockpit"])


@router.get("/kpi", response_model=CockpitKpiResponse)
@limiter.limit(RATE_LIMITS["cockpit"])  # Max 30 requests/minute
async def kpi(
    request: Request,
    current_user: TokenPayload = Depends(require_backoffice),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Live-Kennzahlen des Backoffice-Cockpits.

    Alle Werte sind tenant-scoped und stammen aus einem Moment. Kennzahlen,
    die nicht berechenbar waren, stehen in ``fehler`` — die Antwort faellt
    trotzdem nicht aus.
    """
    logger.info(
        "cockpit_kpi",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
    )
    return await cockpit_kpi(
        db,
        tenant_id,
        user_id=current_user.user_id,
        rolle=current_user.mitarbeiter.rolle if current_user.mitarbeiter else None,
    )
