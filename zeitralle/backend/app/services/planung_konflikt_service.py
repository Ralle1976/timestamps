"""
TimeStamps Backend - Planung: Konflikt-Wächter mit DB-Anbindung (MS 9)

Loads one window, builds the pure RessourcePruefung records and lets
planung_konflikt.pruefe_eintrag decide. All loaded facts stay dates-only
for absences: the guard never learns whether someone is ill or on vacation.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ressource import Ressource
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.services.planung_konflikt import (
    Belegung,
    Konflikt,
    Nachweis,
    RessourcePruefung,
    Sperrung,
    lokale_tage,
    pruefe_eintrag,
)


@dataclass(frozen=True)
class KonfliktKontext:
    """Everything the guard needs about one window, loaded once."""

    belegungen: Mapping[UUID, Tuple[Belegung, ...]] = field(default_factory=dict)
    sperrungen: Mapping[UUID, Tuple[Sperrung, ...]] = field(default_factory=dict)
    abwesenheiten: Mapping[UUID, Tuple[Tuple[date, date], ...]] = field(default_factory=dict)
    feiertage: Mapping[date, str] = field(default_factory=dict)
    # tenant calendar working days; None = unknown, so no working-day warning
    arbeitstage: Optional[Tuple[str, ...]] = None


class PlanungKonfliktService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.eintraege = PlanEintragRepo(session)
        self.stammdaten = PlanungStammdatenRepo(session)

    async def kontext(
        self,
        *,
        tenant_id: UUID,
        ressourcen: Sequence[Ressource],
        von: date,
        bis: date,
        ausschluss_id: Optional[UUID] = None,
    ) -> KonfliktKontext:
        """Occupancy, blocked days, absences and holidays for these resources."""
        ids = [r.id for r in ressourcen]
        belegungen: Dict[UUID, List[Belegung]] = {}
        for eintrag in await self.eintraege.list_fuer_ressourcen(
            tenant_id=tenant_id,
            ressource_ids=ids,
            von=von,
            bis=bis,
            ausschluss_id=ausschluss_id,
        ):
            belegung = Belegung(eintrag.id, eintrag.titel, eintrag.start, eintrag.ende)
            for ressource in eintrag.ressourcen:
                if ressource.id in ids:
                    belegungen.setdefault(ressource.id, []).append(belegung)

        sperrungen: Dict[UUID, List[Sperrung]] = {}
        for sperrzeit in await self.stammdaten.sperrzeiten_zu_ressourcen(
            tenant_id=tenant_id, ressource_ids=ids, von=von, bis=bis
        ):
            sperrungen.setdefault(sperrzeit.ressource_id, []).append(
                Sperrung(sperrzeit.typ, sperrzeit.von, sperrzeit.bis, sperrzeit.bezeichnung)
            )

        mitarbeiter_ids = [
            r.mitarbeiter_id for r in ressourcen
            if r.typ == "mitarbeiter" and r.mitarbeiter_id is not None
        ]
        abwesenheiten = await self.stammdaten.abwesenheiten(
            tenant_id=tenant_id, mitarbeiter_ids=mitarbeiter_ids, von=von, bis=bis
        )
        feiertage = await self.stammdaten.feiertage(tenant_id=tenant_id, von=von, bis=bis)
        kalender = await self.stammdaten.get_kalender(tenant_id=tenant_id)

        return KonfliktKontext(
            belegungen={k: tuple(v) for k, v in belegungen.items()},
            sperrungen={k: tuple(v) for k, v in sperrungen.items()},
            abwesenheiten={k: tuple(v) for k, v in abwesenheiten.items()},
            feiertage=feiertage,
            arbeitstage=tuple(kalender.arbeitstage_liste) if kalender else None,
        )

    def pruefungen_bauen(
        self,
        ressourcen: Iterable[Ressource],
        kontext: KonfliktKontext,
        *,
        ausschluss_id: Optional[UUID] = None,
    ) -> List[RessourcePruefung]:
        pruefungen: List[RessourcePruefung] = []
        for ressource in ressourcen:
            belegungen = tuple(
                b for b in kontext.belegungen.get(ressource.id, ())
                if ausschluss_id is None or b.eintrag_id != ausschluss_id
            )
            arbeitstage = ressource.arbeitstage_liste
            qualifikation = ressource.benoetigte_qualifikation
            pruefungen.append(RessourcePruefung(
                ressource_id=ressource.id,
                name=ressource.anzeigename,
                typ=ressource.typ,
                arbeitstage=tuple(arbeitstage) if arbeitstage else kontext.arbeitstage,
                benoetigte_qualifikation=(
                    (qualifikation.id, qualifikation.code) if qualifikation else None
                ),
                belegungen=belegungen,
                sperrungen=tuple(kontext.sperrungen.get(ressource.id, ())),
                abwesenheiten=(
                    tuple(kontext.abwesenheiten.get(ressource.mitarbeiter_id, ()))
                    if ressource.typ == "mitarbeiter" and ressource.mitarbeiter_id
                    else ()
                ),
                qualifikationen=tuple(
                    Nachweis(n.qualifikation_id, n.qualifikation.code, n.gueltig_bis)
                    for n in ressource.qualifikationen
                    if n.qualifikation is not None
                ),
            ))
        return pruefungen

    async def pruefen(
        self,
        *,
        tenant_id: UUID,
        start: datetime,
        ende: datetime,
        ressourcen: Sequence[Ressource],
        ausschluss_id: Optional[UUID] = None,
    ) -> List[Konflikt]:
        """All conflicts of one entry; empty without resources."""
        if not ressourcen:
            return []
        tage = lokale_tage(start, ende)
        kontext = await self.kontext(
            tenant_id=tenant_id,
            ressourcen=ressourcen,
            von=tage[0],
            bis=tage[-1],
            ausschluss_id=ausschluss_id,
        )
        return pruefe_eintrag(
            start,
            ende,
            self.pruefungen_bauen(ressourcen, kontext, ausschluss_id=ausschluss_id),
            freie_tage=kontext.feiertage,
        )
