"""
TimeStamps Backend - PlanEintrag Repository (MS 9)

Data access for planned entries. Write methods only flush: the router
commits them together with the audit entry (see audit_repo).
"""
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_eintrag import PlanEintrag
from app.models.ressource import Ressource
from app.utils.zeitfenster import lokale_mitternacht


class PlanEintragRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, *, tenant_id: UUID, eintrag_id: UUID) -> Optional[PlanEintrag]:
        result = await self.session.execute(
            select(PlanEintrag)
            .where(PlanEintrag.tenant_id == tenant_id)
            .where(PlanEintrag.id == eintrag_id)
        )
        return result.scalar_one_or_none()

    async def add(
        self,
        *,
        tenant_id: UUID,
        titel: str,
        start: datetime,
        ende: datetime,
        ressourcen: Sequence[Ressource],
        status: str = "entwurf",
        auftrag_id: Optional[UUID] = None,
        kolonne_id: Optional[UUID] = None,
        notiz: Optional[str] = None,
        ausnahme_grund: Optional[str] = None,
        serie_id: Optional[UUID] = None,
        serie_start: Optional[datetime] = None,
        created_by: Optional[UUID] = None,
    ) -> PlanEintrag:
        eintrag = PlanEintrag(
            tenant_id=tenant_id,
            titel=titel,
            start=start,
            ende=ende,
            status=status,
            auftrag_id=auftrag_id,
            kolonne_id=kolonne_id,
            notiz=notiz,
            ausnahme_grund=ausnahme_grund,
            serie_id=serie_id,
            serie_start=serie_start,
            created_by=created_by,
        )
        eintrag.ressourcen = list(ressourcen)
        self.session.add(eintrag)
        await self.session.flush()
        return eintrag

    def set_ressourcen(self, eintrag: PlanEintrag, ressourcen: Sequence[Ressource]) -> None:
        eintrag.ressourcen[:] = list(ressourcen)

    async def list_in_fenster(
        self,
        *,
        tenant_id: UUID,
        von: date,
        bis: date,
        kolonne_id: Optional[UUID] = None,
        auftrag_id: Optional[UUID] = None,
        ressource_id: Optional[UUID] = None,
    ) -> List[PlanEintrag]:
        """Entries overlapping the inclusive local-day window; cancelled
        ones (entfallen) neither block a resource nor count as planned."""
        stmt = select(PlanEintrag).where(
            PlanEintrag.tenant_id == tenant_id,
            PlanEintrag.status != "entfallen",
            # 'bis' is a calendar day: until local midnight of the day after
            PlanEintrag.start < lokale_mitternacht(bis + timedelta(days=1)),
            PlanEintrag.ende > lokale_mitternacht(von),
        )
        if kolonne_id is not None:
            stmt = stmt.where(PlanEintrag.kolonne_id == kolonne_id)
        if auftrag_id is not None:
            stmt = stmt.where(PlanEintrag.auftrag_id == auftrag_id)
        if ressource_id is not None:
            stmt = stmt.where(PlanEintrag.ressourcen.any(Ressource.id == ressource_id))
        result = await self.session.execute(stmt.order_by(PlanEintrag.start, PlanEintrag.ende))
        return list(result.scalars().all())

    async def list_fuer_ressourcen(
        self,
        *,
        tenant_id: UUID,
        ressource_ids: Sequence[UUID],
        von: date,
        bis: date,
        ausschluss_id: Optional[UUID] = None,
    ) -> List[PlanEintrag]:
        """Entries that occupy at least one of the resources in the window.

        One query instead of one per resource; `ausschluss_id` keeps the entry
        under test out of its own occupancy.
        """
        if not ressource_ids:
            return []
        stmt = select(PlanEintrag).where(
            PlanEintrag.tenant_id == tenant_id,
            PlanEintrag.status != "entfallen",
            PlanEintrag.start < lokale_mitternacht(bis + timedelta(days=1)),
            PlanEintrag.ende > lokale_mitternacht(von),
            PlanEintrag.ressourcen.any(Ressource.id.in_(list(ressource_ids))),
        )
        if ausschluss_id is not None:
            stmt = stmt.where(PlanEintrag.id != ausschluss_id)
        result = await self.session.execute(stmt.order_by(PlanEintrag.start, PlanEintrag.ende))
        return list(result.scalars().all())

    async def list_serie_slots(
        self,
        *,
        tenant_id: UUID,
        serie_id: UUID,
        von: Optional[date] = None,
        bis: Optional[date] = None,
    ) -> Dict[datetime, PlanEintrag]:
        """Existing entries of a series keyed by their original slot."""
        stmt = select(PlanEintrag).where(
            PlanEintrag.tenant_id == tenant_id,
            PlanEintrag.serie_id == serie_id,
        )
        if von is not None:
            stmt = stmt.where(PlanEintrag.serie_start >= lokale_mitternacht(von))
        if bis is not None:
            stmt = stmt.where(PlanEintrag.serie_start < lokale_mitternacht(bis + timedelta(days=1)))
        result = await self.session.execute(stmt)
        return {eintrag.serie_start: eintrag for eintrag in result.scalars().all()}
