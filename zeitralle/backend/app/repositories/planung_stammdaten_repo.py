"""
TimeStamps Backend - Planung: Schreib- und Lesezugriffe der Stammdaten (MS 9)

Qualifikationskatalog, Ressourcen samt Nachweisen, Sätzen und Sperrzeiten
sowie die Stammdaten, gegen die der Planer prüft (Mitarbeiter, Kalender,
Feiertage). Jede Abfrage filtert nach dem Mandanten des Tokens.
"""
from datetime import date
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag
from app.models.mitarbeiter import Mitarbeiter
from app.models.plan_qualifikation import PlanQualifikation as Qualifikation
from app.models.ressource import Ressource
from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceSperrzeit,
    RessourceStundensatz,
)


class PlanungStammdatenRepo:
    """Reads and writes of the planning master data."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # ===== Qualifikationen =====

    async def liste_qualifikationen(self, *, tenant_id: UUID) -> List[Qualifikation]:
        result = await self.session.execute(
            select(Qualifikation)
            .where(Qualifikation.tenant_id == tenant_id)
            .order_by(Qualifikation.code)
        )
        return list(result.scalars().all())

    async def get_qualifikation(
        self, *, tenant_id: UUID, qualifikation_id: UUID
    ) -> Optional[Qualifikation]:
        result = await self.session.execute(
            select(Qualifikation)
            .where(Qualifikation.tenant_id == tenant_id)
            .where(Qualifikation.id == qualifikation_id)
        )
        return result.scalar_one_or_none()

    async def qualifikation_mit_code(
        self, *, tenant_id: UUID, code: str, ausschluss_id: Optional[UUID] = None
    ) -> Optional[Qualifikation]:
        stmt = select(Qualifikation).where(
            Qualifikation.tenant_id == tenant_id,
            Qualifikation.code == code,
        )
        if ausschluss_id is not None:
            stmt = stmt.where(Qualifikation.id != ausschluss_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    def add_qualifikation(self, qualifikation: Qualifikation) -> None:
        self.session.add(qualifikation)

    # ===== Ressourcen =====

    async def get_ressource(self, *, tenant_id: UUID, ressource_id: UUID) -> Optional[Ressource]:
        result = await self.session.execute(
            select(Ressource)
            .where(Ressource.tenant_id == tenant_id)
            .where(Ressource.id == ressource_id)
        )
        return result.scalar_one_or_none()

    async def ressource_zu_mitarbeiter(
        self, *, tenant_id: UUID, mitarbeiter_id: UUID
    ) -> Optional[Ressource]:
        result = await self.session.execute(
            select(Ressource)
            .where(Ressource.tenant_id == tenant_id)
            .where(Ressource.mitarbeiter_id == mitarbeiter_id)
        )
        return result.scalar_one_or_none()

    async def mitarbeiter_ohne_ressource(self, *, tenant_id: UUID) -> List[Mitarbeiter]:
        result = await self.session.execute(
            select(Mitarbeiter)
            .where(Mitarbeiter.tenant_id == tenant_id)
            .where(Mitarbeiter.is_active.is_(True))
            .where(
                ~Mitarbeiter.id.in_(
                    select(Ressource.mitarbeiter_id).where(
                        Ressource.tenant_id == tenant_id,
                        Ressource.mitarbeiter_id.is_not(None),
                    )
                )
            )
            .order_by(Mitarbeiter.nachname, Mitarbeiter.vorname)
        )
        return list(result.scalars().all())

    async def get_mitarbeiter(self, *, tenant_id: UUID, mitarbeiter_id: UUID) -> Optional[Mitarbeiter]:
        result = await self.session.execute(
            select(Mitarbeiter)
            .where(Mitarbeiter.tenant_id == tenant_id)
            .where(Mitarbeiter.id == mitarbeiter_id)
        )
        return result.scalar_one_or_none()

    async def get_kolonne(self, *, tenant_id: UUID, kolonne_id: UUID):
        from app.models.kolonne import Kolonne

        result = await self.session.execute(
            select(Kolonne)
            .where(Kolonne.tenant_id == tenant_id)
            .where(Kolonne.id == kolonne_id)
        )
        return result.scalar_one_or_none()

    async def get_auftrag(self, *, tenant_id: UUID, auftrag_id: UUID):
        from app.models.auftrag import Auftrag

        result = await self.session.execute(
            select(Auftrag)
            .where(Auftrag.tenant_id == tenant_id)
            .where(Auftrag.id == auftrag_id)
        )
        return result.scalar_one_or_none()

    def add_ressource(self, ressource: Ressource) -> None:
        self.session.add(ressource)

    # ===== Nachweise, Sätze, Sperrzeiten =====

    async def get_nachweis(
        self, *, tenant_id: UUID, ressource_id: UUID, qualifikation_id: UUID
    ) -> Optional[RessourceQualifikation]:
        result = await self.session.execute(
            select(RessourceQualifikation)
            .where(RessourceQualifikation.tenant_id == tenant_id)
            .where(RessourceQualifikation.ressource_id == ressource_id)
            .where(RessourceQualifikation.qualifikation_id == qualifikation_id)
            .where(RessourceQualifikation.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    def add_nachweis(self, nachweis: RessourceQualifikation) -> None:
        self.session.add(nachweis)

    async def delete_nachweis(self, nachweis: RessourceQualifikation) -> None:
        """GoBD Soft-Deactivate statt physischem DELETE."""
        nachweis.is_active = False
        await self.session.flush()

    async def liste_saetze(self, *, tenant_id: UUID, ressource_id: UUID) -> List[RessourceStundensatz]:
        result = await self.session.execute(
            select(RessourceStundensatz)
            .where(RessourceStundensatz.tenant_id == tenant_id)
            .where(RessourceStundensatz.ressource_id == ressource_id)
            .where(RessourceStundensatz.is_active.is_(True))
            .order_by(RessourceStundensatz.gueltig_von.desc())
        )
        return list(result.scalars().all())

    async def get_satz(self, *, tenant_id: UUID, ressource_id: UUID, satz_id: UUID) -> Optional[RessourceStundensatz]:
        result = await self.session.execute(
            select(RessourceStundensatz)
            .where(RessourceStundensatz.tenant_id == tenant_id)
            .where(RessourceStundensatz.ressource_id == ressource_id)
            .where(RessourceStundensatz.id == satz_id)
            .where(RessourceStundensatz.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    def add_satz(self, satz: RessourceStundensatz) -> None:
        self.session.add(satz)

    async def delete_satz(self, satz: RessourceStundensatz) -> None:
        """GoBD Soft-Deactivate statt physischem DELETE."""
        satz.is_active = False
        await self.session.flush()

    async def liste_sperrzeiten(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        von: Optional[date] = None,
        bis: Optional[date] = None,
    ) -> List[RessourceSperrzeit]:
        stmt = select(RessourceSperrzeit).where(
            RessourceSperrzeit.tenant_id == tenant_id,
            RessourceSperrzeit.ressource_id == ressource_id,
            RessourceSperrzeit.is_active.is_(True),
        )
        if von is not None:
            stmt = stmt.where(RessourceSperrzeit.bis >= von)
        if bis is not None:
            stmt = stmt.where(RessourceSperrzeit.von <= bis)
        result = await self.session.execute(stmt.order_by(RessourceSperrzeit.von))
        return list(result.scalars().all())

    async def sperrzeiten_zu_ressourcen(
        self, *, tenant_id: UUID, ressource_ids: Sequence[UUID], von: date, bis: date
    ) -> List[RessourceSperrzeit]:
        if not ressource_ids:
            return []
        result = await self.session.execute(
            select(RessourceSperrzeit)
            .where(RessourceSperrzeit.tenant_id == tenant_id)
            .where(RessourceSperrzeit.ressource_id.in_(list(ressource_ids)))
            .where(RessourceSperrzeit.is_active.is_(True))
            .where(RessourceSperrzeit.bis >= von)
            .where(RessourceSperrzeit.von <= bis)
        )
        return list(result.scalars().all())

    async def get_sperrzeit(
        self, *, tenant_id: UUID, ressource_id: UUID, sperrzeit_id: UUID
    ) -> Optional[RessourceSperrzeit]:
        result = await self.session.execute(
            select(RessourceSperrzeit)
            .where(RessourceSperrzeit.tenant_id == tenant_id)
            .where(RessourceSperrzeit.ressource_id == ressource_id)
            .where(RessourceSperrzeit.id == sperrzeit_id)
            .where(RessourceSperrzeit.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    def add_sperrzeit(self, sperrzeit: RessourceSperrzeit) -> None:
        self.session.add(sperrzeit)

    async def delete_sperrzeit(self, sperrzeit: RessourceSperrzeit) -> None:
        """GoBD Soft-Deactivate statt physischem DELETE."""
        sperrzeit.is_active = False
        await self.session.flush()

    # ===== Kalender und Feiertage =====

    async def get_kalender(self, *, tenant_id: UUID) -> Optional[Arbeitszeitkalender]:
        result = await self.session.execute(
            select(Arbeitszeitkalender).where(Arbeitszeitkalender.tenant_id == tenant_id)
        )
        return result.scalar_one_or_none()

    async def feiertage(
        self, *, tenant_id: UUID, von: date, bis: date
    ) -> Dict[date, str]:
        result = await self.session.execute(
            select(Feiertag)
            .where(Feiertag.tenant_id == tenant_id)
            .where(Feiertag.datum >= von)
            .where(Feiertag.datum <= bis)
        )
        return {
            feiertag.datum: feiertag.bezeichnung or "Feiertag"
            for feiertag in result.scalars().all()
        }

    # ===== Abwesenheiten (ohne Art und Grund) =====

    async def abwesenheiten(
        self, *, tenant_id: UUID, mitarbeiter_ids: Sequence[UUID], von: date, bis: date
    ) -> Dict[UUID, List[tuple]]:
        """(von, bis)-Fenster je Mitarbeiter aus genehmigten oder angezeigten
        Anträgen. Bewusst ohne typ/grund: der Planer braucht nur die Tage
        (Art. 9 DSGVO)."""
        if not mitarbeiter_ids:
            return {}
        from app.models.antrag import Antrag

        result = await self.session.execute(
            select(Antrag.user_id, Antrag.von_datum, Antrag.bis_datum)
            .where(Antrag.tenant_id == tenant_id)
            .where(Antrag.user_id.in_(list(mitarbeiter_ids)))
            .where(Antrag.status.in_(("genehmigt", "angezeigt")))
            .where(Antrag.bis_datum >= von)
            .where(Antrag.von_datum <= bis)
        )
        nach_mitarbeiter: Dict[UUID, List[tuple]] = {}
        for mitarbeiter_id, antrag_von, antrag_bis in result.all():
            nach_mitarbeiter.setdefault(mitarbeiter_id, []).append((antrag_von, antrag_bis))
        return nach_mitarbeiter
