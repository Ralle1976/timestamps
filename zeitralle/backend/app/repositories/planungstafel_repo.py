"""
TimeStamps Backend - Planungstafel Repository (MS 10)

Kapselt DB-Zugriffe fuer die Planungstafel. Multi-Tenancy: jede Query
erzwingt den tenant_id-Filter. Schreib-Operationen flushen nur —
Commit + AuditLog macht der Router atomar (Muster kolonne_repo).
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Einsatz, Maschine, PlanungsAnsicht, MonitorGeraet,
    Mitarbeiter, Antrag, Auftrag, Kolonne, Qualifikation, TenantSettings,
)
from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag, WOCHENTAGE
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.services.zeitmodell_service import tages_soll


class PlanungstafelRepo:
    """Data access for the MS 10 planning board tables. All methods require tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # --- Stammdaten-Optionen --------------------------------------------

    async def list_kolonnen(self, *, tenant_id: UUID) -> List[Kolonne]:
        stmt = select(Kolonne).where(
            Kolonne.tenant_id == tenant_id,
        ).order_by(Kolonne.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_auftraege(self, *, tenant_id: UUID) -> List[Auftrag]:
        stmt = select(Auftrag).where(
            Auftrag.tenant_id == tenant_id,
        ).order_by(Auftrag.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_maschinen(self, *, tenant_id: UUID) -> List[Maschine]:
        stmt = select(Maschine).where(
            Maschine.tenant_id == tenant_id,
            Maschine.is_active == True,  # noqa: E712
        ).order_by(Maschine.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_qualifikationen(self, *, tenant_id: UUID) -> List[Qualifikation]:
        stmt = select(Qualifikation).where(
            Qualifikation.tenant_id == tenant_id,
        ).order_by(Qualifikation.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_mitarbeiter(self, *, tenant_id: UUID) -> List[Mitarbeiter]:
        stmt = select(Mitarbeiter).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.is_active == True,  # noqa: E712
        ).order_by(Mitarbeiter.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_einsaetze(
        self, *, tenant_id: UUID, von: date, bis: date,
        mitarbeiter_ids: Optional[Sequence[UUID]] = None,
    ) -> List[Einsatz]:
        stmt = select(Einsatz).where(
            Einsatz.tenant_id == tenant_id,
            Einsatz.is_storniert == False,  # noqa: E712
            Einsatz.datum >= von,
            Einsatz.datum <= bis,
        )
        if mitarbeiter_ids is not None:
            stmt = stmt.where(Einsatz.mitarbeiter_id.in_(mitarbeiter_ids))
        stmt = stmt.order_by(Einsatz.datum, Einsatz.slot)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_abwesenheiten(
        self, *, tenant_id: UUID, von: date, bis: date,
    ) -> List[Antrag]:
        """Genehmigte und angezeigte Abwesenheiten im Zeitraum (Overlap)."""
        stmt = select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.status.in_(("genehmigt", "angezeigt")),
            Antrag.von_datum <= bis,
            Antrag.bis_datum >= von,
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    # --- Einsatz-CRUD -----------------------------------------------------

    async def get_mitarbeiter(self, *, tenant_id: UUID, mitarbeiter_id: UUID) -> Optional[Mitarbeiter]:
        stmt = select(Mitarbeiter).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.id == mitarbeiter_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_einsatz(self, *, tenant_id: UUID, einsatz_id: UUID) -> Optional[Einsatz]:
        stmt = select(Einsatz).where(
            Einsatz.tenant_id == tenant_id,
            Einsatz.id == einsatz_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def create_einsatz(self, einsatz: Einsatz) -> Einsatz:
        self.session.add(einsatz)
        await self.session.flush()
        await self.session.refresh(einsatz)
        return einsatz

    async def update_einsatz(
        self, einsatz: Einsatz, *, fields: dict
    ) -> Einsatz:
        for key, value in fields.items():
            setattr(einsatz, key, value)
        await self.session.flush()
        await self.session.refresh(einsatz)
        return einsatz

    async def storno_einsatz(self, einsatz: Einsatz) -> Einsatz:
        einsatz.is_storniert = True
        await self.session.flush()
        await self.session.refresh(einsatz)
        return einsatz

    # --- Maschinen-CRUD ---------------------------------------------------

    async def get_maschine(self, *, tenant_id: UUID, maschine_id: UUID) -> Optional[Maschine]:
        stmt = select(Maschine).where(
            Maschine.tenant_id == tenant_id,
            Maschine.id == maschine_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()


    async def create_maschine(self, maschine: Maschine) -> Maschine:
        self.session.add(maschine)
        await self.session.flush()
        await self.session.refresh(maschine)
        return maschine

    async def update_maschine(self, maschine: Maschine, *, fields: dict) -> Maschine:
        for key, value in fields.items():
            setattr(maschine, key, value)
        await self.session.flush()
        return maschine

    async def deaktiviere_maschine(self, maschine: Maschine) -> Maschine:
        """Soft-Delete (Storno statt Delete)."""
        maschine.is_active = False
        await self.session.flush()
        await self.session.refresh(maschine)
        return maschine

    # --- Ansichten-CRUD ---------------------------------------------------

    async def list_ansichten(self, *, tenant_id: UUID, user_id: UUID) -> List[PlanungsAnsicht]:
        stmt = select(PlanungsAnsicht).where(
            PlanungsAnsicht.tenant_id == tenant_id,
            PlanungsAnsicht.user_id == user_id,
        ).order_by(PlanungsAnsicht.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_ansicht(self, *, tenant_id: UUID, user_id: UUID, ansicht_id: UUID) -> Optional[PlanungsAnsicht]:
        stmt = select(PlanungsAnsicht).where(
            PlanungsAnsicht.tenant_id == tenant_id,
            PlanungsAnsicht.user_id == user_id,
            PlanungsAnsicht.id == ansicht_id,
       )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def create_ansicht(self, ansicht: PlanungsAnsicht) -> PlanungsAnsicht:
        self.session.add(ansicht)
        await self.session.flush()
        await self.session.refresh(ansicht)
        return ansicht

    async def delete_ansicht(self, ansicht: PlanungsAnsicht) -> None:
        await self.session.delete(ansicht)
        await self.session.flush()

    # --- Monitor-Geraete + PIN -------------------------------------------

    async def list_monitor_geraete(self, *, tenant_id: UUID) -> List[MonitorGeraet]:
        res = await self.session.execute(
            select(MonitorGeraet).where(
                MonitorGeraet.tenant_id == tenant_id,
                MonitorGeraet.is_active == True,  # noqa: E712
            ).order_by(MonitorGeraet.name)
        )
        return list(res.scalars().all())

    async def get_monitor_geraet_by_id(
        self, *, tenant_id: UUID, geraet_id: UUID,
    ) -> Optional[MonitorGeraet]:
        stmt = select(MonitorGeraet).where(
            MonitorGeraet.tenant_id == tenant_id,
            MonitorGeraet.id == geraet_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_monitor_geraet_by_token(self, *, token_hash: str) -> Optional[MonitorGeraet]:
        res = await self.session.execute(
            select(MonitorGeraet).where(
                MonitorGeraet.token_hash == token_hash,
                MonitorGeraet.is_active == True,  # noqa: E712
            )
        )
        return res.scalar_one_or_none()

    async def create_monitor_geraet(self, geraet: MonitorGeraet) -> MonitorGeraet:
        self.session.add(geraet)
        await self.session.flush()
        await self.session.refresh(geraet)
        return geraet

    async def revoke_monitor_geraet(self, geraet: MonitorGeraet) -> None:
        geraet.is_active = False
        await self.session.flush()

    async def touch_monitor_geraet(self, geraet: MonitorGeraet) -> None:
        geraet.letzter_zugriff = datetime.utcnow()
        await self.session.flush()

    async def get_tenant_settings(self, *, tenant_id: UUID):
        res = await self.session.execute(
            select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
        )
        return res.scalar_one_or_none()

    async def has_approved_absence(
        self, *, tenant_id: UUID, mitarbeiter_id: UUID, datum: date,
    ) -> Optional[Antrag]:
        stmt = (
            select(Antrag)
            .where(
                Antrag.tenant_id == tenant_id,
                Antrag.user_id == mitarbeiter_id,
                Antrag.status == "genehmigt",
                Antrag.von_datum <= datum,
                Antrag.bis_datum >= datum,
            )
            .limit(1)
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def soll_stunden_und_feiertage(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_ids: Sequence[UUID],
        von: date,
        bis: date,
    ) -> tuple[Dict[UUID, float], Dict[str, str]]:
        """Batch-Auswertung R4-Sollzeit-Kaskade + Feiertage ohne N+1-Queries."""
        feiertag_rows = (
            await self.session.execute(
                select(Feiertag.datum, Feiertag.bezeichnung).where(
                    Feiertag.tenant_id == tenant_id,
                    Feiertag.datum >= von,
                    Feiertag.datum <= bis,
                )
            )
        ).all()
        feiertag_dates = {row[0] for row in feiertag_rows}
        feiertage_map = {row[0].isoformat(): (row[1] or "Feiertag") for row in feiertag_rows}

        kalender = (
            await self.session.execute(
                select(Arbeitszeitkalender)
                .where(Arbeitszeitkalender.tenant_id == tenant_id)
                .order_by(Arbeitszeitkalender.gueltig_ab.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        assign_rows = []
        if mitarbeiter_ids:
            assign_rows = (
                await self.session.execute(
                    select(
                        MitarbeiterZeitmodell.mitarbeiter_id,
                        MitarbeiterZeitmodell.gueltig_von,
                        MitarbeiterZeitmodell.gueltig_bis,
                        Zeitmodell.typ,
                        Zeitmodell.konfiguration,
                    )
                    .join(Zeitmodell, MitarbeiterZeitmodell.zeitmodell_id == Zeitmodell.id)
                    .where(
                        Zeitmodell.tenant_id == tenant_id,
                        Zeitmodell.is_active.is_(True),
                        MitarbeiterZeitmodell.tenant_id == tenant_id,
                        MitarbeiterZeitmodell.mitarbeiter_id.in_(mitarbeiter_ids),
                        MitarbeiterZeitmodell.gueltig_von <= bis,
                        MitarbeiterZeitmodell.gueltig_bis.is_(None)
                        | (MitarbeiterZeitmodell.gueltig_bis >= von),
                    )
                    .order_by(MitarbeiterZeitmodell.gueltig_von.desc())
                )
            ).all()

        by_emp: Dict[UUID, list] = {}
        for mid, gvon, gbis, mtyp, mkonf in assign_rows:
            by_emp.setdefault(mid, []).append((gvon, gbis, mtyp, mkonf))

        soll_map: Dict[UUID, float] = {}
        for mid in mitarbeiter_ids:
            gesamt = Decimal("0.00")
            models = by_emp.get(mid, [])
            cursor = von
            while cursor <= bis:
                if cursor in feiertag_dates:
                    cursor += timedelta(days=1)
                    continue
                matched = None
                for gvon, gbis, mtyp, mkonf in models:
                    if gvon <= cursor and (gbis is None or gbis >= cursor):
                        matched = (mtyp, mkonf)
                        break
                if matched is not None:
                    gesamt += tages_soll(matched[0], matched[1], cursor)
                elif kalender is not None:
                    if WOCHENTAGE[cursor.weekday()] in kalender.arbeitstage_liste:
                        gesamt += kalender.tages_soll
                else:
                    if cursor.weekday() < 5:
                        gesamt += Decimal("8.00")
                cursor += timedelta(days=1)
            soll_map[mid] = float(gesamt.quantize(Decimal("0.01")))

        return soll_map, feiertage_map
