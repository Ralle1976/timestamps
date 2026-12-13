"""
TimeStamps Backend - Planung: Serienvorlagen (MS 9)

A series keeps its RRULE and first start; its occurrences live as regular
plan_eintraege (materialised, one row per date), so this repo only handles
the template itself.
"""
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_serie import PlanSerie


class PlanungSerieRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, *, tenant_id: UUID, serie_id: UUID) -> Optional[PlanSerie]:
        result = await self.session.execute(
            select(PlanSerie)
            .where(PlanSerie.tenant_id == tenant_id)
            .where(PlanSerie.id == serie_id)
        )
        return result.scalar_one_or_none()

    async def list(
        self, *, tenant_id: UUID, ist_aktiv: Optional[bool] = None
    ) -> List[PlanSerie]:
        stmt = select(PlanSerie).where(PlanSerie.tenant_id == tenant_id)
        if ist_aktiv is not None:
            stmt = stmt.where(PlanSerie.ist_aktiv.is_(ist_aktiv))
        result = await self.session.execute(stmt.order_by(PlanSerie.start, PlanSerie.titel))
        return list(result.scalars().all())

    def add(self, serie: PlanSerie) -> None:
        self.session.add(serie)
