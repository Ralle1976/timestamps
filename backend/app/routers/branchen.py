"""
TimeStamps Backend - Branchen-Presets Router (MS 13), /api/v1/branchen

Catalog and effective settings for every signed-in user; choosing the preset
and overriding module flags is reserved to the tenant's role 'admin'
(require_tenant_admin). Presets are no security boundary - they only steer
the visible complexity of the UI, except for the live stamp (stempel_gate).
"""
import uuid

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.branchen import (
    BranchenEinstellungen,
    ModuleFlagsSetzenRequest,
    PresetKatalogResponse,
    PresetWaehlenRequest,
)
from app.services import branchen_presets
from app.services.branchen_presets import BranchenService, BranchenUngueltig

logger = structlog.get_logger()

router = APIRouter(prefix="/branchen", tags=["Branchen (MS 13)"])


def _audit_kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


@router.get("/presets", response_model=PresetKatalogResponse)
@limiter.limit(RATE_LIMITS["history"])
async def presets_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
):
    """Catalog: presets with their module matrix and the module labels."""
    return branchen_presets.katalog()


@router.get("/einstellungen", response_model=BranchenEinstellungen)
@limiter.limit(RATE_LIMITS["history"])
async def einstellungen_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Effective settings of the tenant. Without a settings row the default
    preset applies; reading never creates a row."""
    return await BranchenService(db).lesen(tenant_id=tenant_id)


@router.put("/preset", response_model=BranchenEinstellungen)
@limiter.limit(RATE_LIMITS["update"])
async def preset_waehlen(
    request: Request,
    data: PresetWaehlenRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Chooses the preset. Overrides are deleted, preset_gewaehlt_am is set."""
    try:
        response = await BranchenService(db).setze_preset(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            preset=data.preset,
            **_audit_kontext(request),
        )
        await db.commit()
    except BranchenUngueltig as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": exc.message})
    except Exception:
        await db.rollback()
        logger.error(
            "branchen_preset_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return response


@router.put("/flags", response_model=BranchenEinstellungen)
@limiter.limit(RATE_LIMITS["update"])
async def flags_setzen(
    request: Request,
    data: ModuleFlagsSetzenRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Overrides single module flags (partial). Unknown keys are rejected with 422."""
    try:
        response = await BranchenService(db).setze_flags(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            flags=data.flags,
            **_audit_kontext(request),
        )
        await db.commit()
    except BranchenUngueltig as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": exc.message})
    except Exception:
        await db.rollback()
        logger.error(
            "branchen_flags_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return response
