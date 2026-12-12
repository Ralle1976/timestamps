"""
TimeStamps Backend - Data Breach Router
API Endpoints für DSGVO Art. 33/34 Data Breach Management.

Multi-Tenancy: tenant_id kommt IMMER aus dem JWT (get_current_tenant_id),
nie aus Request-Body oder URL. Alle Queries filtern auf tenant_id.

Auth: require_admin für alle Schreib-Operationen; require_admin_oder_pruefer
für Lesezugriffe (DSGVO Art. 33/34 Vorfallsdaten nicht für allgemeine Mitarbeiter).
"""
from datetime import datetime
from typing import List
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.core.auth import (
    get_current_tenant_id,
    require_admin,
    require_admin_oder_pruefer,
    TokenPayload,
)
from app.services.data_breach_service import DataBreachService
from app.schemas.data_breach import (
    DataBreachReportRequest,
    DataBreachResponse,
    RiskClassificationResponse,
    NotificationRequest,
    NotificationRecordResponse,
    RemediationRequest,
    RemediationLogResponse,
    BreachTimelineResponse,
    BreachListResponse,
    BreachSummaryResponse,
)

router = APIRouter(prefix="/data-breach", tags=["Data Breach (DSGVO)"])
logger = structlog.get_logger()


@router.post("/report", response_model=DataBreachResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["data_breach"])
async def report_breach(
    request: Request,
    breach_data: DataBreachReportRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Meldet eine neue Datenpanne gemäß DSGVO Art. 33.
    Startet automatisch die 72-Stunden-Frist.
    Admin-only (Meldung ist Compliance-relevant, keine Self-Service-Funktion).
    """
    service = DataBreachService(db)
    try:
        breach = await service.report_breach(
            tenant_id=tenant_id,
            description=breach_data.description,
            affected_data=breach_data.affected_data,
            detected_by=current_user.user_id,
            ip_adresse=None,
            user_agent=None,
        )
        return breach
    except Exception as e:
        await db.rollback()
        logger.warning("data_breach_report_failed", tenant_id=str(tenant_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Datenpannen-Meldung fehlgeschlagen",
        )


@router.get("/list", response_model=BreachListResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def list_breaches(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet alle Datenpannen für den aktuellen Tenant (Admin/Prüfer)."""
    service = DataBreachService(db)
    items = await service.list_breaches(
        tenant_id=tenant_id,
        limit=page_size,
        offset=(page - 1) * page_size,
    )
    total = len(items)  # Vereinfachte Zaehlung, ohne Count-Query

    now = datetime.utcnow()
    open_breaches = sum(
        1 for b in items if b.status not in ("CLOSED", "DOCUMENTED")
    )
    overdue = sum(
        1
        for b in items
        if b.notification_deadline and b.notification_deadline < now
    )

    return BreachListResponse(
        items=[
            BreachSummaryResponse(
                id=str(b.id),
                description=b.description,
                status=b.status,
                risk_level=b.risk_level,
                detection_timestamp=b.reported_at,
                is_overdue=bool(
                    b.notification_deadline and b.notification_deadline < now
                ),
            )
            for b in items
        ],
        total=total,
        open_breaches=open_breaches,
        overdue_breaches=overdue,
        page=page,
        page_size=page_size,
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
    try:
        breach = await service.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        return breach
    except HTTPException:
        raise
    except Exception as e:
        logger.warning("data_breach_get_failed", tenant_id=str(tenant_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Datenpanne konnte nicht geladen werden",
        )


@router.post("/{breach_id}/classify", response_model=RiskClassificationResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def classify_risk(
    request: Request,
    breach_id: UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Klassifiziert das Risiko einer Datenpanne (Art. 33(3)(a)). Admin-only."""
    service = DataBreachService(db)
    try:
        risk_level = await service.classify_risk(
            tenant_id=tenant_id,
            breach_id=breach_id,
            classified_by=current_user.user_id,
        )
        notification_required = await service.check_notification_required(
            tenant_id=tenant_id, breach_id=breach_id
        )
        breach = await service.repo.get(tenant_id=tenant_id, breach_id=breach_id)

        return RiskClassificationResponse(
            breach_id=str(breach_id),
            risk_level=risk_level,
            notification_required=notification_required,
            deadline_72h=breach.notification_deadline if breach else None,
        )
    except ValueError as e:
        logger.warning("data_breach_classify_failed", tenant_id=str(tenant_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Risiko-Klassifizierung fehlgeschlagen",
        )


@router.post("/{breach_id}/notify-authority", response_model=NotificationRecordResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def notify_authority(
    request: Request,
    breach_id: UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Benachrichtigt Aufsichtsbehörde (Art. 33). 72h-Frist. Admin-only."""
    service = DataBreachService(db)
    try:
        notification = await service.notify_authority(
            tenant_id=tenant_id,
            breach_id=breach_id,
            recipient_id=None,
            notified_by=current_user.user_id,
        )
        return notification
    except ValueError as e:
        logger.warning("data_breach_notify_authority_failed", tenant_id=str(tenant_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Behördenbenachrichtigung fehlgeschlagen",
        )


@router.post("/{breach_id}/notify-users", response_model=List[NotificationRecordResponse])
@limiter.limit(RATE_LIMITS["data_breach"])
async def notify_users(
    request: Request,
    breach_id: UUID,
    notification_data: NotificationRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Benachrichtigt betroffene Personen (Art. 34). Admin-only."""
    service = DataBreachService(db)
    try:
        if not notification_data.user_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="user_ids required",
            )
        notifications = await service.notify_affected_users(
            tenant_id=tenant_id,
            breach_id=breach_id,
            user_ids=notification_data.user_ids,
            notified_by=current_user.user_id,
        )
        return notifications
    except ValueError as e:
        logger.warning("data_breach_notify_users_failed", tenant_id=str(tenant_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Betroffenenbenachrichtigung fehlgeschlagen",
        )


@router.post("/{breach_id}/remediation", response_model=RemediationLogResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def document_remediation(
    request: Request,
    breach_id: UUID,
    remediation_data: RemediationRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Dokumentiert Remediations-Maßnahme (Art. 33(3)(d)). Admin-only."""
    service = DataBreachService(db)
    try:
        log = await service.document_remediation(
            tenant_id=tenant_id,
            breach_id=breach_id,
            action=remediation_data.action,
            details=remediation_data.details,
            actor=remediation_data.actor,
            performed_by=current_user.user_id,
        )
        return log
    except ValueError as e:
        logger.warning("data_breach_remediation_failed", tenant_id=str(tenant_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Remediations-Dokumentation fehlgeschlagen",
        )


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
    try:
        timeline = await service.get_breach_timeline(
            tenant_id=tenant_id, breach_id=breach_id
        )
        breach_status = await service.get_breach_status(
            tenant_id=tenant_id, breach_id=breach_id
        )
        return BreachTimelineResponse(
            breach_id=str(breach_id),
            events=timeline,
            total_events=len(timeline),
            current_status=breach_status,
        )
    except ValueError as e:
        logger.warning("data_breach_timeline_not_found", tenant_id=str(tenant_id), error=str(e))
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Datenpanne nicht gefunden")
