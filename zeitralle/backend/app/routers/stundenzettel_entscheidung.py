"""
TimeStamps Backend - Stundenzettel-Entscheidungen (MS 13), /api/v1/stundenzettel

The backoffice's transitions of a submitted sheet: approve (four eyes),
return it to the owner with a reason, or cancel a whole approved sheet. They
sit in their own module so the employee routes stay readable; the shared error
mapping and commit discipline come from the main router.

Ordering in api.py: this router first - its paths all carry a /stundenzettel
prefix and never collide with /{bogen_id}.
"""
import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.stundenzettel import _workflow_aktion
from app.schemas.stundenzettel import (
    StundenzettelDetail,
    StundenzettelGrundRequest,
    StundenzettelNotizRequest,
)
from app.services.stundenzettel_workflow import StundenzettelWorkflow

router = APIRouter(prefix="/stundenzettel", tags=["Stundenzettel-Entscheidungen (MS 13)"])


@router.post("/{bogen_id}/freigeben", response_model=StundenzettelDetail)
@limiter.limit(RATE_LIMITS["update"])
async def freigeben(
    request: Request,
    bogen_id: uuid.UUID,
    data: StundenzettelNotizRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Approves a submitted sheet (four eyes) and recalculates the week."""
    return await _workflow_aktion(
        db, StundenzettelWorkflow(db).freigeben,
        tenant_id=tenant_id, bogen_id=bogen_id, user_id=current_user.user_id,
        request=request, notiz=data.notiz,
    )


@router.post("/{bogen_id}/zurueckgeben", response_model=StundenzettelDetail)
@limiter.limit(RATE_LIMITS["update"])
async def zurueckgeben(
    request: Request,
    bogen_id: uuid.UUID,
    data: StundenzettelGrundRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Returns a submitted sheet to its owner with a reason (>= 3 characters)."""
    return await _workflow_aktion(
        db, StundenzettelWorkflow(db).zurueckgeben,
        tenant_id=tenant_id, bogen_id=bogen_id, user_id=current_user.user_id,
        request=request, grund=data.grund,
    )


@router.post("/{bogen_id}/storno", response_model=StundenzettelDetail)
@limiter.limit(RATE_LIMITS["update"])
async def stornieren(
    request: Request,
    bogen_id: uuid.UUID,
    data: StundenzettelGrundRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Cancels a whole approved sheet with a reason and recalculates the week."""
    return await _workflow_aktion(
        db, StundenzettelWorkflow(db).stornieren,
        tenant_id=tenant_id, bogen_id=bogen_id, user_id=current_user.user_id,
        request=request, grund=data.grund,
    )
