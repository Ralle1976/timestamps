"""
TimeStamps Backend - DataBreach Service (DSGVO Art. 33/34)

Business-Logik fuer Datenpannen-Management. Persistiert jetzt in der
Datenbank ueber DataBreachRepo (vorher in-memory — bei jedem Restart weg,
DSGVO-Nachweis nicht erbringbar).

Pydantic-Models (RiskLevel, BreachStatus, NotificationRecord, etc.)
bleiben als API-Schema erhalten. Das SQLAlchemy-Model liegt in
app/models/data_breach.py (Namenskonflikt aufgeloest via ORM-Alias).
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data_breach import DataBreach as DataBreachORM
from app.repositories.data_breach_repo import DataBreachRepo
from app.repositories.audit_repo import AuditRepo


# --- Enums and DTOs (bleiben als API-Schema) ---

class RiskLevel(str, Enum):
    """Risk classification per GDPR impact assessment."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class BreachStatus(str, Enum):
    """Status of data breach investigation and remediation."""
    DETECTED = "DETECTED"
    RISK_ASSESSMENT = "RISK_ASSESSMENT"
    NOTIFICATION_PENDING = "NOTIFICATION_PENDING"
    NOTIFICATION_DONE = "NOTIFICATION_DONE"
    REMEDIATION_IN_PROGRESS = "REMEDIATION_IN_PROGRESS"
    CLOSED = "CLOSED"
    DOCUMENTED = "DOCUMENTED"


class NotificationRecord(BaseModel):
    """Notification sent to authority or data subject (Art. 33/34)."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    breach_id: str
    notified_at: datetime = Field(default_factory=datetime.utcnow)
    notified_entity: str  # 'authority' or 'user'
    recipient_id: Optional[str] = None
    content: str
    status: str = "SUCCESS"


class RemediationLog(BaseModel):
    """Remediation action logged during breach response (Art. 33(3)(d))."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    breach_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    action: str
    details: str
    actor: str = "System"


class TimelineEvent(BaseModel):
    """Single event in the data breach lifecycle for auditability."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    event_type: str  # 'BREACH_DETECTED', 'RISK_CLASSIFIED', ...
    details: Dict[str, Any]


class DataBreach(BaseModel):
    """
    API-Schema einer Datenpanne. Das persistente Pendant liegt in
    app/models/data_breach.py (SQLAlchemy, als DataBreachORM referenziert).
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    affected_data: List[str]
    detected_by: str
    detection_timestamp: datetime = Field(default_factory=datetime.utcnow)
    deadline_72h: Optional[datetime] = None
    risk_level: Optional[RiskLevel] = None
    notification_required: Optional[bool] = None
    status: BreachStatus = Field(default=BreachStatus.DETECTED)
    remediation_logs: List[RemediationLog] = []
    notifications: List[NotificationRecord] = []
    timeline: List[TimelineEvent] = []

    class Config:
        from_attributes = True


# --- Service ---

