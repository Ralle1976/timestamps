"""
TimeStamps Backend - Arbeitszeitkalender Repository

Kapselt DB-Zugriffe für den Soll-Arbeitszeitkalender und die
tenant-eigenen Feiertage. Schreib-Operationen sind transaktional mit
dem Audit-Log verknüpft (siehe audit_repo).

Multi-Tenancy: Jede Query erzwingt `tenant_id`-Filterung aus dem JWT,
nie aus Request-Body oder Query-Parametern.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag


class ArbeitszeitkalenderRepo:
    """Data access for Arbeitszeitkalender + Feiertag. All methods require tenant_id (from JWT)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_kalender(self, *, tenant_id: UUID) -> Optional[Arbeitszeitkalender]:
        """Aktiver Kalender des Tenants. MVP: immer der neueste Satz
        (gueltig_ab desc); die Kalenderhistorie kommt später."""
        result = await self.session.execute(
            select(Arbeitszeitkalender)
            .where(Arbeitszeitkalender.tenant_id == tenant_id)
            .order_by(Arbeitszeitkalender.gueltig_ab.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def upsert_kalender(
        self,
        *,
        tenant_id: UUID,
        arbeitstage: str,
        soll_wochenstunden: Decimal,
        gueltig_ab: date,
    ) -> Arbeitszeitkalender:
        """Setzt den aktiven Kalender des Tenants (create or update)."""
        kalender = await self.get_kalender(tenant_id=tenant_id)
        if kalender is None:
            kalender = Arbeitszeitkalender(tenant_id=tenant_id)
            self.session.add(kalender)
        kalender.arbeitstage = arbeitstage
        kalender.soll_wochenstunden = soll_wochenstunden
        kalender.gueltig_ab = gueltig_ab
        kalender.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return kalender

    async def list_feiertage(self, *, tenant_id: UUID) -> List[Feiertag]:
        result = await self.session.execute(
            select(Feiertag)
            .where(Feiertag.tenant_id == tenant_id)
            .order_by(Feiertag.datum)
        )
        return list(result.scalars().all())

    async def get_feiertag(self, *, tenant_id: UUID, datum: date) -> Optional[Feiertag]:
        result = await self.session.execute(
            select(Feiertag)
            .where(Feiertag.tenant_id == tenant_id)
            .where(Feiertag.datum == datum)
        )
        return result.scalar_one_or_none()

    async def create_feiertag(
        self,
        *,
        tenant_id: UUID,
        datum: date,
        bezeichnung: Optional[str],
        halber_tag: bool = False,
    ) -> Feiertag:
        feiertag = Feiertag(
            tenant_id=tenant_id,
            datum=datum,
            bezeichnung=bezeichnung,
            halber_tag=halber_tag,
        )
        self.session.add(feiertag)
        await self.session.flush()
        return feiertag

    async def feiertage_bulk_importieren(
        self,
        *,
        tenant_id: UUID,
        eintraege: List[tuple[date, str, bool]],
    ) -> int:
        """Idempotenter Bulk-Import: legt nur fehlende Daten an, existierende
        Einträge (inkl. Mandant-Anpassungen) bleiben unangetastet.
        Returns the number of newly created rows."""
        vorhandene = {
            f.datum for f in await self.list_feiertage(tenant_id=tenant_id)
        }
        neu = 0
        for datum, bezeichnung, halber in eintraege:
            if datum in vorhandene:
                continue
            self.session.add(
                Feiertag(
                    tenant_id=tenant_id,
                    datum=datum,
                    bezeichnung=bezeichnung,
                    halber_tag=halber,
                )
            )
            neu += 1
        if neu:
            await self.session.flush()
        return neu

    async def delete_feiertag(self, *, tenant_id: UUID, datum: date) -> Optional[Feiertag]:
        """Löscht den Feiertag; gibt den gelöschten Eintrag zurück (fürs Audit), sonst None."""
        feiertag = await self.get_feiertag(tenant_id=tenant_id, datum=datum)
        if feiertag is None:
            return None
        await self.session.delete(feiertag)
        await self.session.flush()
        return feiertag
