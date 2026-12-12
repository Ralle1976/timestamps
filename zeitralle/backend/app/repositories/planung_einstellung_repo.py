"""
TimeStamps Backend - Planung: Sichtbarkeits-Horizont (MS 9)

One row per tenant, optionally one per crew (kolonne). A crew without its
own row inherits the tenant value.
"""
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_einstellung import PlanEinstellung


class PlanungEinstellungRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_mandant(self, *, tenant_id: UUID) -> Optional[PlanEinstellung]:
        result = await self.session.execute(
            select(PlanEinstellung)
            .where(PlanEinstellung.tenant_id == tenant_id)
            .where(PlanEinstellung.kolonne_id.is_(None))
        )
        return result.scalar_one_or_none()

    async def get_kolonne(self, *, tenant_id: UUID, kolonne_id: UUID) -> Optional[PlanEinstellung]:
        result = await self.session.execute(
            select(PlanEinstellung)
            .where(PlanEinstellung.tenant_id == tenant_id)
            .where(PlanEinstellung.kolonne_id == kolonne_id)
        )
        return result.scalar_one_or_none()

    async def list(self, *, tenant_id: UUID) -> List[PlanEinstellung]:
        result = await self.session.execute(
            select(PlanEinstellung).where(PlanEinstellung.tenant_id == tenant_id)
        )
        return list(result.scalars().all())

    def add(self, einstellung: PlanEinstellung) -> None:
        self.session.add(einstellung)
