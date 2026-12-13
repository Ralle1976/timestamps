"""
TimeStamps Backend - Planung: Maschinenzeiten (MS 9)

Actual machine hours on orders. Write methods only flush; the router commits
together with the audit entry.
"""
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.utils.zeitfenster import lokale_mitternacht


class PlanungMaschinenzeitRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, *, tenant_id: UUID, eintrag_id: UUID) -> Optional[MaschinenZeiteintrag]:
        result = await self.session.execute(
            select(MaschinenZeiteintrag)
            .where(MaschinenZeiteintrag.tenant_id == tenant_id)
            .where(MaschinenZeiteintrag.id == eintrag_id)
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        tenant_id: UUID,
        von: date,
        bis: date,
        ressource_id: Optional[UUID] = None,
    ) -> List[MaschinenZeiteintrag]:
        """Entries that overlap the inclusive local-day window."""
        fenster_start = lokale_mitternacht(von)
        fenster_ende = lokale_mitternacht(bis + timedelta(days=1))
        stmt = (
            select(MaschinenZeiteintrag)
            .where(MaschinenZeiteintrag.tenant_id == tenant_id)
            # a running entry (ende NULL) overlaps every later window
            .where(MaschinenZeiteintrag.start < fenster_ende)
            .where(
                (MaschinenZeiteintrag.ende.is_(None))
                | (MaschinenZeiteintrag.ende > fenster_start)
            )
        )
        if ressource_id is not None:
            stmt = stmt.where(MaschinenZeiteintrag.ressource_id == ressource_id)
        result = await self.session.execute(stmt.order_by(MaschinenZeiteintrag.start))
        return list(result.scalars().all())

    async def list_fuer_auftrag(
        self, *, tenant_id: UUID, auftrag_id: UUID
    ) -> List[MaschinenZeiteintrag]:
        result = await self.session.execute(
            select(MaschinenZeiteintrag)
            .where(MaschinenZeiteintrag.tenant_id == tenant_id)
            .where(MaschinenZeiteintrag.auftrag_id == auftrag_id)
            .where(MaschinenZeiteintrag.storniert.is_(False))
            .order_by(MaschinenZeiteintrag.start)
        )
        return list(result.scalars().all())

    async def laufende(self, *, tenant_id: UUID, ressource_id: UUID) -> Optional[MaschinenZeiteintrag]:
        """The one running entry of a machine (partial unique index backs this)."""
        result = await self.session.execute(
            select(MaschinenZeiteintrag)
            .where(MaschinenZeiteintrag.tenant_id == tenant_id)
            .where(MaschinenZeiteintrag.ressource_id == ressource_id)
            .where(MaschinenZeiteintrag.ende.is_(None))
            .where(MaschinenZeiteintrag.storniert.is_(False))
        )
        return result.scalars().first()

    def add(self, eintrag: MaschinenZeiteintrag) -> None:
        self.session.add(eintrag)

    async def loeschen(
        self,
        eintrag: MaschinenZeiteintrag,
        grund: str = "Storniert",
    ) -> MaschinenZeiteintrag:
        """GoBD-Storno statt physischem DELETE."""
        if not eintrag.storniert:
            eintrag.storniert = True
            eintrag.storno_grund = grund
            eintrag.storno_am = datetime.now(timezone.utc)
            await self.session.flush()
        return eintrag
