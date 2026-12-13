"""
TimeStamps Backend - Planung: Kapazitaetsrechnung mit DB-Anbindung (MS 9)

Loads resources, the tenant calendar, holidays, blocked days and the hours
already planned in the window; the pure rule lives in planung_kapazitaet.
"""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ressource import Ressource
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.services.planung_kapazitaet import (
    Kapazitaet,
    KapazitaetsRessource,
    rechne_kapazitaet,
    verteilte_stunden,
)

STANDARD_ARBEITSTAGE = ("mo", "di", "mi", "do", "fr")


class PlanungKapazitaetService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.ressourcen = PlanungRessourceRepo(session)
        self.eintraege = PlanEintragRepo(session)
        self.stammdaten = PlanungStammdatenRepo(session)

    async def kapazitaet(
        self,
        *,
        tenant_id: UUID,
        von: date,
        bis: date,
        kolonne_id: Optional[UUID] = None,
        ressourcen_ids: Optional[Sequence[UUID]] = None,
        mitarbeiter_anzahl: Optional[int] = None,
        maschinen_anzahl: Optional[int] = None,
    ) -> Kapazitaet:
        ressourcen = await self._ressourcen(
            tenant_id=tenant_id,
            kolonne_id=kolonne_id,
            ressourcen_ids=ressourcen_ids,
        )
        kalender = await self.stammdaten.get_kalender(tenant_id=tenant_id)
        feiertage = await self.stammdaten.feiertage(tenant_id=tenant_id, von=von, bis=bis)
        mitarbeiter_ids = [
            r.mitarbeiter_id for r in ressourcen
            if r.typ == "mitarbeiter" and r.mitarbeiter_id is not None
        ]
        abwesenheiten = await self.stammdaten.abwesenheiten(
            tenant_id=tenant_id, mitarbeiter_ids=mitarbeiter_ids, von=von, bis=bis
        )
        gesperrt = await self._gesperrte_tage(
            tenant_id=tenant_id,
            ressourcen=ressourcen,
            abwesenheiten=abwesenheiten,
            von=von,
            bis=bis,
        )

        kapazitaetsressourcen = [
            self._kapazitaetsressource(r, kalender, gesperrt.get(r.id, frozenset()))
            for r in ressourcen
        ]

        geplant: Dict[date, Decimal] = defaultdict(Decimal)
        for eintrag in await self.eintraege.list_fuer_ressourcen(
            tenant_id=tenant_id,
            ressource_ids=[r.id for r in ressourcen],
            von=von,
            bis=bis,
        ):
            for tag, stunden in verteilte_stunden(eintrag.start, eintrag.ende):
                if von <= tag <= bis:
                    geplant[tag] += stunden

        faktoren, hinweise = self._faktoren(ressourcen, mitarbeiter_anzahl, maschinen_anzahl)
        return rechne_kapazitaet(
            von,
            bis,
            kapazitaetsressourcen,
            geplant,
            feiertage,
            faktoren=faktoren,
            hinweise=hinweise,
        )

    async def _ressourcen(
        self,
        *,
        tenant_id: UUID,
        kolonne_id: Optional[UUID],
        ressourcen_ids: Optional[Sequence[UUID]],
    ) -> List[Ressource]:
        if ressourcen_ids:
            eindeutig = list(dict.fromkeys(ressourcen_ids))
            nach_id = await self.ressourcen.list_by_ids(tenant_id=tenant_id, ids=eindeutig)
            return [nach_id[rid] for rid in eindeutig if rid in nach_id]
        if kolonne_id is not None:
            return await self.ressourcen.list(
                tenant_id=tenant_id, kolonne_id=kolonne_id, ist_aktiv=True
            )
        return await self.ressourcen.list(tenant_id=tenant_id, ist_aktiv=True)

    async def _gesperrte_tage(
        self,
        *,
        tenant_id: UUID,
        ressourcen: Sequence[Ressource],
        abwesenheiten: Dict[UUID, List[tuple]],
        von: date,
        bis: date,
    ) -> Dict[UUID, frozenset]:
        """Days a resource is not available: blocked entries and absences."""
        tage: Dict[UUID, set] = defaultdict(set)
        for sperrzeit in await self.stammdaten.sperrzeiten_zu_ressourcen(
            tenant_id=tenant_id,
            ressource_ids=[r.id for r in ressourcen],
            von=von,
            bis=bis,
        ):
            tage[sperrzeit.ressource_id].update(_tage(sperrzeit.von, sperrzeit.bis, von, bis))
        for ressource in ressourcen:
            if ressource.typ != "mitarbeiter" or ressource.mitarbeiter_id is None:
                continue
            for abwesenheit_von, abwesenheit_bis in abwesenheiten.get(ressource.mitarbeiter_id, ()):
                tage[ressource.id].update(_tage(abwesenheit_von, abwesenheit_bis, von, bis))
        return {ressource_id: frozenset(tage[ressource_id]) for ressource_id in tage}

    def _kapazitaetsressource(self, ressource: Ressource, kalender, gesperrt: frozenset) -> KapazitaetsRessource:
        tages_soll = ressource.tages_soll_stunden
        if tages_soll is None and kalender is not None:
            tages_soll = kalender.tages_soll
        arbeitstage = ressource.arbeitstage_liste
        if arbeitstage is None and kalender is not None:
            arbeitstage = kalender.arbeitstage_liste
        return KapazitaetsRessource(
            typ=ressource.typ,
            tages_soll=Decimal(tages_soll) if tages_soll is not None else None,
            arbeitstage=tuple(arbeitstage) if arbeitstage else STANDARD_ARBEITSTAGE,
            gesperrt=gesperrt,
        )

    def _faktoren(
        self,
        ressourcen: Sequence[Ressource],
        mitarbeiter_anzahl: Optional[int],
        maschinen_anzahl: Optional[int],
    ):
        """What-if factors per resource type plus the matching note."""
        faktoren: Dict[str, Decimal] = {}
        hinweise: List[str] = []
        for typ, anzahl, label in (
            ("mitarbeiter", mitarbeiter_anzahl, "Mitarbeiter"),
            ("maschine", maschinen_anzahl, "Maschinen"),
        ):
            if anzahl is None:
                continue
            vorhanden = sum(1 for r in ressourcen if r.typ == typ)
            if vorhanden == 0:
                hinweise.append(
                    f"What-if für {label} nicht angewendet – keine Ressource dieses Typs in der Auswahl"
                )
                continue
            faktoren[typ] = Decimal(anzahl) / Decimal(vorhanden)
            hinweise.append(f"What-if: {anzahl} statt {vorhanden} {label}")
        return faktoren, hinweise


def _tage(von: date, bis: date, fenster_von: date, fenster_bis: date) -> List[date]:
    """Calendar days of [von, bis] clipped to the window."""
    erster = max(von, fenster_von)
    letzter = min(bis, fenster_bis)
    return [erster + timedelta(days=i) for i in range((letzter - erster).days + 1)]
