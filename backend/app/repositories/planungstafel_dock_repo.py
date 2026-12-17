"""
TimeStamps Backend - Auftrags-Dock-Abfragen (Planer 2.0)

Aggregationen fuer das Auftrags-Dock der Planungstafel: Ist- und
Plan-Stunden je Auftrag, Einsatz-Ressourcen und Standortnamen. Als
Mixin in PlanungstafelRepo eingebunden; jede Query filtert auf tenant_id
und auf die offenen Auftraege — nicht auf die ganze Mandanten-Historie.
"""
from typing import Dict, List, Sequence
from uuid import UUID

from sqlalchemy import case, func, select

from app.models import AuftragStandort, Einsatz, Zeiteintrag


class AuftragsDockQueries:
    async def auftrag_ist_stunden(
        self, *, tenant_id: UUID, auftrag_ids: Sequence[UUID],
    ) -> Dict[UUID, float]:
        """Ist-Stunden je Auftrag aus nicht stornierten Zeiteintraegen;
        ein gruppiertes Query, Netto wie die Nachkalkulation (Beginn/Ende
        minus Pause, mindestens 0)."""
        if not auftrag_ids:
            return {}
        netto = func.greatest(
            func.extract("epoch", Zeiteintrag.arbeitsende - Zeiteintrag.arbeitsbeginn) / 3600.0
            - func.coalesce(Zeiteintrag.pause_dauer, 0),
            0.0,
        )
        rows = (
            await self.session.execute(
                select(Zeiteintrag.auftrag_id, func.sum(netto)).where(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.auftrag_id.in_(list(auftrag_ids)),
                    Zeiteintrag.is_storniert.is_(False),
                    Zeiteintrag.arbeitsbeginn.is_not(None),
                    Zeiteintrag.arbeitsende.is_not(None),
                ).group_by(Zeiteintrag.auftrag_id)
            )
        ).all()
        return {auftrag_id: float(wert or 0) for auftrag_id, wert in rows}

    async def auftrag_plan_stunden(
        self, *, tenant_id: UUID, auftrag_ids: Sequence[UUID],
    ) -> Dict[UUID, float]:
        """Plan-Stunden je Auftrag: nicht abgesagte/stornierte Einsaetze
        ueber alle Zeiten (Uhrzeiten wenn gesetzt, sonst Slot-Standard 8 h)."""
        if not auftrag_ids:
            return {}
        dauer = case(
            (
                Einsatz.start_zeit.is_not(None) & Einsatz.end_zeit.is_not(None),
                func.extract("epoch", Einsatz.end_zeit - Einsatz.start_zeit) / 3600.0,
            ),
            else_=8.0,
        )
        rows = (
            await self.session.execute(
                select(Einsatz.auftrag_id, func.sum(dauer)).where(
                    Einsatz.tenant_id == tenant_id,
                    Einsatz.auftrag_id.in_(list(auftrag_ids)),
                    Einsatz.is_storniert.is_(False),
                    Einsatz.status != "abgesagt",
                ).group_by(Einsatz.auftrag_id)
            )
        ).all()
        return {auftrag_id: float(wert or 0) for auftrag_id, wert in rows}

    async def auftrag_einsatz_ressourcen(
        self, *, tenant_id: UUID, auftrag_ids: Sequence[UUID],
    ) -> List[tuple]:
        """Ressourcen-Bezug der Einsaetze je Auftrag (fuer die abgeleiteten
        Qualifikationen/Geraete und den Mitarbeiter-Zaehler des Docks)."""
        if not auftrag_ids:
            return []
        rows = (
            await self.session.execute(
                select(
                    Einsatz.auftrag_id,
                    Einsatz.mitarbeiter_id,
                    Einsatz.maschine_id,
                    Einsatz.ressource_id,
                ).where(
                    Einsatz.tenant_id == tenant_id,
                    Einsatz.is_storniert.is_(False),
                    Einsatz.status != "abgesagt",
                    Einsatz.auftrag_id.in_(list(auftrag_ids)),
                )
            )
        ).all()
        return list(rows)

    async def auftrag_standort_namen(self, *, tenant_id: UUID) -> Dict[UUID, str]:
        """Name des ersten aktiven Standorts je Auftrag (primar zuerst)."""
        rows = (
            await self.session.execute(
                select(AuftragStandort.auftrag_id, AuftragStandort.name).where(
                    AuftragStandort.tenant_id == tenant_id,
                    AuftragStandort.is_active == True,  # noqa: E712
                ).order_by(
                    AuftragStandort.is_primary.desc(), AuftragStandort.name,
                )
            )
        ).all()
        namen: Dict[UUID, str] = {}
        for auftrag_id, name in rows:
            namen.setdefault(auftrag_id, name)
        return namen
