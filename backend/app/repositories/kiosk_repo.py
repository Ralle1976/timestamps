"""
TimeStamps Backend - Kiosk Repository (MS 13)

Data access for kiosk accesses (PIN/badge), the tenant-wide login lock and the
reads the kiosk terminal needs. Nothing in here decides anything; the rules
live in app/services/kiosk_pin.py and app/services/kiosk_service.py.

Multi-Tenancy: every query filters by tenant_id, never by request body alone.
"""
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.kiosk_zugang import KioskLoginSperre, KioskZugang
from app.models.mitarbeiter import Mitarbeiter


class KioskRepo:
    """Data access for KioskZugang, KioskLoginSperre and kiosk reads."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # --- login lock -------------------------------------------------------

    async def login_sperre(self, *, tenant_id: UUID) -> Optional[KioskLoginSperre]:
        result = await self.session.execute(
            select(KioskLoginSperre).where(KioskLoginSperre.tenant_id == tenant_id)
        )
        return result.scalar_one_or_none()

    async def zaehle_fehlversuch(
        self, *, tenant_id: UUID, jetzt: datetime, max_fehlversuche: int, sperrdauer: timedelta
    ) -> Tuple[int, Optional[datetime]]:
        """One UPSERT counts the failed attempt and returns (counter, locked until).

        The increment happens inside the statement, so parallel failed attempts
        of several workers cannot get lost. Rules (mirrored by
        kiosk_pin.werte_fehlversuch_aus): an expired lock restarts at 1, reaching
        max_fehlversuche locks until jetzt + sperrdauer.
        """
        sperre = KioskLoginSperre
        zaehler = case(
            (and_(sperre.gesperrt_bis.is_not(None), sperre.gesperrt_bis <= jetzt), 1),
            else_=sperre.fehlversuche + 1,
        )
        stmt = (
            pg_insert(sperre)
            .values(tenant_id=tenant_id, fehlversuche=1, gesperrt_bis=None, updated_at=jetzt)
            .on_conflict_do_update(
                index_elements=[sperre.tenant_id],
                set_={
                    "fehlversuche": zaehler,
                    "gesperrt_bis": case(
                        (zaehler >= max_fehlversuche, jetzt + sperrdauer), else_=None
                    ),
                    "updated_at": jetzt,
                },
            )
            .returning(sperre.fehlversuche, sperre.gesperrt_bis)
        )
        row = (await self.session.execute(stmt)).one()
        return row[0], row[1]

    async def setze_erfolg(self, *, tenant_id: UUID, jetzt: datetime) -> None:
        """A successful login clears counter and lock; creates no row."""
        await self.session.execute(
            update(KioskLoginSperre)
            .where(KioskLoginSperre.tenant_id == tenant_id)
            .values(fehlversuche=0, gesperrt_bis=None, updated_at=jetzt)
        )

    # --- session ----------------------------------------------------------

    async def zugaenge_mit_pin(self, *, tenant_id: UUID) -> List[Tuple[KioskZugang, Mitarbeiter]]:
        """Every access of the tenant that has a PIN; the PIN names nobody,
        so the service compares against each of them."""
        stmt = (
            select(KioskZugang, Mitarbeiter)
            .join(Mitarbeiter, Mitarbeiter.id == KioskZugang.mitarbeiter_id)
            .where(KioskZugang.tenant_id == tenant_id)
            .where(KioskZugang.pin_hash.is_not(None))
            .where(Mitarbeiter.tenant_id == tenant_id)
            .order_by(KioskZugang.mitarbeiter_id)
        )
        result = await self.session.execute(stmt)
        return [(zugang, mitarbeiter) for zugang, mitarbeiter in result.all()]

    async def finde_badge(
        self, *, tenant_id: UUID, badge_hash: str
    ) -> Optional[Tuple[KioskZugang, Mitarbeiter]]:
        stmt = (
            select(KioskZugang, Mitarbeiter)
            .join(Mitarbeiter, Mitarbeiter.id == KioskZugang.mitarbeiter_id)
            .where(KioskZugang.tenant_id == tenant_id)
            .where(KioskZugang.badge_hash == badge_hash)
            .where(Mitarbeiter.tenant_id == tenant_id)
        )
        result = await self.session.execute(stmt)
        return result.first()

    async def get_mitarbeiter(
        self, *, tenant_id: UUID, mitarbeiter_id: UUID
    ) -> Optional[Mitarbeiter]:
        result = await self.session.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id == mitarbeiter_id
            )
        )
        return result.scalar_one_or_none()

    async def stempel_berechtigte_mitarbeiter(self, *, tenant_id: UUID) -> List[Mitarbeiter]:
        result = await self.session.execute(
            select(Mitarbeiter)
            .where(Mitarbeiter.tenant_id == tenant_id)
            .where(Mitarbeiter.is_active.is_(True))
            .where(Mitarbeiter.erfasst_eigene_zeit.is_(True))
            .order_by(Mitarbeiter.id)
        )
        return list(result.scalars().all())

    # --- terminal reads ---------------------------------------------------

    async def aktive_auftraege(self, *, tenant_id: UUID, limit: int = 200) -> List[Auftrag]:
        result = await self.session.execute(
            select(Auftrag)
            .where(Auftrag.tenant_id == tenant_id)
            .where(Auftrag.status == "aktiv")
            .where(Auftrag.is_active.is_(True))
            .order_by(Auftrag.name, Auftrag.nummer)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def auftrag_name(self, *, tenant_id: UUID, auftrag_id: UUID) -> Optional[str]:
        result = await self.session.execute(
            select(Auftrag.name).where(
                Auftrag.tenant_id == tenant_id, Auftrag.id == auftrag_id
            )
        )
        return result.scalar_one_or_none()

    # --- administration ---------------------------------------------------

    async def get_zugang(
        self, *, tenant_id: UUID, mitarbeiter_id: UUID
    ) -> Optional[KioskZugang]:
        result = await self.session.execute(
            select(KioskZugang).where(
                KioskZugang.tenant_id == tenant_id, KioskZugang.mitarbeiter_id == mitarbeiter_id
            )
        )
        return result.scalar_one_or_none()

    async def alle_zugaenge(self, *, tenant_id: UUID) -> List[KioskZugang]:
        result = await self.session.execute(
            select(KioskZugang).where(KioskZugang.tenant_id == tenant_id)
        )
        return list(result.scalars().all())

    async def verwaltung_zeilen(
        self, *, tenant_id: UUID
    ) -> List[Tuple[Mitarbeiter, Optional[KioskZugang]]]:
        """Employees who may stamp their own time, with their access if any.

        Employees without a row are listed too, so the page can issue a PIN or
        badge for them; accesses whose stamp permission was revoked later stay
        visible instead of becoming unmanaged.
        """
        stmt = (
            select(Mitarbeiter, KioskZugang)
            .outerjoin(
                KioskZugang,
                and_(
                    KioskZugang.mitarbeiter_id == Mitarbeiter.id,
                    KioskZugang.tenant_id == Mitarbeiter.tenant_id,
                ),
            )
            .where(Mitarbeiter.tenant_id == tenant_id)
            .where(
                or_(Mitarbeiter.erfasst_eigene_zeit.is_(True), KioskZugang.id.is_not(None))
            )
            .order_by(
                func.coalesce(Mitarbeiter.nachname, Mitarbeiter.name),
                func.coalesce(Mitarbeiter.vorname, ""),
                Mitarbeiter.id,
            )
        )
        result = await self.session.execute(stmt)
        return [(mitarbeiter, zugang) for mitarbeiter, zugang in result.all()]

    def erzeuge_zugang(self, *, tenant_id: UUID, mitarbeiter_id: UUID) -> KioskZugang:
        zugang = KioskZugang(tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id)
        self.session.add(zugang)
        return zugang
