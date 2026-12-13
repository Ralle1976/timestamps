"""Bidirectional Employee/Order Workplans API (Wave 4 / Wave 3C Split)."""
from __future__ import annotations

from datetime import date
import re
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import AwareDatetime, BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_planer,
    require_planer_oder_backoffice,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.planung_eintrag import PlanStatus
from app.services import arbeitsplaene_service as svc

router = APIRouter(prefix="/arbeitsplaene", tags=["Arbeitspläne"])

_SLUG_RE = re.compile(r"^[a-zA-Z0-9\-_.]+$")


class WorkplanSlotIn(BaseModel):
    id: Optional[UUID] = None
    titel: str = Field(..., min_length=1, max_length=200)
    start: AwareDatetime
    ende: AwareDatetime
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    status: PlanStatus = PlanStatus.ENTWURF
    notiz: Optional[str] = Field(None, max_length=2000)
    ausnahme_grund: Optional[str] = Field(None, max_length=500)


class WorkplanPutRequest(BaseModel):
    eintraege: List[WorkplanSlotIn] = Field(..., min_length=1, max_length=100)
    grund: Optional[str] = Field(None, max_length=500)
    force: bool = False


class AuftragWorkplanPutRequest(BaseModel):
    mitarbeiter_ids: List[UUID] = Field(..., min_length=1, max_length=100)
    titel: str = Field(..., min_length=1, max_length=200)
    start: AwareDatetime
    ende: AwareDatetime
    kolonne_id: Optional[UUID] = None
    status: PlanStatus = PlanStatus.ENTWURF
    notiz: Optional[str] = Field(None, max_length=2000)
    grund: Optional[str] = Field(None, max_length=500)
    force: bool = False


class WorkplanSyncItem(BaseModel):
    extern_id: str = Field(..., min_length=1, max_length=120)
    mitarbeiter_id: UUID
    titel: str = Field(..., min_length=1, max_length=200)
    start: AwareDatetime
    ende: AwareDatetime
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    status: PlanStatus = PlanStatus.FREIGEGEBEN
    notiz: Optional[str] = Field(None, max_length=2000)


class WorkplanSyncRequest(BaseModel):
    extern_quelle: str = Field(..., min_length=1, max_length=50)
    eintraege: List[WorkplanSyncItem] = Field(..., min_length=1, max_length=500)

    @field_validator("extern_quelle")
    @classmethod
    def _validate_quelle(cls, value: str) -> str:
        if not _SLUG_RE.match(value):
            raise ValueError("extern_quelle darf nur Buchstaben, Zahlen, '-', '_' und '.' enthalten")
        return value


@router.get("/mitarbeiter/{mitarbeiter_id}")
@limiter.limit(RATE_LIMITS["history"])
async def get_mitarbeiter_arbeitsplan(
    request: Request,
    mitarbeiter_id: UUID,
    von_datum: date = Query(...),
    bis_datum: date = Query(...),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Employee workplan: scheduled slots, Schichtplan/time-model target hours, and absences."""
    return await svc.build_mitarbeiter_arbeitsplan(
        db,
        current_user=current_user,
        tenant_id=tenant_id,
        mitarbeiter_id=mitarbeiter_id,
        von_datum=von_datum,
        bis_datum=bis_datum,
    )


@router.get("/auftraege/{auftrag_id}")
@limiter.limit(RATE_LIMITS["history"])
async def get_auftrag_arbeitsplan(
    request: Request,
    auftrag_id: UUID,
    von_datum: date = Query(...),
    bis_datum: date = Query(...),
    current_user: TokenPayload = Depends(require_planer_oder_backoffice),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Order workplan: assigned employees, planned hours, crew and schedule slots."""
    return await svc.build_auftrag_arbeitsplan(
        db,
        current_user=current_user,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        von_datum=von_datum,
        bis_datum=bis_datum,
    )


@router.put("/mitarbeiter/{mitarbeiter_id}")
@limiter.limit(RATE_LIMITS["update"])
async def upsert_mitarbeiter_arbeitsplan(
    request: Request,
    mitarbeiter_id: UUID,
    data: WorkplanPutRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Upsert planned workplan slots with RBAC, conflict check and atomic GoBD audit."""
    return await svc.upsert_mitarbeiter_slots(
        db,
        current_user=current_user,
        tenant_id=tenant_id,
        mitarbeiter_id=mitarbeiter_id,
        data=data,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )


@router.put("/auftraege/{auftrag_id}")
@limiter.limit(RATE_LIMITS["update"])
async def upsert_auftrag_arbeitsplan(
    request: Request,
    auftrag_id: UUID,
    data: AuftragWorkplanPutRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Plan assignment for an order with per-employee department RBAC, conflict check and GoBD audit."""
    return await svc.upsert_auftrag_slot(
        db,
        current_user=current_user,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        data=data,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )


@router.post("/sync")
@limiter.limit(RATE_LIMITS["create"])
async def sync_arbeitsplaene(
    request: Request,
    data: WorkplanSyncRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Idempotent bidirectional workplan push/sync for ERP/external scheduling systems."""
    return await svc.sync_workplan_items(
        db,
        current_user=current_user,
        tenant_id=tenant_id,
        data=data,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
