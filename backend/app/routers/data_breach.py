"""
TimeStamps Backend - Data Breach Router, Schreibwege
API Endpoints für DSGVO Art. 33/34 Data Breach Management: melden, einstufen,
Behörde und Betroffene informieren, Maßnahmen dokumentieren, abschließen.
Die Abfragen (Liste, Detail, Zeitachse) stehen in data_breach_abfragen.py.

Multi-Tenancy: tenant_id kommt IMMER aus dem JWT (get_current_tenant_id),
nie aus Request-Body oder URL. Alle Queries filtern auf tenant_id.

Auth: require_admin für jede Schreib-Operation (Compliance-relevant, keine
Self-Service-Funktion).

Jede Schreibroute committet selbst. Die Antwort wird erst gebaut, wenn der
Service ohne Fehler lief - und außerhalb der Fehlerkarte: ein Fehler der
Antwortabbildung darf nicht als Fachfehler (404/409/400) durchgehen.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_admin
from app.core.identity import assert_mitarbeiter_im_mandanten
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.data_breach_fehlerkarte import abgesichert
from app.schemas.data_breach import (
    AuthorityNotificationRequest,
    ClosureRequest,
    DataBreachReportRequest,
    DataBreachResponse,
    NotificationRecordResponse,
    NotificationRequest,
    RemediationLogResponse,
    RemediationRequest,
    RiskClassificationRequest,
    RiskClassificationResponse,
    data_breach_response,
    risk_classification_response,
)
from app.services.data_breach_service import DataBreachService, Herkunft

router = APIRouter(prefix="/data-breach", tags=["Data Breach (DSGVO)"])


def _herkunft(request: Request) -> Herkunft:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
    }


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
    async with abgesichert(db, aktion="data_breach_report_failed", fehler="Datenpannen-Meldung fehlgeschlagen"):
        breach = await service.report_breach(
            tenant_id=tenant_id,
            description=breach_data.description,
            affected_data=breach_data.affected_data,
            gemeldet_von=current_user.user_id,
            estimated_affected_users=breach_data.estimated_affected_users,
            entdeckt_durch=breach_data.detected_by,
            herkunft=_herkunft(request),
        )
    antwort = data_breach_response(breach)
    await db.commit()
    return antwort


@router.post("/{breach_id}/classify", response_model=RiskClassificationResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def classify_risk(
    request: Request,
    breach_id: UUID,
    klassifikation: Optional[RiskClassificationRequest] = None,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Klassifiziert das Risiko einer Datenpanne (Art. 33(3)(a)). Admin-only."""
    service = DataBreachService(db)
    async with abgesichert(db, aktion="data_breach_classify_failed", fehler="Risiko-Klassifizierung fehlgeschlagen"):
        breach = await service.classify_risk(
            tenant_id=tenant_id,
            breach_id=breach_id,
            classified_by=current_user.user_id,
            risk_factors=klassifikation.risk_factors if klassifikation else None,
            justification=klassifikation.justification if klassifikation else None,
            herkunft=_herkunft(request),
        )
    antwort = risk_classification_response(breach)
    await db.commit()
    return antwort


@router.post("/{breach_id}/notify-authority", response_model=NotificationRecordResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def notify_authority(
    request: Request,
    breach_id: UUID,
    meldung: Optional[AuthorityNotificationRequest] = None,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Vermerkt die Meldung an die Aufsichtsbehörde (Art. 33). Admin-only."""
    service = DataBreachService(db)
    async with abgesichert(
        db, aktion="data_breach_notify_authority_failed", fehler="Behördenbenachrichtigung fehlgeschlagen"
    ):
        eintrag = await service.notify_authority(
            tenant_id=tenant_id,
            breach_id=breach_id,
            notified_by=current_user.user_id,
            recipient_id=meldung.authority_name if meldung else None,
            herkunft=_herkunft(request),
        )
    antwort = NotificationRecordResponse.model_validate(eintrag)
    await db.commit()
    return antwort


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
    """Benachrichtigt betroffene Personen per E-Mail (Art. 34). Admin-only.

    Gate S: user_ids müssen zum Mandanten gehören (assert_mitarbeiter_im_mandanten).
    """
    service = DataBreachService(db)
    async with abgesichert(
        db, aktion="data_breach_notify_users_failed", fehler="Betroffenenbenachrichtigung fehlgeschlagen"
    ):
        if not notification_data.user_ids:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="user_ids required")
        # Gate S: jede Kennung muss im Mandanten existieren; das Wörterbuch fasst Duplikate zusammen
        referenzen = {f"user_{uid}": uid for uid in notification_data.user_ids}
        await assert_mitarbeiter_im_mandanten(db, tenant_id, referenzen)

        eintraege = await service.notify_affected_users(
            tenant_id=tenant_id,
            breach_id=breach_id,
            user_ids=notification_data.user_ids,
            notified_by=current_user.user_id,
            message_template=notification_data.message_template,
            include_remediation_steps=notification_data.include_remediation_steps,
            herkunft=_herkunft(request),
        )
    antwort = [NotificationRecordResponse.model_validate(eintrag) for eintrag in eintraege]
    await db.commit()
    return antwort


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
    """Dokumentiert eine Remediations-Maßnahme (Art. 33(3)(d)). Admin-only."""
    service = DataBreachService(db)
    async with abgesichert(db, aktion="data_breach_remediation_failed", fehler="Remediations-Dokumentation fehlgeschlagen"):
        eintrag = await service.document_remediation(
            tenant_id=tenant_id,
            breach_id=breach_id,
            action=remediation_data.action,
            details=remediation_data.details,
            actor=remediation_data.actor,
            closes_breach=remediation_data.closes_breach,
            performed_by=current_user.user_id,
            herkunft=_herkunft(request),
        )
    antwort = RemediationLogResponse.model_validate(eintrag)
    await db.commit()
    return antwort


@router.post("/{breach_id}/close", response_model=DataBreachResponse)
@limiter.limit(RATE_LIMITS["data_breach"])
async def close_breach(
    request: Request,
    breach_id: UUID,
    abschluss: ClosureRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Schließt die Datenpanne mit Grund und Erkenntnissen (Art. 33 Abs. 5). Admin-only.

    Voraussetzung: eingestuft und - bei Meldepflicht - der Behörde gemeldet.
    """
    service = DataBreachService(db)
    async with abgesichert(db, aktion="data_breach_close_failed", fehler="Abschluss der Datenpanne fehlgeschlagen"):
        breach = await service.close_breach(
            tenant_id=tenant_id,
            breach_id=breach_id,
            closure_reason=abschluss.closure_reason,
            lessons_learned=abschluss.lessons_learned,
            performed_by=current_user.user_id,
            herkunft=_herkunft(request),
        )
    antwort = data_breach_response(breach)
    await db.commit()
    return antwort
