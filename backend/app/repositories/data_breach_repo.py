"""
TimeStamps Backend - DataBreach Repository

Persistenter Zugriff auf Datenpannen-Register (DSGVO Art. 33/34).

Multi-Tenancy: Jede Query erzwingt tenant_id-Filterung aus dem JWT.
Keine Operation ohne expliziten Tenant-Kontext.

Zeitachse, Benachrichtigungen und Massnahmen liegen in JSONB-Spalten. Jeder
Eintrag wird als neue Liste zugewiesen - an der geladenen Liste angehaengt
bliebe die Aenderung fuer SQLAlchemy unsichtbar.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data_breach import DataBreach


def _jetzt() -> str:
    return datetime.now(timezone.utc).isoformat()


class DataBreachRepo:
    """Data access for DataBreach. All methods require tenant_id (from JWT)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        *,
        tenant_id: UUID,
        reported_by: Optional[UUID],
        description: str,
        affected_data_categories: Optional[List[str]] = None,
        approximate_data_subjects_count: Optional[int] = None,
        status: str,
        detected_by: Optional[str] = None,
    ) -> DataBreach:
        reported_at = datetime.now(timezone.utc)
        # DSGVO Art. 33(1): 72h-Frist ab Kenntnis
        notification_deadline = reported_at + timedelta(hours=72)
        erkannt: Dict[str, Any] = {"description": description}
        if detected_by:
            erkannt["detected_by"] = detected_by

        breach = DataBreach(
            tenant_id=tenant_id,
            reported_by=reported_by,
            reported_at=reported_at,
            description=description,
            affected_data_categories=affected_data_categories,
            approximate_data_subjects_count=approximate_data_subjects_count,
            risk_level="unknown",
            status=status,
            notification_deadline=notification_deadline,
            notifications=[],
            remediation_logs=[],
            timeline=[
                {"timestamp": reported_at.isoformat(), "event_type": "BREACH_DETECTED", "details": erkannt}
            ],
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

    async def count_for_tenant(self, *, tenant_id: UUID, status: Optional[str] = None) -> int:
        """Anzahl unter demselben Filter wie list_for_tenant, ueber alle Seiten."""
        stmt = select(func.count()).select_from(DataBreach).where(DataBreach.tenant_id == tenant_id)
        if status is not None:
            stmt = stmt.where(DataBreach.status == status)
        return int((await self.session.execute(stmt)).scalar_one())

    async def list_zustaende(self, *, tenant_id: UUID) -> List[Any]:
        """Die fuer Offen/Ueberfaellig noetigen Felder aller Zeilen - unabhaengig vom Seitenausschnitt."""
        stmt = select(
            DataBreach.status,
            DataBreach.risk_level,
            DataBreach.notification_deadline,
            DataBreach.authority_notified_at,
        ).where(DataBreach.tenant_id == tenant_id)
        return list((await self.session.execute(stmt)).all())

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
            setattr(breach, key, value)
        breach.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return breach

    async def _anhaengen(self, breach: DataBreach, spalte: str, eintrag: Dict[str, Any]) -> None:
        setattr(breach, spalte, [*(getattr(breach, spalte) or []), eintrag])
        breach.updated_at = datetime.now(timezone.utc)
        await self.session.flush()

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
        await self._anhaengen(
            breach, "timeline", {"timestamp": _jetzt(), "event_type": event_type, "details": details}
        )
        return breach

    async def append_notification(
        self,
        *,
        tenant_id: UUID,
        breach_id: UUID,
        eintrag: Dict[str, Any],
    ) -> Optional[DataBreach]:
        """Traegt einen vom Service gebauten Eintrag ein - mit dessen Kennung, damit Antwort und Register uebereinstimmen."""
        breach = await self.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            return None
        await self._anhaengen(breach, "notifications", eintrag)
        return breach

    async def append_remediation(
        self,
        *,
        tenant_id: UUID,
        breach_id: UUID,
        eintrag: Dict[str, Any],
    ) -> Optional[DataBreach]:
        breach = await self.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            return None
        await self._anhaengen(breach, "remediation_logs", eintrag)
        return breach
