"""
TimeStamps Backend - Auftrag Repository

Kapselt DB-Zugriffe für Aufträge (Projekte/Baustellen) inkl.
kolonne_id-Zuweisung (AUF-023: Kette Mitarbeiter -> Kolonne -> Auftrag).

Multi-Tenancy: Jede Query erzwingt `tenant_id`-Filterung aus dem JWT.
Schreib-Operationen flushen nur — Commit/Audit übernimmt der Router in
derselben Transaktion (Muster antrag_repo).
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.auftrag_standort import AuftragStandort
from app.models.kolonne import Kolonne

# Status-Werte laut DB-Constraint check_status_values (auftraege)
AUFTRAG_STATUSES = ("aktiv", "pausiert", "abgeschlossen", "archiviert")


class AuftragRepo:
    """Data access for Auftrag. All methods require tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(
        self,
        *,
        tenant_id: UUID,
        is_active: Optional[bool] = None,
        status_filter: Optional[str] = None,
    ) -> List[Auftrag]:
        stmt = select(Auftrag).where(Auftrag.tenant_id == tenant_id)
        if is_active is not None:
            stmt = stmt.where(Auftrag.is_active == is_active)
        if status_filter is not None:
            stmt = stmt.where(Auftrag.status == status_filter)
        stmt = stmt.order_by(Auftrag.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get(
        self, *, tenant_id: UUID, auftrag_id: UUID
    ) -> Optional[Auftrag]:
        stmt = (
            select(Auftrag)
            .where(Auftrag.tenant_id == tenant_id)
            .where(Auftrag.id == auftrag_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_standorte_map(
        self, *, tenant_id: UUID, auftrag_ids: List[UUID]
    ) -> dict[UUID, List[AuftragStandort]]:
        if not auftrag_ids:
            return {}
        stmt = (
            select(AuftragStandort)
            .where(AuftragStandort.tenant_id == tenant_id)
            .where(AuftragStandort.auftrag_id.in_(auftrag_ids))
            .where(AuftragStandort.is_active.is_(True))
            .order_by(AuftragStandort.is_primary.desc(), AuftragStandort.created_at.asc())
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        grouped: dict[UUID, List[AuftragStandort]] = {}
        for row in rows:
            grouped.setdefault(row.auftrag_id, []).append(row)
        return grouped

    async def get_by_nummer(
        self, *, tenant_id: UUID, nummer: str
    ) -> Optional[Auftrag]:
        """Auftrag ueber die tenantweit eindeutige Nummer (Import-Upsert)."""
        stmt = (
            select(Auftrag)
            .where(Auftrag.tenant_id == tenant_id)
            .where(Auftrag.nummer == nummer)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_extern(
        self, *, tenant_id: UUID, extern_quelle: str, extern_id: str
    ) -> Optional[Auftrag]:
        """Auftrag ueber die externe Kennung (API/Webhook-Idempotenz)."""
        stmt = (
            select(Auftrag)
            .where(Auftrag.tenant_id == tenant_id)
            .where(Auftrag.extern_quelle == extern_quelle)
            .where(Auftrag.extern_id == extern_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create(
        self,
        *,
        tenant_id: UUID,
        name: str,
        nummer: Optional[str] = None,
        beschreibung: Optional[str] = None,
        kunde: Optional[str] = None,
        adresse: Optional[str] = None,
        start_datum: Optional[date] = None,
        ende_datum: Optional[date] = None,
        budget_stunden: Optional[Decimal] = None,
        kolonne_id: Optional[UUID] = None,
        arbzg_zeitzone: Optional[str] = None,
        extern_quelle: Optional[str] = None,
        extern_id: Optional[str] = None,
    ) -> Auftrag:
        entry = Auftrag(
            tenant_id=tenant_id,
            name=name,
            nummer=nummer,
            beschreibung=beschreibung,
            kunde=kunde,
            adresse=adresse,
            start_datum=start_datum,
            ende_datum=ende_datum,
            budget_stunden=budget_stunden,
            kolonne_id=kolonne_id,
            arbzg_zeitzone=arbzg_zeitzone,
            extern_quelle=extern_quelle,
            extern_id=extern_id,
            status="aktiv",
            is_active=True,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def update(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        name: Optional[str] = None,
        nummer: Optional[str] = None,
        beschreibung: Optional[str] = None,
        kunde: Optional[str] = None,
        adresse: Optional[str] = None,
        start_datum: Optional[date] = None,
        ende_datum: Optional[date] = None,
        budget_stunden: Optional[Decimal] = None,
        kolonne_id: Optional[UUID] = None,
        kolonne_setzen: bool = False,
        arbzg_zeitzone: Optional[str] = None,
        arbzg_zeitzone_setzen: bool = False,
    ) -> Optional[Auftrag]:
        """Teil-Update: None = Feld unverändert lassen. kolonne_id wird
        nur geändert, wenn kolonne_setzen=True (auch auf None erlaubt).
        arbzg_zeitzone analog (Wave 6: Auftrag-Override setzen/zurücksetzen)."""
        entry = await self.get(tenant_id=tenant_id, auftrag_id=auftrag_id)
        if entry is None:
            return None
        if name is not None:
            entry.name = name
        if nummer is not None:
            entry.nummer = nummer
        if beschreibung is not None:
            entry.beschreibung = beschreibung
        if kunde is not None:
            entry.kunde = kunde
        if adresse is not None:
            entry.adresse = adresse
        if start_datum is not None:
            entry.start_datum = start_datum
        if ende_datum is not None:
            entry.ende_datum = ende_datum
        if budget_stunden is not None:
            entry.budget_stunden = budget_stunden
        if kolonne_setzen:
            entry.kolonne_id = kolonne_id
        if arbzg_zeitzone_setzen:
            entry.arbzg_zeitzone = arbzg_zeitzone
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def set_status(
        self, *, tenant_id: UUID, auftrag_id: UUID, status: str
    ) -> Optional[Auftrag]:
        entry = await self.get(tenant_id=tenant_id, auftrag_id=auftrag_id)
        if entry is None:
            return None
        entry.status = status
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def soft_delete(
        self, *, tenant_id: UUID, auftrag_id: UUID
    ) -> Optional[Auftrag]:
        entry = await self.get(tenant_id=tenant_id, auftrag_id=auftrag_id)
        if entry is None:
            return None
        entry.is_active = False
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def get_kolonne(
        self, *, tenant_id: UUID, kolonne_id: UUID
    ) -> Optional[Kolonne]:
        """Kolonne im eigenen Mandanten (Validierung der Zuweisung)."""
        stmt = (
            select(Kolonne)
            .where(Kolonne.tenant_id == tenant_id)
            .where(Kolonne.id == kolonne_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
