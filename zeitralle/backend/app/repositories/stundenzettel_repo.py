"""
TimeStamps Backend - Stundenzettel Repository (MS 13)

Data access for the weekly project time sheets: lists, inbox, positions,
the approved day sums for the Ist-Abgleich and the rows of the customer
evidence. Every query filters by tenant_id.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, Iterable, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.stundenzettel import Stundenzettel, StundenzettelPos
from app.models.tenant import Tenant


@dataclass(frozen=True)
class PositionEingabe:
    """One cell of the weekly matrix as the user entered it (order x day)."""

    auftrag_id: UUID
    wochentag: int
    stunden: Decimal
    notiz: Optional[str] = None


@dataclass(frozen=True)
class NachweisZeile:
    """Hours of one employee on one day on one order (approved sheets only)."""

    datum: date
    mitarbeiter_name: str
    stunden: Decimal


@dataclass(frozen=True)
class AuftragKopf:
    """Identifying columns of an order, without loading the whole row."""

    name: str
    nummer: Optional[str]
    kunde: Optional[str]


def mitarbeiter_name(name: str, vorname: Optional[str], nachname: Optional[str]) -> str:
    """Same rule as Mitarbeiter.full_name, for queries that only load the name columns."""
    return f"{vorname} {nachname}" if vorname and nachname else name


def _wochen_fenster(von: date, bis: date) -> tuple:
    """A sheet can only lay a day in [von, bis] when its Monday lies at most
    six days before von and not after bis."""
    return (
        Stundenzettel.kw_start >= von - timedelta(days=6),
        Stundenzettel.kw_start <= bis,
    )


class StundenzettelRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_jahr(
        self, tenant_id: UUID, user_id: UUID, jahr: int
    ) -> List[Stundenzettel]:
        """All sheets (every status) whose Monday lies in the year, newest first."""
        stmt = (
            select(Stundenzettel)
            .where(
                Stundenzettel.tenant_id == tenant_id,
                Stundenzettel.user_id == user_id,
                Stundenzettel.kw_start >= date(jahr, 1, 1),
                Stundenzettel.kw_start < date(jahr + 1, 1, 1),
            )
            .order_by(Stundenzettel.kw_start.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_inbox(self, tenant_id: UUID) -> List[Stundenzettel]:
        """Submitted sheets waiting for approval, oldest first."""
        stmt = (
            select(Stundenzettel)
            .where(
                Stundenzettel.tenant_id == tenant_id,
                Stundenzettel.status == "abgegeben",
            )
            .order_by(Stundenzettel.abgegeben_am.asc(), Stundenzettel.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get(self, tenant_id: UUID, id: UUID) -> Optional[Stundenzettel]:
        stmt = select(Stundenzettel).where(
            Stundenzettel.tenant_id == tenant_id, Stundenzettel.id == id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def find_lebenden(
        self, tenant_id: UUID, user_id: UUID, kw_start: date
    ) -> Optional[Stundenzettel]:
        """The sheet of that week that is not storniert."""
        stmt = select(Stundenzettel).where(
            Stundenzettel.tenant_id == tenant_id,
            Stundenzettel.user_id == user_id,
            Stundenzettel.kw_start == kw_start,
            Stundenzettel.status != "storniert",
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create(
        self, *, tenant_id: UUID, user_id: UUID, kw_start: date
    ) -> Stundenzettel:
        bogen = Stundenzettel(
            tenant_id=tenant_id,
            user_id=user_id,
            kw_start=kw_start,
            status="entwurf",
            gesamt_stunden=Decimal("0.00"),
        )
        self.session.add(bogen)
        await self.session.flush()
        return bogen

    async def list_positionen(self, stundenzettel_id: UUID) -> List[StundenzettelPos]:
        stmt = (
            select(StundenzettelPos)
            .where(
                StundenzettelPos.stundenzettel_id == stundenzettel_id,
                StundenzettelPos.is_active.is_(True),
            )
            .order_by(StundenzettelPos.wochentag, StundenzettelPos.created_at, StundenzettelPos.id)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def ersetze_positionen(
        self, bogen: Stundenzettel, positionen: Sequence[PositionEingabe]
    ) -> List[StundenzettelPos]:
        """GoBD-konform: deaktiviert aktive Zellen des Entwurfs (mit tenant_id-Filter)
        und legt die neuen Zeilen aktiv an (nur fuer status='entwurf')."""
        await self.session.execute(
            update(StundenzettelPos)
            .where(
                StundenzettelPos.tenant_id == bogen.tenant_id,
                StundenzettelPos.stundenzettel_id == bogen.id,
                StundenzettelPos.is_active.is_(True),
            )
            .values(is_active=False, updated_at=datetime.now(timezone.utc))
        )
        zeilen = [
            StundenzettelPos(
                tenant_id=bogen.tenant_id,
                stundenzettel_id=bogen.id,
                auftrag_id=position.auftrag_id,
                wochentag=position.wochentag,
                stunden=position.stunden,
                notiz=position.notiz,
            )
            for position in positionen
        ]
        self.session.add_all(zeilen)
        await self.session.flush()
        return zeilen

    async def auftrag_kopf(
        self, tenant_id: UUID, auftrag_ids: Iterable[UUID]
    ) -> Dict[UUID, AuftragKopf]:
        """Orders of the tenant by id; ids of other tenants are simply missing."""
        ids = list(set(auftrag_ids))
        if not ids:
            return {}
        stmt = select(Auftrag.id, Auftrag.name, Auftrag.nummer, Auftrag.kunde).where(
            Auftrag.tenant_id == tenant_id, Auftrag.id.in_(ids)
        )
        zeilen = (await self.session.execute(stmt)).all()
        return {
            auftrag_id: AuftragKopf(name=name, nummer=nummer, kunde=kunde)
            for auftrag_id, name, nummer, kunde in zeilen
        }

    async def mitarbeiter_namen(
        self, tenant_id: UUID, mitarbeiter_ids: Iterable[UUID]
    ) -> Dict[UUID, str]:
        ids = list({mitarbeiter_id for mitarbeiter_id in mitarbeiter_ids if mitarbeiter_id})
        if not ids:
            return {}
        stmt = select(
            Mitarbeiter.id, Mitarbeiter.name, Mitarbeiter.vorname, Mitarbeiter.nachname
        ).where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id.in_(ids))
        zeilen = (await self.session.execute(stmt)).all()
        return {
            mitarbeiter_id: mitarbeiter_name(name, vorname, nachname)
            for mitarbeiter_id, name, vorname, nachname in zeilen
        }

    async def mandant_name(self, tenant_id: UUID) -> Optional[str]:
        stmt = select(Tenant.name).where(Tenant.id == tenant_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def freigegebene_tagesummen(
        self, *, tenant_id: UUID, user_id: UUID, von: date, bis: date
    ) -> Dict[date, int]:
        """Net seconds per local day from the approved sheets of the employee."""
        stmt = (
            select(Stundenzettel.kw_start, StundenzettelPos.wochentag, StundenzettelPos.stunden)
            .join(Stundenzettel, Stundenzettel.id == StundenzettelPos.stundenzettel_id)
            .where(
                Stundenzettel.tenant_id == tenant_id,
                StundenzettelPos.tenant_id == tenant_id,
                StundenzettelPos.is_active.is_(True),
                Stundenzettel.user_id == user_id,
                Stundenzettel.status == "freigegeben",
                *_wochen_fenster(von, bis),
            )
        )
        summen: Dict[date, int] = {}
        for kw_start, wochentag, stunden in (await self.session.execute(stmt)).all():
            tag = kw_start + timedelta(days=wochentag)
            if von <= tag <= bis:
                summen[tag] = summen.get(tag, 0) + int(Decimal(stunden) * 3600)
        return summen

    async def kundennachweis_zeilen(
        self, tenant_id: UUID, auftrag_id: UUID, von: date, bis: date
    ) -> List[NachweisZeile]:
        """Rows of the customer evidence: approved hours on that order."""
        stmt = (
            select(
                Stundenzettel.kw_start,
                StundenzettelPos.wochentag,
                StundenzettelPos.stunden,
                Mitarbeiter.name,
                Mitarbeiter.vorname,
                Mitarbeiter.nachname,
            )
            .join(Stundenzettel, Stundenzettel.id == StundenzettelPos.stundenzettel_id)
            .join(Mitarbeiter, Mitarbeiter.id == Stundenzettel.user_id)
            .where(
                Stundenzettel.tenant_id == tenant_id,
                StundenzettelPos.tenant_id == tenant_id,
                StundenzettelPos.is_active.is_(True),
                Stundenzettel.status == "freigegeben",
                StundenzettelPos.auftrag_id == auftrag_id,
                *_wochen_fenster(von, bis),
            )
        )
        zeilen: List[NachweisZeile] = []
        for kw_start, wochentag, stunden, name, vorname, nachname in (
            await self.session.execute(stmt)
        ).all():
            tag = kw_start + timedelta(days=wochentag)
            if von <= tag <= bis:
                zeilen.append(
                    NachweisZeile(
                        datum=tag,
                        mitarbeiter_name=mitarbeiter_name(name, vorname, nachname),
                        stunden=Decimal(stunden),
                    )
                )
        zeilen.sort(key=lambda zeile: (zeile.datum, zeile.mitarbeiter_name))
        return zeilen
