"""
TimeStamps Backend - Antrag Repository

Kapselt DB-Zugriffe für Anträge (Urlaub, krank, gleitzeit, sonderurlaub,
unbezahlt). Schreib-Operationen sind transaktional mit dem Audit-Log
verknüpft (siehe audit_repo).

Multi-Tenancy: Jede Query erzwingt `tenant_id`-Filterung aus dem JWT, nie
aus Request-Body oder Query-Parametern.
"""
from datetime import date, datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag


class AntragRepo:
    """Data access for Antrag. All methods require tenant_id (from JWT)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        typ: str,
        von_datum: date,
        bis_datum: date,
        grund: Optional[str] = None,
        status: str = "offen",
        genehmigt_am: Optional[datetime] = None,
    ) -> Antrag:
        entry = Antrag(
            tenant_id=tenant_id,
            user_id=user_id,
            typ=typ,
            von_datum=von_datum,
            bis_datum=bis_datum,
            grund=grund,
            status=status,
            genehmigt_am=genehmigt_am,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def get(
        self,
        *,
        tenant_id: UUID,
        antrag_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> Optional[Antrag]:
        stmt = (
            select(Antrag)
            .where(Antrag.tenant_id == tenant_id)
            .where(Antrag.id == antrag_id)
        )
        if user_id is not None:
            stmt = stmt.where(Antrag.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Antrag]:
        stmt = (
            select(Antrag)
            .where(Antrag.tenant_id == tenant_id)
            .where(Antrag.user_id == user_id)
        )
        if status_filter is not None:
            stmt = stmt.where(Antrag.status == status_filter)
        stmt = stmt.order_by(Antrag.created_at.desc())
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_for_tenant(
        self,
        *,
        tenant_id: UUID,
        user_ids: Optional[List[UUID]] = None,
        status_filter: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Antrag]:
        stmt = select(Antrag).where(Antrag.tenant_id == tenant_id)
        if user_ids is not None:
            if not user_ids:
                return []
            stmt = stmt.where(Antrag.user_id.in_(user_ids))
        if status_filter is not None:
            stmt = stmt.where(Antrag.status == status_filter)
        stmt = stmt.order_by(Antrag.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_abwesenheiten(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        typen: List[str],
        von: date,
        bis: date,
    ) -> List[Antrag]:
        """Abwesenheiten (z.B. urlaub/krank), die den Zeitraum überlappen.

        Für den Ist-Abgleich: auszahlungsrelevante Status je Typ werden vom
        Aufrufer gefiltert (urlaub => genehmigt; krank => angezeigt/genehmigt).
        """
        stmt = (
            select(Antrag)
            .where(Antrag.tenant_id == tenant_id)
            .where(Antrag.user_id == user_id)
            .where(Antrag.typ.in_(typen))
            .where(Antrag.von_datum <= bis)
            .where(Antrag.bis_datum >= von)
            .order_by(Antrag.von_datum)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def set_status(
        self,
        *,
        tenant_id: UUID,
        antrag_id: UUID,
        status: str,
        genehmigt_von: Optional[UUID] = None,
        genehmigt_am: Optional[datetime] = None,
        ablehnungsgrund: Optional[str] = None,
        expected_status: Optional[str] = None,
    ) -> Optional[Antrag]:
        if expected_status is not None:
            stmt = (
                update(Antrag)
                .where(Antrag.tenant_id == tenant_id)
                .where(Antrag.id == antrag_id)
                .where(Antrag.status == expected_status)
                .values(
                    status=status,
                    genehmigt_von=genehmigt_von,
                    genehmigt_am=genehmigt_am,
                    ablehnungsgrund=ablehnungsgrund,
                    updated_at=datetime.now(timezone.utc),
                )
                .returning(Antrag.id)
            )
            result = await self.session.execute(stmt)
            updated_id = result.scalar_one_or_none()
            if updated_id is None:
                return None
            refreshed = await self.session.execute(
                select(Antrag)
                .where(Antrag.tenant_id == tenant_id)
                .where(Antrag.id == updated_id)
                .execution_options(populate_existing=True)
            )
            return refreshed.scalar_one_or_none()

        entry = await self.get(tenant_id=tenant_id, antrag_id=antrag_id)
        if entry is None:
            return None
        entry.status = status
        entry.genehmigt_von = genehmigt_von
        entry.genehmigt_am = genehmigt_am
        entry.ablehnungsgrund = ablehnungsgrund
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def withdraw(
        self,
        *,
        tenant_id: UUID,
        antrag_id: UUID,
        user_id: UUID,
        expected_status: Optional[str] = None,
    ) -> Optional[Antrag]:
        if expected_status is not None:
            stmt = (
                update(Antrag)
                .where(Antrag.tenant_id == tenant_id)
                .where(Antrag.id == antrag_id)
                .where(Antrag.user_id == user_id)
                .where(Antrag.status == expected_status)
                .values(
                    status="zurückgezogen",
                    updated_at=datetime.now(timezone.utc),
                )
                .returning(Antrag.id)
            )
            result = await self.session.execute(stmt)
            updated_id = result.scalar_one_or_none()
            if updated_id is None:
                return None
            refreshed = await self.session.execute(
                select(Antrag)
                .where(Antrag.tenant_id == tenant_id)
                .where(Antrag.id == updated_id)
                .execution_options(populate_existing=True)
            )
            return refreshed.scalar_one_or_none()

        entry = await self.get(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            user_id=user_id,
        )
        if entry is None:
            return None
        entry.status = "zurückgezogen"
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def stornieren(
        self,
        *,
        tenant_id: UUID,
        antrag_id: UUID,
        storniert_von: UUID,
        storniert_am: datetime,
        storno_grund: str,
    ) -> Optional[Antrag]:
        """Cancel an approved request while keeping genehmigt_von/_am intact (GoBD)."""
        entry = await self.get(tenant_id=tenant_id, antrag_id=antrag_id)
        if entry is None:
            return None
        entry.status = "storniert"
        entry.storniert_von = storniert_von
        entry.storniert_am = storniert_am
        entry.storno_grund = storno_grund
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry
