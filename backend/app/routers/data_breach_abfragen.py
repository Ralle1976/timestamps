"""
TimeStamps Backend - Data Breach Router, Abfragen

Liest das Datenpannen-Register (DSGVO Art. 33/34): Liste, Detail und Zeitachse.
Die Schreibwege stehen in data_breach.py.

Multi-Tenancy: tenant_id kommt IMMER aus dem JWT (get_current_tenant_id),
nie aus Request-Body oder URL. Alle Queries filtern auf tenant_id.

Auth: require_admin_oder_pruefer (Vorfallsdaten sind nicht für allgemeine
Mitarbeiter). Jede Route rollt bei einem Fehler über die Fehlerkarte zurück.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    require_admin_oder_pruefer,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.data_breach_fehlerkarte import abgesichert
from app.schemas.data_breach import (
    BreachListResponse,
    BreachStatus,
    BreachTimelineResponse,
    DataBreachResponse,
    breach_summary_response,
    data_breach_response,
    status_lesen,
    zeitachse,
)
from app.services.data_breach_service import DataBreachService

router = APIRouter(prefix="/data-breach", tags=["Data Breach (DSGVO)"])


@router.get("/list", response_model=BreachListResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def list_breaches(
    request: Request,
    status_filter: Optional[BreachStatus] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet die Datenpannen des Mandanten, neueste zuerst (Admin/Prüfer).

    Die Zähler gehen über alle Seiten: total gilt unter dem Filter, offene
    und überfällige zählen das ganze Register.
    """
    service = DataBreachService(db)
    filter_status = status_filter.value if status_filter else None
    async with abgesichert(db, aktion="data_breach_list_failed", fehler="Liste konnte nicht geladen werden"):
        items = await service.list_breaches(
            tenant_id=tenant_id, status=filter_status, limit=page_size, offset=(page - 1) * page_size
        )
        zaehler = await service.zaehlen(tenant_id=tenant_id, status=filter_status)
    jetzt = datetime.now(timezone.utc)
    return BreachListResponse(
        items=[breach_summary_response(breach, jetzt) for breach in items],
        page=page,
        page_size=page_size,
        **zaehler,
    )


@router.get("/{breach_id}", response_model=DataBreachResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def get_breach(
    request: Request,
    breach_id: UUID,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Ruft die Details einer Datenpanne ab (Admin/Prüfer, nur eigener Tenant)."""
    service = DataBreachService(db)
    async with abgesichert(db, aktion="data_breach_get_failed", fehler="Datenpanne konnte nicht geladen werden"):
        breach = await service.get_breach(tenant_id=tenant_id, breach_id=breach_id)
    return data_breach_response(breach)


@router.get("/{breach_id}/timeline", response_model=BreachTimelineResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def get_timeline(
    request: Request,
    breach_id: UUID,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Ruft die vollständige Timeline einer Datenpanne ab (Admin/Prüfer)."""
    service = DataBreachService(db)
    async with abgesichert(db, aktion="data_breach_timeline_failed", fehler="Zeitachse konnte nicht geladen werden"):
        breach = await service.get_breach(tenant_id=tenant_id, breach_id=breach_id)
    ereignisse = zeitachse(breach)
    return BreachTimelineResponse(
        breach_id=str(breach_id),
        events=ereignisse,
        total_events=len(ereignisse),
        current_status=status_lesen(breach.status),
    )
