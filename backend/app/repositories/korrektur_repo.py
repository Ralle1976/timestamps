"""Data access for KorrekturAntrag. All reads are tenant-scoped."""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.korrektur_antrag import KorrekturAntrag


class KorrekturRepo:
    """Persistenz des Korrektur-Workflows.

    Schreibmethoden flushen nur; Commit/Rollback und Audit-Log gehoeren in
    die Transaktion des Routers (GoBD: kein Zustandwechsel ohne Audit).
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        zeiteintrag_id: UUID,
        feld: str,
        alt_wert: Dict[str, Any],
        neu_wert: Dict[str, Any],
        grund: str,
    ) -> KorrekturAntrag:
        antrag = KorrekturAntrag(
            tenant_id=tenant_id,
            user_id=user_id,
            zeiteintrag_id=zeiteintrag_id,
            feld=feld,
            alt_wert=alt_wert,
            neu_wert=neu_wert,
            grund=grund,
            status="offen",
        )
        self.session.add(antrag)
        await self.session.flush()
        return antrag

    async def get(
        self,
        *,
        tenant_id: UUID,
        antrag_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> Optional[KorrekturAntrag]:
        stmt = (
            select(KorrekturAntrag)
            .where(KorrekturAntrag.tenant_id == tenant_id)
            .where(KorrekturAntrag.id == antrag_id)
        )
        if user_id is not None:
            stmt = stmt.where(KorrekturAntrag.user_id == user_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[KorrekturAntrag]:
        stmt = (
            select(KorrekturAntrag)
            .where(KorrekturAntrag.tenant_id == tenant_id)
            .where(KorrekturAntrag.user_id == user_id)
        )
        if status is not None:
            stmt = stmt.where(KorrekturAntrag.status == status)
        stmt = stmt.order_by(
            KorrekturAntrag.created_at.desc(), KorrekturAntrag.id.desc()
        ).limit(limit)
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_inbox(
        self,
        *,
        tenant_id: UUID,
        statuses: tuple[str, ...] = ("offen", "rueckfrage"),
        limit: int = 200,
    ) -> List[KorrekturAntrag]:
        """Alle Antraege, die auf eine Entscheidung warten (Sachbearbeiter)."""
        stmt = (
            select(KorrekturAntrag)
            .where(KorrekturAntrag.tenant_id == tenant_id)
            .where(KorrekturAntrag.status.in_(statuses))
            .order_by(
                KorrekturAntrag.created_at.asc(), KorrekturAntrag.id.asc()
            )
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def offene_fuer_eintraege(
        self, *, tenant_id: UUID, entry_ids: List[UUID]
    ) -> List[KorrekturAntrag]:
        """Offene/Rueckfrage-Antraege zu einer Menge von Eintraegen (Matrix)."""
        if not entry_ids:
            return []
        stmt = (
            select(KorrekturAntrag)
            .where(KorrekturAntrag.tenant_id == tenant_id)
            .where(KorrekturAntrag.zeiteintrag_id.in_(entry_ids))
            .where(KorrekturAntrag.status.in_(("offen", "rueckfrage")))
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def zaehle_status(self, *, tenant_id: UUID) -> dict[str, int]:
        stmt = (
            select(KorrekturAntrag.status, func.count())
            .where(KorrekturAntrag.tenant_id == tenant_id)
            .group_by(KorrekturAntrag.status)
        )
        return {
            status: count
            for status, count in (await self.session.execute(stmt)).all()
        }

    async def set_status(
        self,
        *,
        tenant_id: UUID,
        antrag_id: UUID,
        status: str,
        entschieden_von: Optional[UUID] = None,
        entschieden_am: Optional[datetime] = None,
        entscheidung_notiz: Optional[str] = None,
        rueckfrage: Optional[str] = None,
        antwort: Optional[str] = None,
        user_id: Optional[UUID] = None,
    ) -> Optional[KorrekturAntrag]:
        antrag = await self.get(
            tenant_id=tenant_id, antrag_id=antrag_id, user_id=user_id
        )
        if antrag is None:
            return None
        antrag.status = status
        antrag.updated_at = datetime.now(timezone.utc)
        if entschieden_von is not None:
            antrag.entschieden_von = entschieden_von
        if entschieden_am is not None:
            antrag.entschieden_am = entschieden_am
        if entscheidung_notiz is not None:
            antrag.entscheidung_notiz = entscheidung_notiz
        if rueckfrage is not None:
            antrag.rueckfrage = rueckfrage
        if antwort is not None:
            antrag.antwort = antwort
        await self.session.flush()
        return antrag
