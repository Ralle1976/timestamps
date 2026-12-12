"""
TimeStamps Backend - Planung: Abfragen für Tafel, Konfliktleiste und
Mitarbeiter-Ansicht (MS 9)

Loads a window once and reuses the context for every entry, so the board
does not fire a query per appointment. The employee view is default-deny:
only own resources, only released statuses, only up to the horizon.
"""
from datetime import date, datetime
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_eintrag import PlanEintrag
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.services.planung_konflikt import Konflikt, pruefe_eintrag
from app.services.planung_konflikt_service import PlanungKonfliktService
from app.services.planung_regeln import SICHTBAR_STATUS


class PlanungAbfrageService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.eintrag_repo = PlanEintragRepo(session)
        self.ressourcen = PlanungRessourceRepo(session)
        self.konflikt = PlanungKonfliktService(session)

    async def eintraege(
        self,
        *,
        tenant_id: UUID,
        von: date,
        bis: date,
        kolonne_id: Optional[UUID] = None,
        auftrag_id: Optional[UUID] = None,
        ressource_id: Optional[UUID] = None,
    ) -> List[PlanEintrag]:
        return await self.eintrag_repo.list_in_fenster(
            tenant_id=tenant_id,
            von=von,
            bis=bis,
            kolonne_id=kolonne_id,
            auftrag_id=auftrag_id,
            ressource_id=ressource_id,
        )

    async def konflikte(
        self, *, tenant_id: UUID, von: date, bis: date
    ) -> List[Konflikt]:
        """All conflicts of the window; a double booking is reported once."""
        eintraege = await self.eintrag_repo.list_in_fenster(
            tenant_id=tenant_id, von=von, bis=bis
        )
        ressourcen = {
            ressource.id: ressource
            for eintrag in eintraege
            for ressource in eintrag.ressourcen
        }
        if not eintraege or not ressourcen:
            return []
        kontext = await self.konflikt.kontext(
            tenant_id=tenant_id,
            ressourcen=list(ressourcen.values()),
            von=von,
            bis=bis,
        )
        gesehen = set()
        ergebnis: List[Konflikt] = []
        for eintrag in eintraege:
            pruefungen = self.konflikt.pruefungen_bauen(
                eintrag.ressourcen, kontext, ausschluss_id=eintrag.id
            )
            for konflikt in pruefe_eintrag(
                eintrag.start, eintrag.ende, pruefungen, freie_tage=kontext.feiertage
            ):
                schluessel = self._schluessel(eintrag, konflikt)
                if schluessel in gesehen:
                    continue
                gesehen.add(schluessel)
                ergebnis.append(konflikt)
        ergebnis.sort(key=lambda k: (k.grad != "blockiert", k.datum or date.min))
        return ergebnis

    def _schluessel(self, eintrag: PlanEintrag, konflikt: Konflikt):
        """Double bookings hit both sides; everything else stays per entry."""
        if konflikt.typ == "doppelt_gebucht":
            return (konflikt.typ, konflikt.ressource_id, frozenset({eintrag.id, konflikt.eintrag_id}))
        return (konflikt.typ, konflikt.ressource_id, konflikt.datum, eintrag.id)

    async def eigene_ressourcen(
        self, *, tenant_id: UUID, mitarbeiter_id: UUID
    ) -> List:
        return await self.ressourcen.list_for_mitarbeiter(
            tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id
        )

    async def meine_termine(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        von: date,
        bis: date,
        sichtbar_bis: datetime,
    ) -> List[PlanEintrag]:
        """Own entries, released statuses, nothing beyond the horizon."""
        eigene = await self.eigene_ressourcen(tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id)
        termine: Dict[UUID, PlanEintrag] = {}
        for ressource in eigene:
            for eintrag in await self.eintrag_repo.list_in_fenster(
                tenant_id=tenant_id, von=von, bis=bis, ressource_id=ressource.id
            ):
                if eintrag.status not in SICHTBAR_STATUS or eintrag.start > sichtbar_bis:
                    continue
                termine[eintrag.id] = eintrag
        return sorted(termine.values(), key=lambda eintrag: eintrag.start)

    async def eigener_termin(
        self, *, tenant_id: UUID, mitarbeiter_id: UUID, eintrag_id: UUID
    ) -> Optional[PlanEintrag]:
        """Only an entry that carries the caller's own resource (404 otherwise)."""
        eintrag = await self.eintrag_repo.get(tenant_id=tenant_id, eintrag_id=eintrag_id)
        if eintrag is None:
            return None
        eigene = await self.eigene_ressourcen(tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id)
        eigene_ids = {ressource.id for ressource in eigene}
        if not any(ressource.id in eigene_ids for ressource in eintrag.ressourcen):
            return None
        return eintrag
