"""
TimeStamps Backend - Projekt-Stundenzettel Service (MS 13)

What the employee does with the sheet: create the draft of a week, fill the
weekly matrix, and fetch the customer evidence of an order. The approval
transitions live in stundenzettel_workflow.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.stundenzettel_repo import NachweisZeile, PositionEingabe
from app.schemas.stundenzettel import StundenzettelDetail
from app.services.stundenzettel_basis import StundenzettelBasisService
from app.services.stundenzettel_regeln import (
    StundenzettelFehler,
    gesamt_stunden,
    matrixbild,
    pruefe_kw_start,
    pruefe_positionen,
)

ENTITAET = "stundenzettel"


@dataclass(frozen=True)
class KundennachweisDaten:
    """Everything the customer evidence PDF needs, already tenant-checked."""

    auftrag_id: UUID
    auftrag_name: str
    auftrag_nummer: Optional[str]
    kunde: Optional[str]
    mandant: str
    von: date
    bis: date
    zeilen: Sequence[NachweisZeile]


class StundenzettelService(StundenzettelBasisService):
    """Draft and matrix of one employee."""

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    async def anlegen(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        kw_start: date,
        heute: date,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> StundenzettelDetail:
        """Creates the draft of a week. 409 while a live sheet exists, 422 for
        a date that is not a Monday or a week entirely in the future."""
        pruefe_kw_start(kw_start, heute)
        if await self.repo.find_lebenden(tenant_id, user_id, kw_start) is not None:
            raise StundenzettelFehler(
                409, "Für diese Woche gibt es bereits einen Stundenzettel."
            )
        bogen = await self.repo.create(tenant_id=tenant_id, user_id=user_id, kw_start=kw_start)
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="stundenzettel_angelegt",
            entitaet_typ=ENTITAET,
            entitaet_id=bogen.id,
            neuer_wert={"kw_start": kw_start.isoformat()},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        await self.session.flush()
        return await self.detail(tenant_id, bogen)

    async def setze_positionen(
        self,
        *,
        tenant_id: UUID,
        bogen_id: UUID,
        user_id: UUID,
        positionen: Sequence[PositionEingabe],
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> StundenzettelDetail:
        """Replaces the whole matrix of a draft; hours of 0 are dropped."""
        bogen = await self.bogen_oder_404(tenant_id, bogen_id)
        self.nur_entwurf(bogen)
        eingaben = [position for position in positionen if Decimal(str(position.stunden)) > 0]
        auftraege = await self.repo.auftrag_kopf(
            tenant_id, {position.auftrag_id for position in eingaben}
        )
        pruefe_positionen(eingaben, set(auftraege))
        await self.repo.ersetze_positionen(bogen, eingaben)
        # keep the head current for the draft; submit freezes the value
        bogen.gesamt_stunden = gesamt_stunden(eingaben)
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="stundenzettel_positionen_gesetzt",
            entitaet_typ=ENTITAET,
            entitaet_id=bogen.id,
            neuer_wert=matrixbild(bogen.kw_start, eingaben),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        await self.session.flush()
        return await self.detail(tenant_id, bogen)

    async def kundennachweis(
        self, *, tenant_id: UUID, auftrag_id: UUID, von: date, bis: date
    ) -> KundennachweisDaten:
        """Rows of the customer evidence; 404 without approved hours."""
        if von > bis:
            raise StundenzettelFehler(422, "Der Zeitraum beginnt nach seinem Ende.")
        auftrag = (await self.repo.auftrag_kopf(tenant_id, [auftrag_id])).get(auftrag_id)
        if auftrag is None:
            raise StundenzettelFehler(404, "Der Auftrag wurde nicht gefunden.")
        zeilen = await self.repo.kundennachweis_zeilen(tenant_id, auftrag_id, von, bis)
        if not zeilen:
            raise StundenzettelFehler(
                404, "Für diesen Auftrag liegen im Zeitraum keine freigegebenen Stunden vor."
            )
        return KundennachweisDaten(
            auftrag_id=auftrag_id,
            auftrag_name=auftrag.name,
            auftrag_nummer=auftrag.nummer,
            kunde=auftrag.kunde,
            mandant=await self.repo.mandant_name(tenant_id) or "",
            von=von,
            bis=bis,
            zeilen=zeilen,
        )
