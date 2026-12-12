"""
TimeStamps Backend - Zertifikat Repository (MS 13)

Data access for employee certificates (TUEV, UVV, first aid, training) with
their expiry. Every query filters by tenant_id; the employee is joined in the
same query so the list needs no second round trip.
"""
from datetime import date
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hinweis import MitarbeiterZertifikat
from app.models.mitarbeiter import Mitarbeiter


class ZertifikatRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def liste(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: Optional[UUID] = None,
        bis: Optional[date] = None,
    ) -> List[Tuple[MitarbeiterZertifikat, Mitarbeiter]]:
        """Certificates of the tenant with their employee; optional filters by
        employee and expiry date (<= bis)."""
        stmt = (
            select(MitarbeiterZertifikat, Mitarbeiter)
            .join(Mitarbeiter, Mitarbeiter.id == MitarbeiterZertifikat.mitarbeiter_id)
            .where(
                MitarbeiterZertifikat.tenant_id == tenant_id,
                Mitarbeiter.tenant_id == tenant_id,
            )
            .order_by(
                MitarbeiterZertifikat.gueltig_bis.is_(None),
                MitarbeiterZertifikat.gueltig_bis,
                MitarbeiterZertifikat.bezeichnung,
            )
        )
        if mitarbeiter_id is not None:
            stmt = stmt.where(MitarbeiterZertifikat.mitarbeiter_id == mitarbeiter_id)
        if bis is not None:
            stmt = stmt.where(
                MitarbeiterZertifikat.gueltig_bis.is_not(None),
                MitarbeiterZertifikat.gueltig_bis <= bis,
            )
        return [(zertifikat, mitarbeiter) for zertifikat, mitarbeiter in (await self.session.execute(stmt)).all()]

    async def get(self, *, tenant_id: UUID, zertifikat_id: UUID) -> Optional[MitarbeiterZertifikat]:
        stmt = select(MitarbeiterZertifikat).where(
            MitarbeiterZertifikat.tenant_id == tenant_id,
            MitarbeiterZertifikat.id == zertifikat_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def mitarbeiter(self, *, tenant_id: UUID, mitarbeiter_id: UUID) -> Optional[Mitarbeiter]:
        stmt = select(Mitarbeiter).where(
            Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id == mitarbeiter_id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    def neu(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        typ: str,
        bezeichnung: str,
        ausgestellt_am: Optional[date],
        gueltig_bis: Optional[date],
        notiz: Optional[str],
    ) -> MitarbeiterZertifikat:
        zertifikat = MitarbeiterZertifikat(
            tenant_id=tenant_id,
            mitarbeiter_id=mitarbeiter_id,
            typ=typ,
            bezeichnung=bezeichnung,
            ausgestellt_am=ausgestellt_am,
            gueltig_bis=gueltig_bis,
            notiz=notiz,
        )
        self.session.add(zertifikat)
        return zertifikat
