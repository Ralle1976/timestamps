"""
TimeStamps Backend - Ressourcen des Planers: Lesezugriffe (MS 9)

Every query filters by the tenant from the token. The write side of the
master data lives in planung_stammdaten_repo.py.
"""
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.models.ressource import Ressource


class PlanungRessourceRepo:
    """Reads for the planner; writes belong to PlanungStammdatenRepo."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, *, tenant_id: UUID, ressource_id: UUID) -> Optional[Ressource]:
        result = await self.session.execute(
            select(Ressource)
            .where(Ressource.tenant_id == tenant_id)
            .where(Ressource.id == ressource_id)
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        tenant_id: UUID,
        typ: Optional[str] = None,
        ist_aktiv: Optional[bool] = None,
        kolonne_id: Optional[UUID] = None,
    ) -> List[Ressource]:
        stmt = select(Ressource).where(Ressource.tenant_id == tenant_id)
        if typ is not None:
            stmt = stmt.where(Ressource.typ == typ)
        if ist_aktiv is not None:
            stmt = stmt.where(Ressource.ist_aktiv == ist_aktiv)
        if kolonne_id is not None:
            # employees follow the crew of their employee record, not a copy
            stmt = stmt.where(or_(
                and_(
                    Ressource.typ == "mitarbeiter",
                    Ressource.mitarbeiter_id.in_(
                        select(Mitarbeiter.id).where(Mitarbeiter.kolonne_id == kolonne_id)
                    ),
                ),
                and_(Ressource.typ != "mitarbeiter", Ressource.kolonne_id == kolonne_id),
            ))
        result = await self.session.execute(stmt)
        # display names of employees live on the employee row, so sort here
        return sorted(
            result.scalars().all(),
            key=lambda r: (r.typ != "mitarbeiter", (r.anzeigename or "").lower()),
        )

    async def list_by_ids(
        self, *, tenant_id: UUID, ids: Sequence[UUID]
    ) -> Dict[UUID, Ressource]:
        if not ids:
            return {}
        result = await self.session.execute(
            select(Ressource)
            .where(Ressource.tenant_id == tenant_id)
            .where(Ressource.id.in_(list(ids)))
        )
        return {r.id: r for r in result.scalars().all()}

    async def list_for_mitarbeiter(
        self, *, tenant_id: UUID, mitarbeiter_id: UUID
    ) -> List[Ressource]:
        result = await self.session.execute(
            select(Ressource)
            .where(Ressource.tenant_id == tenant_id)
            .where(Ressource.typ == "mitarbeiter")
            .where(Ressource.mitarbeiter_id == mitarbeiter_id)
        )
        return list(result.scalars().all())
