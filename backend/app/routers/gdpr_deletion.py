"""TimeStamps Backend - GDPR/DSGVO Loeschantraege Router (Art. 17 DSGVO).

Ergänzt routers/gdpr.py um den Endpunkt-Lebenszyklus fuer Loesch- und
Pseudonymisierungsantraege auf Basis von GDPRDeletionService. Wegen HGB §257
werden Zeitbuchungen und Audit-Logs niemals geloescht, sondern der Mitarbeiter
pseudonymisiert.
"""
from typing import Literal, Optional
import uuid

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.services.gdpr_deletion import GDPRDeletionService

logger = structlog.get_logger()

router = APIRouter(prefix="/gdpr", tags=["GDPR/DSGVO"])


class DeletionRequestCreate(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500, description="Begründung des Löschantrags")


class DeletionApproveRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class DeletionRejectRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500, description="Pflichtbegründung nach Art. 17(3) DSGVO")


def _map_value_error(exc: ValueError) -> HTTPException:
    msg = str(exc)
    lowered = msg.lower()
    if "not found" in lowered:
        return HTTPException(status.HTTP_404_NOT_FOUND, detail=msg)
    if "already" in lowered:
        return HTTPException(status.HTTP_409_CONFLICT, detail=msg)
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail=msg)


@router.post("/deletion-requests", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_deletion_request(
    request: Request,
    data: DeletionRequestCreate,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Eigene DSGVO-Löschung (Pseudonymisierung) beantragen (Art. 17 DSGVO)."""
    service = GDPRDeletionService(db)
    try:
        created = await service.request_deletion(
            user_id=current_user.user_id,
            tenant_id=tenant_id,
            reason=data.reason.strip(),
        )
        await db.commit()
        return created
    except ValueError as exc:
        await db.rollback()
        raise _map_value_error(exc)


@router.get("/deletion-requests")
@limiter.limit(RATE_LIMITS["admin"])
async def list_deletion_requests(
    request: Request,
    status_filter: Optional[Literal["pending", "approved", "rejected"]] = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Alle DSGVO-Löschanträge des Mandanten auflisten (Admin only)."""
    items = await GDPRDeletionService(db).get_deletion_requests(
        tenant_id=tenant_id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "count": len(items)}


@router.get("/deletion-requests/{request_id}")
@limiter.limit(RATE_LIMITS["admin"])
async def get_deletion_request(
    request: Request,
    request_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Einzelnen DSGVO-Löschantrag abrufen (Admin only)."""
    row = await GDPRDeletionService(db).get_deletion_request(
        request_id=request_id,
        tenant_id=tenant_id,
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Deletion request not found")
    return row


@router.post("/deletion-requests/{request_id}/approve")
@limiter.limit(RATE_LIMITS["admin"])
async def approve_deletion_request(
    request: Request,
    request_id: uuid.UUID,
    data: Optional[DeletionApproveRequest] = None,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Löschantrag genehmigen und Pseudonymisierung ausführen (Admin only)."""
    service = GDPRDeletionService(db)
    try:
        result = await service.approve_deletion(
            request_id=request_id,
            admin_id=current_user.user_id,
            tenant_id=tenant_id,
            reason=data.reason if data else None,
        )
        await db.commit()
        return result
    except ValueError as exc:
        await db.rollback()
        raise _map_value_error(exc)


@router.post("/deletion-requests/{request_id}/reject")
@limiter.limit(RATE_LIMITS["admin"])
async def reject_deletion_request(
    request: Request,
    request_id: uuid.UUID,
    data: DeletionRejectRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Löschantrag mit Pflichtbegründung ablehnen (Art. 17(3) DSGVO, Admin only)."""
    service = GDPRDeletionService(db)
    try:
        result = await service.reject_deletion(
            request_id=request_id,
            admin_id=current_user.user_id,
            tenant_id=tenant_id,
            reason=data.reason.strip(),
        )
        await db.commit()
        return result
    except ValueError as exc:
        await db.rollback()
        raise _map_value_error(exc)
