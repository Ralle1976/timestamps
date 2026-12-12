"""
TimeStamps Backend - Hinweis Repository (MS 13)

Data access for the hint rules, the quittungen and the daily digest. Every
query filters by tenant_id; aggregates run in the database so that a tenant
with many employees stays cheap - the bell asks for the counts often.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional, Sequence, Set
from uuid import UUID

from sqlalchemy import case, extract, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.auftrag import Auftrag
from app.models.hinweis import HinweisQuittung, MitarbeiterZertifikat
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.stundenzettel import Stundenzettel, StundenzettelPos
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag

# How far back a forgotten stamp is still reported (a month end included).
STEMPEL_FENSTER_TAGE = 40
STEMPEL_TYPEN = ("kommen", "gehen", "pause_start", "pause_ende")


class HinweisRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    # --- rows the rules look at -------------------------------------------

    async def stempel_kandidaten(self, *, tenant_id: UUID, jetzt: datetime) -> list[Zeiteintrag]:
        """Per employee the last kommen/gehen and the last pause_start/pause_ende
        since STEMPEL_FENSTER_TAGE (not storniert).

        An open stamp is always one of these two: the FIFO pairing ends on an
        open stamp exactly when the last stamp of its group is an opening one.
        """
        gruppe = case((Zeiteintrag.typ.in_(("kommen", "gehen")), "schicht"), else_="pause")
        stmt = (
            select(Zeiteintrag)
            .where(
                Zeiteintrag.tenant_id == tenant_id,
                Zeiteintrag.is_storniert.is_(False),
                Zeiteintrag.typ.in_(STEMPEL_TYPEN),
                Zeiteintrag.timestamp >= jetzt - timedelta(days=STEMPEL_FENSTER_TAGE),
            )
            .distinct(Zeiteintrag.user_id, gruppe)
            .order_by(Zeiteintrag.user_id, gruppe, Zeiteintrag.timestamp.desc(), Zeiteintrag.id.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def offene_antraege(self, *, tenant_id: UUID, vor: datetime) -> list[Antrag]:
        """Requests with status offen, created at or before 'vor'."""
        stmt = select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.status == "offen",
            Antrag.created_at <= vor,
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def offene_korrekturantraege(self, *, tenant_id: UUID, vor: datetime) -> list[KorrekturAntrag]:
        """Correction requests waiting for a decision or for an answer."""
        stmt = select(KorrekturAntrag).where(
            KorrekturAntrag.tenant_id == tenant_id,
            KorrekturAntrag.status.in_(("offen", "rueckfrage")),
            KorrekturAntrag.created_at <= vor,
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def ablaufende_zertifikate(self, *, tenant_id: UUID, bis: date) -> list[MitarbeiterZertifikat]:
        """Active certificates with an expiry date up to 'bis' - expired ones
        included, they are the critical hints."""
        stmt = (
            select(MitarbeiterZertifikat)
            .where(
                MitarbeiterZertifikat.tenant_id == tenant_id,
                MitarbeiterZertifikat.is_active.is_(True),
                MitarbeiterZertifikat.gueltig_bis.is_not(None),
                MitarbeiterZertifikat.gueltig_bis <= bis,
            )
            .order_by(MitarbeiterZertifikat.gueltig_bis)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def auftraege_mit_budget(self, *, tenant_id: UUID) -> list[Auftrag]:
        """Only orders with budget_stunden > 0 are compared with their budget."""
        stmt = select(Auftrag).where(Auftrag.tenant_id == tenant_id, Auftrag.budget_stunden > 0)
        return list((await self.session.execute(stmt)).scalars().all())

    async def ist_stunden_je_auftrag(
        self, *, tenant_id: UUID, auftrag_ids: Sequence[UUID]
    ) -> dict[UUID, Decimal]:
        """Booked hours per order: closed, not storniert shift-B bookings plus
        the positions of approved time sheets (open bookings have no duration)."""
        if not auftrag_ids:
            return {}
        stunden = extract("epoch", Zeitbuchung.end_zeit - Zeitbuchung.start_zeit) / 3600.0
        buchungen = (
            select(Zeitbuchung.auftrag_id, func.sum(stunden))
            .where(
                Zeitbuchung.tenant_id == tenant_id,
                Zeitbuchung.auftrag_id.in_(auftrag_ids),
                Zeitbuchung.is_storniert.is_(False),
                Zeitbuchung.end_zeit.is_not(None),
            )
            .group_by(Zeitbuchung.auftrag_id)
        )
        zettel = (
            select(StundenzettelPos.auftrag_id, func.sum(StundenzettelPos.stunden))
            .join(Stundenzettel, Stundenzettel.id == StundenzettelPos.stundenzettel_id)
            .where(
                Stundenzettel.tenant_id == tenant_id,
                StundenzettelPos.tenant_id == tenant_id,
                StundenzettelPos.is_active.is_(True),
                Stundenzettel.status == "freigegeben",
                StundenzettelPos.auftrag_id.in_(auftrag_ids),
            )
            .group_by(StundenzettelPos.auftrag_id)
        )
        summen: dict[UUID, Decimal] = {}
        for abfrage in (buchungen, zettel):
            for auftrag_id, wert in (await self.session.execute(abfrage)).all():
                summen[auftrag_id] = summen.get(auftrag_id, Decimal(0)) + Decimal(str(wert))
        return summen

    async def kontosalden(self, *, tenant_id: UUID) -> list[tuple[UUID, Decimal]]:
        """Sum(ist - soll) over all account months, per employee."""
        stmt = (
            select(
                Arbeitszeitkonto.user_id,
                func.sum(Arbeitszeitkonto.ist_stunden - Arbeitszeitkonto.soll_stunden),
            )
            .where(Arbeitszeitkonto.tenant_id == tenant_id)
            .group_by(Arbeitszeitkonto.user_id)
        )
        return [(user_id, Decimal(str(saldo))) for user_id, saldo in (await self.session.execute(stmt)).all()]

    async def mitarbeiter_namen(
        self, *, tenant_id: UUID, user_ids: Sequence[UUID]
    ) -> dict[UUID, str]:
        """Display names of the employees (built like Mitarbeiter.full_name)."""
        if not user_ids:
            return {}
        stmt = select(
            Mitarbeiter.id, Mitarbeiter.name, Mitarbeiter.vorname, Mitarbeiter.nachname
        ).where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id.in_(user_ids))
        return {
            row.id: f"{row.vorname} {row.nachname}" if row.vorname and row.nachname else row.name
            for row in (await self.session.execute(stmt)).all()
        }

    # --- quittungen ---------------------------------------------------------

    async def quittierte_schluessel(self, *, tenant_id: UUID, jetzt: datetime) -> Set[str]:
        """Keys of the quittungen that still hide their hint."""
        stmt = select(HinweisQuittung.schluessel).where(
            HinweisQuittung.tenant_id == tenant_id,
            HinweisQuittung.gueltig_bis > jetzt,
        )
        return set((await self.session.execute(stmt)).scalars().all())

    async def quittierung_speichern(
        self,
        *,
        tenant_id: UUID,
        schluessel: str,
        regel: str,
        schwere: str,
        entitaet_typ: str,
        entitaet_id: Optional[UUID],
        quittiert_von: Optional[UUID],
        grund: Optional[str],
        jetzt: datetime,
        gueltig_bis: datetime,
    ) -> UUID:
        """Inserts the quittung of a key or refreshes an existing one (upsert,
        so a double click cannot hit the unique index). Returns its id."""
        stmt = (
            pg_insert(HinweisQuittung)
            .values(
                tenant_id=tenant_id,
                schluessel=schluessel,
                regel=regel,
                schwere=schwere,
                entitaet_typ=entitaet_typ,
                entitaet_id=entitaet_id,
                quittiert_von=quittiert_von,
                grund=grund,
                quittiert_am=jetzt,
                gueltig_bis=gueltig_bis,
            )
            .on_conflict_do_update(
                index_elements=[HinweisQuittung.tenant_id, HinweisQuittung.schluessel],
                set_={
                    "quittiert_von": quittiert_von,
                    "grund": grund,
                    "quittiert_am": jetzt,
                    "gueltig_bis": gueltig_bis,
                },
            )
            .returning(HinweisQuittung.id)
        )
        return (await self.session.execute(stmt)).scalar_one()

    # --- daily digest -------------------------------------------------------

    async def aktive_admins(self, *, tenant_id: UUID) -> list[tuple[UUID, str]]:
        """(id, email) of the active admins of the tenant - the digest recipients."""
        stmt = select(Mitarbeiter.id, Mitarbeiter.email).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.rolle == "admin",
            Mitarbeiter.is_active.is_(True),
        )
        return [(row.id, row.email) for row in (await self.session.execute(stmt)).all()]