class DataBreachService:
    """
    Orchestriert DSGVO-Datenpannen-Workflow mit Audit-Trail. Persistiert
    ueber DataBreachRepo + AuditRepo (atomare Transaktionen).
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = DataBreachRepo(session)
        self.audit = AuditRepo(session)

    async def report_breach(
        self,
        *,
        tenant_id: uuid.UUID,
        description: str,
        affected_data: List[str],
        detected_by: uuid.UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> DataBreachORM:
        """Erstellt einen Datenpannen-Eintrag + startet 72h-Countdown (Art. 33(1))."""
        breach = await self.repo.create(
            tenant_id=tenant_id,
            reported_by=detected_by,
            description=description,
            affected_data_categories=affected_data,
        )
        await self.repo.append_timeline(
            tenant_id=tenant_id,
            breach_id=breach.id,
            event_type="BREACH_DETECTED",
            details={"description": description, "detected_by": str(detected_by)},
        )
        await self.repo.append_timeline(
            tenant_id=tenant_id,
            breach_id=breach.id,
            event_type="COUNTDOWN_STARTED",
            details={"deadline": breach.notification_deadline.isoformat()},
        )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=detected_by,
            aktion="data_breach_reported",
            entitaet_typ="data_breach",
            entitaet_id=breach.id,
            neuer_wert={
                "description": description,
                "affected_data_categories": affected_data,
            },
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return breach

    async def classify_risk(
        self,
        *,
        tenant_id: uuid.UUID,
        breach_id: uuid.UUID,
        classified_by: uuid.UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> RiskLevel:
        """
        Risikoklassifizierung per Heuristik. In Produktion sollte dies
        ein dedizierter Risk-Assessment-Workflow sein.
        """
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise ValueError("Breach not found")

        affected = breach.affected_data_categories or []
        if any("financial" in d.lower() or "health" in d.lower() for d in affected):
            risk = RiskLevel.CRITICAL
        elif len(affected) > 1000:
            risk = RiskLevel.HIGH
        elif len(affected) > 100:
            risk = RiskLevel.MEDIUM
        else:
            risk = RiskLevel.LOW

        old_risk = breach.risk_level
        await self.repo.update(
            tenant_id=tenant_id,
            breach_id=breach_id,
            updates={
                "risk_level": risk.value,
                "status": BreachStatus.RISK_ASSESSMENT.value,
            },
        )
        await self.repo.append_timeline(
            tenant_id=tenant_id,
            breach_id=breach_id,
            event_type="RISK_CLASSIFIED",
            details={"risk_level": risk.value},
        )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=classified_by,
            aktion="data_breach_classified",
            entitaet_typ="data_breach",
            entitaet_id=breach_id,
            alt_wert={"risk_level": old_risk},
            neuer_wert={"risk_level": risk.value},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )

        await self.check_notification_required(
            tenant_id=tenant_id, breach_id=breach_id
        )
        return risk

    async def check_notification_required(
        self, *, tenant_id: uuid.UUID, breach_id: uuid.UUID
    ) -> bool:
        """
        Prueft Meldepflicht gegenueber Aufsichtsbehoerde (Art. 33).
        Regel: Meldepflicht ausser bei unwahrscheinlichem Risiko fuer
        Rechte und Freiheiten natuerlicher Personen.
        """
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise ValueError("Breach not found")

        if not breach.risk_level:
            raise ValueError("Risk must be classified first")

        risk_value = breach.risk_level
        if risk_value in (RiskLevel.HIGH.value, RiskLevel.CRITICAL.value):
            required = True
        elif risk_value == RiskLevel.MEDIUM.value:
            required = True  # Im Zweifel melden (Safe-Harbor)
        else:
            required = False

        updates = {}
        if required:
            updates["status"] = BreachStatus.NOTIFICATION_PENDING.value
        if updates:
            await self.repo.update(
                tenant_id=tenant_id, breach_id=breach_id, updates=updates
            )
        await self.repo.append_timeline(
            tenant_id=tenant_id,
            breach_id=breach_id,
            event_type="NOTIFICATION_CHECK",
            details={"required": required},
        )
        return required

    async def notify_authority(
        self,
        *,
        tenant_id: uuid.UUID,
        breach_id: uuid.UUID,
        recipient_id: Optional[str],
        notified_by: uuid.UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> NotificationRecord:
        """
        Benachrichtigt Aufsichtsbehoerde (Art. 33). Muss binnen 72h
        nach Kenntnis erfolgen.
        """
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise ValueError("Breach not found")

        content = (
            f"Notification for data breach {breach.id}: "
            f"Description - {breach.description}, Risk - {breach.risk_level}"
        )

        notification = NotificationRecord(
            breach_id=str(breach.id),
            notified_entity="authority",
            recipient_id=recipient_id,
            content=content,
            status="SUCCESS",
        )
        await self.repo.append_notification(
            tenant_id=tenant_id,
            breach_id=breach_id,
            notified_entity="authority",
            recipient_id=recipient_id,
            content=content,
            status="SUCCESS",
        )
        await self.repo.update(
            tenant_id=tenant_id,
            breach_id=breach_id,
            updates={
                "authority_notified_at": datetime.utcnow(),
                "status": BreachStatus.NOTIFICATION_DONE.value,
            },
        )
        await self.repo.append_timeline(
            tenant_id=tenant_id,
            breach_id=breach_id,
            event_type="AUTHORITY_NOTIFIED",
            details={"recipient": recipient_id},
        )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=notified_by,
            aktion="data_breach_authority_notified",
            entitaet_typ="data_breach",
            entitaet_id=breach_id,
            neuer_wert={"recipient": recipient_id},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return notification

    async def notify_affected_users(
        self,
        *,
        tenant_id: uuid.UUID,
        breach_id: uuid.UUID,
        user_ids: List[str],
        notified_by: uuid.UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> List[NotificationRecord]:
        """
        Benachrichtigt betroffene Personen (Art. 34) — nur bei HIGH/CRITICAL
        Risiko erforderlich, dann aber unverzueglich.
        """
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise ValueError("Breach not found")

        if breach.risk_level not in (RiskLevel.HIGH.value, RiskLevel.CRITICAL.value):
            raise ValueError(
                "Notification to users is only required for HIGH or CRITICAL risk"
            )

        notifications_sent = []
        for user_id in user_ids:
            content = f"Dear user {user_id}, we are writing to inform you about a data breach..."
            notification = NotificationRecord(
                breach_id=str(breach.id),
                notified_entity="user",
                recipient_id=user_id,
                content=content,
                status="SUCCESS",
            )
            notifications_sent.append(notification)
            await self.repo.append_notification(
                tenant_id=tenant_id,
                breach_id=breach_id,
                notified_entity="user",
                recipient_id=user_id,
                content=content,
                status="SUCCESS",
            )

        await self.repo.update(
            tenant_id=tenant_id,
            breach_id=breach_id,
            updates={"status": BreachStatus.NOTIFICATION_DONE.value},
        )
        await self.repo.append_timeline(
            tenant_id=tenant_id,
            breach_id=breach_id,
            event_type="USERS_NOTIFIED",
            details={"count": len(user_ids)},
        )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=notified_by,
            aktion="data_breach_subjects_notified",
            entitaet_typ="data_breach",
            entitaet_id=breach_id,
            neuer_wert={"count": len(user_ids)},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return notifications_sent

    async def document_remediation(
        self,
        *,
        tenant_id: uuid.UUID,
        breach_id: uuid.UUID,
        action: str,
        details: str,
        actor: str,
        performed_by: uuid.UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> RemediationLog:
        """Dokumentiert Remediations-Massnahme (Art. 33(3)(d))."""
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise ValueError("Breach not found")

        remediation_log = RemediationLog(
            breach_id=str(breach.id),
            action=action,
            details=details,
            actor=actor,
        )
        await self.repo.append_remediation(
            tenant_id=tenant_id,
            breach_id=breach_id,
            action=action,
            details=details,
            actor=actor,
        )
        await self.repo.append_timeline(
            tenant_id=tenant_id,
            breach_id=breach_id,
            event_type="REMEDIATION_LOGGED",
            details={"action": action, "actor": actor},
        )
        if breach.status != BreachStatus.CLOSED.value:
            await self.repo.update(
                tenant_id=tenant_id,
                breach_id=breach_id,
                updates={"status": BreachStatus.REMEDIATION_IN_PROGRESS.value},
            )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=performed_by,
            aktion="data_breach_remediation",
            entitaet_typ="data_breach",
            entitaet_id=breach_id,
            neuer_wert={"action": action, "details": details},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return remediation_log

    async def list_breaches(
        self, *, tenant_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> List[DataBreachORM]:
        """Alle Datenpannen des Mandanten, neueste zuerst (GET /data-breach/list)."""
        return await self.repo.list_for_tenant(
            tenant_id=tenant_id, limit=limit, offset=offset
        )

    async def get_breach_status(
        self, *, tenant_id: uuid.UUID, breach_id: uuid.UUID
    ) -> BreachStatus:
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise ValueError("Breach not found")
        return BreachStatus(breach.status)

    async def get_breach_timeline(
        self, *, tenant_id: uuid.UUID, breach_id: uuid.UUID
    ) -> List[TimelineEvent]:
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise ValueError("Breach not found")
        return [TimelineEvent(**e) for e in (breach.timeline or [])]
