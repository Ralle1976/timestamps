"""
TimeStamps Backend - Planungstafel Assistent Repo (Planer 2.0, Slice 2)

Liest nach, was Woche kopieren, Ersatz-Vorschlag und Hinweise zusaetzlich
zum Tafel-Bestand brauchen: Bedienpflichten (PlanQualifikationen an
Maschinen-Ressourcen), Nachweise der Mitarbeiter, Feiertage und den
Sichtbarkeits-Horizont. Standort-Pins der Auftraege liefert weiter
PlanungstafelRepo.list_primare_standorte. Reine Lese-Methoden;
PlanungstafelRepo bleibt unveraendert.
"""
from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitszeitkalender import Feiertag
from app.models.planung_einstellung import PlanEinstellung
from app.models.ressource import Ressource


class PlanungstafelAssistentRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_bedienerpflichten(self, *, tenant_id: UUID) -> list[Ressource]:
        """Maschinen-Ressourcen mit Bedienpflicht samt Nachweisen (selectin)."""
        result = await self.session.execute(
            select(Ressource).where(
                Ressource.tenant_id == tenant_id,
                Ressource.typ == "maschine",
                Ressource.benoetigte_qualifikation_id.is_not(None),
            ).order_by(Ressource.name)
        )
        return list(result.scalars().all())

    async def list_mitarbeiter_ressourcen(
        self, *, tenant_id: UUID, mitarbeiter_ids: Sequence[UUID],
    ) -> list[Ressource]:
        """Ressource-Saetze der Mitarbeiter — dort liegen die Nachweise, nicht
        am Mitarbeiter. Ohne IDs keine Abfrage."""
        if not mitarbeiter_ids:
            return []
        result = await self.session.execute(
            select(Ressource).where(
                Ressource.tenant_id == tenant_id,
                Ressource.typ == "mitarbeiter",
                Ressource.mitarbeiter_id.in_(mitarbeiter_ids),
            )
        )
        return list(result.scalars().all())

    async def list_feiertage(
        self, *, tenant_id: UUID, von: date, bis: date,
    ) -> dict[str, str]:
        """ISO-Datum -> Bezeichnung; ohne Namen heisst der Tag "Feiertag"."""
        result = await self.session.execute(
            select(Feiertag.datum, Feiertag.bezeichnung).where(
                Feiertag.tenant_id == tenant_id,
                Feiertag.datum >= von,
                Feiertag.datum <= bis,
            )
        )
        return {
            row.datum.isoformat(): row.bezeichnung or "Feiertag"
            for row in result.all()
        }

    async def list_plan_einstellungen(self, *, tenant_id: UUID) -> list[PlanEinstellung]:
        """Sichtbarkeits-Horizont je Kolonne (kolonne_id) und mandantenweit (NULL)."""
        result = await self.session.execute(
            select(PlanEinstellung).where(PlanEinstellung.tenant_id == tenant_id)
        )
        return list(result.scalars().all())
