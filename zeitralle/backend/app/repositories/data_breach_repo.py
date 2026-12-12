"""
TimeStamps Backend - DataBreach Repository

Persistenter Zugriff auf Datenpannen-Register (DSGVO Art. 33/34).
Ersetzt die vorherige In-Memory-Lösung (data_breach_service._breaches).

Multi-Tenancy: Jede Query erzwingt tenant_id-Filterung aus dem JWT.
Keine Operation ohne expliziten Tenant-Kontext.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data_breach import DataBreach


class DataBreachRepo:
    """Data access for DataBreach. All methods require tenant_id (from JWT)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        *,
        tenant_id: UUID,
        reported_by: UUID,
        description: str,
        affected_data_categories: Optional[List[str]] = None,
        approximate_data_subjects_count: Optional[int] = None,
        risk_level: str = "unknown",
        risk_classification_rationale: Optional[str] = None,
    ) -> DataBreach:
        reported_at = datetime.utcnow()
        # DSGVO Art. 33(1): 72h-Frist ab Kenntnis
        from datetime import timedelta
        notification_deadline = reported_at + timedelta(hours=72)

        breach = DataBreach(
            tenant_id=tenant_id,
            reported_by=reported_by,
            reported_at=reported_at,
            description=description,
            affected_data_categories=affected_data_categories,
            approximate_data_subjects_count=approximate_data_subjects_count,
            risk_level=risk_level,
            risk_classification_rationale=risk_classification_rationale,
            status="detected",
            notification_deadline=notification_deadline,
            notifications=[],
            remediation_logs=[],
            timeline=[{
                "timestamp": reported_at.isoformat(),
                "event_type": "BREACH_DETECTED",
                "details": {"description": description},
            }],
        )
        self.session.add(breach)
        await self.session.flush()
        return breach

    async def get(
        self,
        *,
        tenant_id: UUID,
        breach_id: UUID,
    ) -> Optional[DataBreach]:
        stmt = (
            select(DataBreach)
            .where(DataBreach.tenant_id == tenant_id)
            .where(DataBreach.id == breach_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_tenant(
        self,
        *,
        tenant_id: UUID,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[DataBreach]:
        stmt = select(DataBreach).where(DataBreach.tenant_id == tenant_id)
        if status is not None:
            stmt = stmt.where(DataBreach.status == status)
        stmt = stmt.order_by(DataBreach.reported_at.desc())
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(
        self,
        *,
        tenant_id: UUID,
        breach_id: UUID,
        updates: Dict[str, Any],
    ) -> Optional[DataBreach]:
        breach = await self.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            return None
        for key, value in updates.items():
            if hasattr(breach, key):
                setattr(breach, key, value)
        breach.updated_at = datetime.utcnow()
        await self.session.flush()
        return breach

    async def append_timeline(
        self,
        *,
        tenant_id: UUID,
        breach_id: UUID,
        event_type: str,
        details: Dict[str, Any],
    ) -> Optional[DataBreach]:
        breach = await self.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            return None
        current = breach.timeline or []
        current.append({
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": event_type,
            "details": details,
        })
        breach.timeline = current
        breach.updated_at = datetime.utcnow()
        await self.session.flush()
        return breach

    async def append_notification(
        self,
        *,
        tenant_id: UUID,
        breach_id: UUID,
        notified_entity: str,
        recipient_id: Optional[str],
        content: str,
        status: str,
    ) -> Optional[DataBreach]:
        breach = await self.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            return None
        current = breach.notifications or []
        current.append({
            "id": str(UUID(int=0)),
            "breach_id": str(breach_id),
            "notified_at": datetime.utcnow().isoformat(),
            "notified_entity": notified_entity,
            "recipient_id": recipient_id,
            "content": content,
            "status": status,
        })
        breach.notifications = current
        breach.updated_at = datetime.utcnow()
        await self.session.flush()
        return breach

    async def append_remediation(
        self,
        *,
        tenant_id: UUID,
        breach_id: UUID,
        action: str,
        details: str,
        actor: str = "System",
    ) -> Optional[DataBreach]:
        breach = await self.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            return None
        current = breach.remediation_logs or []
        current.append({
            "id": str(UUID(int=0)),
            "breach_id": str(breach_id),
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "details": details,
            "actor": actor,
        })
        breach.remediation_logs = current
        breach.updated_at = datetime.utcnow()
        await self.session.flush()
        return breach
