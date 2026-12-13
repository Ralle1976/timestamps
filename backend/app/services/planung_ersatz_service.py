"""
TimeStamps Backend - Planung: Ersatzvorschläge (MS 9)

When someone is ill or on vacation the planner needs a free qualified
replacement. Candidates are active resources of the same type; a candidate
qualifies only if the swapped entry has no blocking conflict.
"""
from typing import List
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_eintrag import PlanEintrag
from app.models.ressource import Ressource
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.services.planung_fehler import Ungueltig
from app.services.planung_konflikt import blockiert, lokale_tage, pruefe_eintrag
from app.services.planung_konflikt_service import PlanungKonfliktService


class PlanungErsatzService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.ressourcen = PlanungRessourceRepo(session)
        self.konflikt = PlanungKonfliktService(session)

    async def vorschlaege(
        self, *, tenant_id: UUID, eintrag: PlanEintrag, ressource_id: UUID
    ) -> List[Ressource]:
        zugeordnet = {r.id: r for r in eintrag.ressourcen}
        zu_ersetzen = zugeordnet.get(ressource_id)
        if zu_ersetzen is None:
            raise Ungueltig("ressource_id ist diesem Termin nicht zugeordnet")

        kandidaten = [
            r for r in await self.ressourcen.list(
                tenant_id=tenant_id, typ=zu_ersetzen.typ, ist_aktiv=True
            )
            if r.id not in zugeordnet
        ]
        if not kandidaten:
            return []

        # one context for every candidate: occupancy, blocked days, absences
        tage = lokale_tage(eintrag.start, eintrag.ende)
        kontext = await self.konflikt.kontext(
            tenant_id=tenant_id,
            ressourcen=[*kandidaten, *eintrag.ressourcen],
            von=tage[0],
            bis=tage[-1],
            ausschluss_id=eintrag.id,
        )
        verbleibend = [r for r in eintrag.ressourcen if r.id != ressource_id]

        vorschlaege: List[Ressource] = []
        for kandidat in kandidaten:
            konflikte = pruefe_eintrag(
                eintrag.start,
                eintrag.ende,
                self.konflikt.pruefungen_bauen(
                    [kandidat, *verbleibend], kontext, ausschluss_id=eintrag.id
                ),
                freie_tage=kontext.feiertage,
            )
            if not blockiert(konflikte):
                vorschlaege.append(kandidat)
        return vorschlaege
