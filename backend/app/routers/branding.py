"""TimeStamps Backend - Mandanten-Branding / UI-Theme Leseroute (/api/v1/branding).

Jeder authentifizierte Benutzer des Mandanten darf das aktive Theme seines
Mandanten abrufen; Aenderungen erfolgen ausschliesslich ueber /settings/branding
mit Admin-Rechten.
"""
import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.settings import BrandingSettingsResponse
from app.services.branding_service import lese_branding

router = APIRouter(tags=["Branding"])


@router.get("/branding", response_model=BrandingSettingsResponse)
@limiter.limit(RATE_LIMITS["history"])
async def branding_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktives Mandanten-Branding inklusive verfuegbarer Presets fuer alle Mandanten-Nutzer."""
    return await lese_branding(db, tenant_id)
