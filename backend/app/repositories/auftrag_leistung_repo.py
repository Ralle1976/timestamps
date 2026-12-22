"""
TimeStamps Backend - AuftragsLeistung Repository (MS 2, Schicht B)
Katalogzugriff fuer Leistungen je Auftrag. Multi-Tenancy: jede Query
erzwingt tenant_id; Schreib-OPs flushen — Commit/Audit uebernimmt der
Router in derselben Transaktion (Muster auftrag_repo).
"""
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag_leistung import AuftragsLeistung


class AuftragsLeistungRepo:
    """Data access for AuftragsLeistung. All methods require tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        nur_aktive: bool = True,
    ) -> List[AuftragsLeistung]:
        stmt = (
            select(AuftragsLeistung)
            .where(AuftragsLeistung.tenant_id == tenant_id)
            .where(AuftragsLeistung.auftrag_id == auftrag_id)
        )
        if nur_aktive:
            stmt = stmt.where(AuftragsLeistung.is_active == True)  # noqa: E712
        stmt = stmt.order_by(AuftragsLeistung.ist_standard.desc(), AuftragsLeistung.name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get(
        self, *, tenant_id: UUID, leistung_id: UUID
    ) -> Optional[AuftragsLeistung]:
        stmt = (
            select(AuftragsLeistung)
            .where(AuftragsLeistung.tenant_id == tenant_id)
            .where(AuftragsLeistung.id == leistung_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        name: str,
        code: Optional[str] = None,
        beschreibung: Optional[str] = None,
        einheit: str = "h",
        stundensatz: Optional[float] = None,
        ist_produktiv: bool = True,
        ist_bezahlt: bool = True,
        ist_standard: bool = False,
    ) -> AuftragsLeistung:
        entry = AuftragsLeistung(
            tenant_id=tenant_id,
            auftrag_id=auftrag_id,
            name=name,
            code=code,
            beschreibung=beschreibung,
            einheit=einheit,
            stundensatz=stundensatz,
            ist_produktiv=ist_produktiv,
            ist_bezahlt=ist_bezahlt,
            ist_standard=ist_standard,
            is_active=True,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def update(
        self,
        *,
        tenant_id: UUID,
        leistung_id: UUID,
        name: Optional[str] = None,
        code: Optional[str] = None,
        beschreibung: Optional[str] = None,
        einheit: Optional[str] = None,
        stundensatz: Optional[float] = None,
        stundensatz_entfernen: bool = False,
        ist_produktiv: Optional[bool] = None,
        ist_bezahlt: Optional[bool] = None,
        ist_standard: Optional[bool] = None,
    ) -> Optional[AuftragsLeistung]:
        """Teil-Update: None = Feld unveraendert. stundensatz_entfernen=True
        setzt den Satz auf NULL (Sonst wuerde None = unverändert gelten)."""
        entry = await self.get(tenant_id=tenant_id, leistung_id=leistung_id)
        if entry is None:
            return None
        if name is not None:
            entry.name = name
        if code is not None:
            entry.code = code
        if beschreibung is not None:
            entry.beschreibung = beschreibung
        if einheit is not None:
            entry.einheit = einheit
        if stundensatz_entfernen:
            entry.stundensatz = None
        elif stundensatz is not None:
            entry.stundensatz = stundensatz
        if ist_produktiv is not None:
            entry.ist_produktiv = ist_produktiv
        if ist_bezahlt is not None:
            entry.ist_bezahlt = ist_bezahlt
        if ist_standard is not None:
            entry.ist_standard = ist_standard
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def soft_delete(
        self, *, tenant_id: UUID, leistung_id: UUID
    ) -> Optional[AuftragsLeistung]:
        entry = await self.get(tenant_id=tenant_id, leistung_id=leistung_id)
        if entry is None:
            return None
        entry.is_active = False
        entry.ist_standard = False
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def loese_standard_auf(self, *, tenant_id: UUID, auftrag_id: UUID) -> None:
        """ist_standard bei allen Leistungen des Auftrags zuruecksetzen."""
        stmt = (
            select(AuftragsLeistung)
            .where(AuftragsLeistung.tenant_id == tenant_id)
            .where(AuftragsLeistung.auftrag_id == auftrag_id)
            .where(AuftragsLeistung.ist_standard == True)  # noqa: E712
        )
        result = await self.session.execute(stmt)
        for entry in result.scalars().all():
            entry.ist_standard = False
        await self.session.flush()
