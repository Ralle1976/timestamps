"""TimeStamps Backend - AuftragStandort Repository (Multi-Pin OSM Geofencing)."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag_standort import AuftragStandort


class AuftragStandortRepo:
    """Data access for AuftragStandort. All queries enforce tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_for_auftrag(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        nur_aktive: bool = True,
    ) -> List[AuftragStandort]:
        stmt = (
            select(AuftragStandort)
            .where(AuftragStandort.tenant_id == tenant_id)
            .where(AuftragStandort.auftrag_id == auftrag_id)
        )
        if nur_aktive:
            stmt = stmt.where(AuftragStandort.is_active.is_(True))
        stmt = stmt.order_by(AuftragStandort.is_primary.desc(), AuftragStandort.created_at.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_for_auftraege(
        self,
        *,
        tenant_id: UUID,
        auftrag_ids: Sequence[UUID],
        nur_aktive: bool = True,
    ) -> Dict[UUID, List[AuftragStandort]]:
        if not auftrag_ids:
            return {}
        stmt = (
            select(AuftragStandort)
            .where(AuftragStandort.tenant_id == tenant_id)
            .where(AuftragStandort.auftrag_id.in_(list(auftrag_ids)))
        )
        if nur_aktive:
            stmt = stmt.where(AuftragStandort.is_active.is_(True))
        stmt = stmt.order_by(AuftragStandort.is_primary.desc(), AuftragStandort.created_at.asc())
        rows = (await self.session.execute(stmt)).scalars().all()
        grouped: Dict[UUID, List[AuftragStandort]] = {}
        for row in rows:
            grouped.setdefault(row.auftrag_id, []).append(row)
        return grouped

    async def get(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        standort_id: UUID,
    ) -> Optional[AuftragStandort]:
        stmt = (
            select(AuftragStandort)
            .where(AuftragStandort.tenant_id == tenant_id)
            .where(AuftragStandort.auftrag_id == auftrag_id)
            .where(AuftragStandort.id == standort_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def clear_primary(self, *, tenant_id: UUID, auftrag_id: UUID) -> None:
        await self.session.execute(
            update(AuftragStandort)
            .where(AuftragStandort.tenant_id == tenant_id)
            .where(AuftragStandort.auftrag_id == auftrag_id)
            .where(AuftragStandort.is_primary.is_(True))
            .values(is_primary=False, updated_at=datetime.now(timezone.utc))
        )

    async def create(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        name: str,
        adresse: Optional[str] = None,
        lat: float,
        lng: float,
        radius_green_m: Optional[int] = None,
        radius_yellow_m: Optional[int] = None,
        is_primary: bool = False,
    ) -> AuftragStandort:
        existing = await self.list_for_auftrag(
            tenant_id=tenant_id, auftrag_id=auftrag_id, nur_aktive=True
        )
        # First active pin automatically becomes primary unless another already is.
        resolved_primary = is_primary or not existing
        if resolved_primary:
            await self.clear_primary(tenant_id=tenant_id, auftrag_id=auftrag_id)

        standort = AuftragStandort(
            tenant_id=tenant_id,
            auftrag_id=auftrag_id,
            name=name,
            adresse=adresse,
            lat=Decimal(f"{lat:.7f}"),
            lng=Decimal(f"{lng:.7f}"),
            radius_green_m=radius_green_m,
            radius_yellow_m=radius_yellow_m,
            is_primary=resolved_primary,
            is_active=True,
        )
        self.session.add(standort)
        await self.session.flush()
        return standort

    async def update(
        self,
        standort: AuftragStandort,
        *,
        name: Optional[str] = None,
        adresse: Optional[str] = None,
        lat: Optional[float] = None,
        lng: Optional[float] = None,
        radius_green_m: Optional[int] = None,
        radius_yellow_m: Optional[int] = None,
        clear_radii: bool = False,
        is_primary: Optional[bool] = None,
    ) -> AuftragStandort:
        if name is not None:
            standort.name = name
        if adresse is not None:
            standort.adresse = adresse
        if lat is not None:
            standort.lat = Decimal(f"{lat:.7f}")
        if lng is not None:
            standort.lng = Decimal(f"{lng:.7f}")
        if clear_radii:
            standort.radius_green_m = None
            standort.radius_yellow_m = None
        else:
            if radius_green_m is not None:
                standort.radius_green_m = radius_green_m
            if radius_yellow_m is not None:
                standort.radius_yellow_m = radius_yellow_m
        if is_primary is True:
            await self.clear_primary(
                tenant_id=standort.tenant_id, auftrag_id=standort.auftrag_id
            )
            standort.is_primary = True
        elif is_primary is False:
            standort.is_primary = False
        standort.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return standort

    async def soft_delete(self, standort: AuftragStandort) -> AuftragStandort:
        was_primary = standort.is_primary
        standort.is_active = False
        standort.is_primary = False
        standort.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        if was_primary:
            remaining = await self.list_for_auftrag(
                tenant_id=standort.tenant_id, auftrag_id=standort.auftrag_id, nur_aktive=True
            )
            if remaining:
                remaining[0].is_primary = True
                remaining[0].updated_at = datetime.now(timezone.utc)
                await self.session.flush()
        return standort
