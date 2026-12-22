"""
TimeStamps Backend - Planungstafel Repository (MS 10)

Kapselt DB-Zugriffe fuer die Planungstafel. Multi-Tenancy: jede Query
erzwingt den tenant_id-Filter. Schreib-Operationen flushen nur —
Commit + AuditLog macht der Router atomar (Muster kolonne_repo).
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Einsatz, Maschine, PlanungsAnsicht, MonitorGeraet,
    Mitarbeiter, Antrag, Auftrag, AuftragStandort, Kolonne, Qualifikation, TenantSettings,
)
from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag, WOCHENTAGE
from app.models.ressource import Ressource
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.planungstafel_dock_repo import AuftragsDockQueries
from app.services.zeitmodell_service import tages_soll

# 'angezeigt' = angezeigte Krankmeldung (§ 5 EFZG): blockiert Einsaetze wie ein
# genehmigter Antrag. Einzige Quelle fuer beide Abwesenheits-Abfragen.
ABWESENDEN_STATUS = ("genehmigt", "angezeigt")


class PlanungstafelRepo(AuftragsDockQueries):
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

    async def list_mitarbeiter_alle(self, *, tenant_id: UUID) -> List[Mitarbeiter]:
        """Auch die deaktivierten Mitarbeiter — der Assistent nennt ihren
        Namen, wenn er sie aus der Planung wirft (eine Abfrage statt einer
        je Einsatz)."""
        stmt = select(Mitarbeiter).where(
            Mitarbeiter.tenant_id == tenant_id,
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

    async def list_planbare_ressourcen(self, *, tenant_id: UUID) -> List[Ressource]:
        """Fahrzeuge/Maschinen des Mandanten (aktiv und inaktiv — die Tafel
        blendet inaktive ohne Einsatz selbst aus)."""
        stmt = select(Ressource).where(
            Ressource.tenant_id == tenant_id,
            Ressource.typ.in_(("fahrzeug", "maschine")),
        ).order_by(Ressource.typ, Ressource.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_ressource(self, *, tenant_id: UUID, ressource_id: UUID) -> Optional[Ressource]:
        stmt = select(Ressource).where(
            Ressource.tenant_id == tenant_id,
            Ressource.id == ressource_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_kolonne(self, *, tenant_id: UUID, kolonne_id: UUID) -> Optional[Kolonne]:
        stmt = select(Kolonne).where(
            Kolonne.tenant_id == tenant_id,
            Kolonne.id == kolonne_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_kolonne_mitglieder(
        self, *, tenant_id: UUID, kolonne_id: UUID,
    ) -> List[Mitarbeiter]:
        stmt = select(Mitarbeiter).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.kolonne_id == kolonne_id,
            Mitarbeiter.is_active == True,  # noqa: E712
        ).order_by(Mitarbeiter.name)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def kolonne_mitglieder_zaehler(self, *, tenant_id: UUID) -> Dict[UUID, int]:
        """Aktive Mitglieder je Kolonne — so viele setzt der Batch-Endpunkt ein."""
        stmt = (
            select(Mitarbeiter.kolonne_id, func.count())
            .where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.kolonne_id.is_not(None),
                Mitarbeiter.is_active == True,  # noqa: E712
            )
            .group_by(Mitarbeiter.kolonne_id)
        )
        res = await self.session.execute(stmt)
        return dict(res.all())

    async def list_abwesenheiten(
        self, *, tenant_id: UUID, von: date, bis: date,
    ) -> List[Antrag]:
        """Genehmigte und angezeigte Abwesenheiten im Zeitraum (Overlap)."""
        stmt = select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.status.in_(ABWESENDEN_STATUS),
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

    async def get_auftrag(self, *, tenant_id: UUID, auftrag_id: UUID) -> Optional[Auftrag]:
        stmt = select(Auftrag).where(
            Auftrag.tenant_id == tenant_id,
            Auftrag.id == auftrag_id,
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

    async def list_einsaetze_nach_ids(
        self, *, tenant_id: UUID, ids: Sequence[UUID],
    ) -> List[Einsatz]:
        """Nicht stornierte Einsaetze dieser IDs — eine fehlende ID ist kein Fehler."""
        if not ids:
            return []
        stmt = select(Einsatz).where(
            Einsatz.tenant_id == tenant_id,
            Einsatz.is_storniert == False,  # noqa: E712
            Einsatz.id.in_(ids),
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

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
        geraet.letzter_zugriff = datetime.now(timezone.utc)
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
                Antrag.status.in_(ABWESENDEN_STATUS),
                Antrag.von_datum <= datum,
                Antrag.bis_datum >= datum,
            )
            # Festere Reihenfolge, damit die 422-Meldung bei mehreren Treffern nicht vom Query-Plan abhaengt
            .order_by(Antrag.von_datum, Antrag.id)
            .limit(1)
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_genehmigte_abwesenheiten(
        self, *, tenant_id: UUID, von: date, bis: date, mitarbeiter_ids: Sequence[UUID],
    ) -> List[Antrag]:
        """Blockierende Abwesenheiten (genehmigt oder angezeigt) dieser
        Mitarbeiter im Zeitraum — ein Query fuer die ganze Charge statt
        eines je Mitarbeiter und Tag."""
        if not mitarbeiter_ids:
            return []
        stmt = select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.user_id.in_(list(mitarbeiter_ids)),
            Antrag.status.in_(ABWESENDEN_STATUS),
            Antrag.von_datum <= bis,
            Antrag.bis_datum >= von,
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_primare_standorte(
        self, *, tenant_id: UUID, auftrag_ids: Sequence[UUID],
    ) -> Dict[UUID, tuple]:
        """(lat, lng) je Auftrag: der primaere Pin, sonst der fruehest angelegte
        aktive Pin. Auftraege ohne Koordinaten stehen nicht im Ergebnis."""
        if not auftrag_ids:
            return {}
        res = await self.session.execute(
            select(AuftragStandort.auftrag_id, AuftragStandort.lat, AuftragStandort.lng)
            .where(
                AuftragStandort.tenant_id == tenant_id,
                AuftragStandort.auftrag_id.in_(auftrag_ids),
                AuftragStandort.is_active == True,  # noqa: E712
            )
            .order_by(
                AuftragStandort.is_primary.desc(),
                AuftragStandort.created_at,
                AuftragStandort.id,
            )
        )
        standorte: Dict[UUID, tuple] = {}
        for auftrag_id, lat, lng in res.all():
            standorte.setdefault(auftrag_id, (float(lat), float(lng)))
        return standorte

    async def soll_stunden_und_feiertage(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_ids: Sequence[UUID],
        von: date,
        bis: date,
    ) -> tuple[Dict[UUID, float], Dict[str, str], Dict[UUID, Dict[str, float]]]:
        """Batch-Auswertung R4-Sollzeit-Kaskade + Feiertage ohne N+1-Queries.
        Liefert zusaetzlich Sollstunden je Mitarbeiter und Kalendertag."""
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
        soll_pro_tag: Dict[UUID, Dict[str, float]] = {mid: {} for mid in mitarbeiter_ids}
        for mid in mitarbeiter_ids:
            gesamt = Decimal("0.00")
            models = by_emp.get(mid, [])
            cursor = von
            while cursor <= bis:
                if cursor in feiertag_dates:
                    cursor += timedelta(days=1)
                    continue
                tag_soll: Optional[Decimal] = None
                matched = None
                for gvon, gbis, mtyp, mkonf in models:
                    if gvon <= cursor and (gbis is None or gbis >= cursor):
                        matched = (mtyp, mkonf)
                        break
                if matched is not None:
                    tag_soll = tages_soll(matched[0], matched[1], cursor)
                elif kalender is not None:
                    if WOCHENTAGE[cursor.weekday()] in kalender.arbeitstage_liste:
                        tag_soll = kalender.tages_soll
                elif cursor.weekday() < 5:
                    tag_soll = Decimal("8.00")
                if tag_soll is not None:
                    gesamt += tag_soll
                    soll_pro_tag[mid][cursor.isoformat()] = float(
                        tag_soll.quantize(Decimal("0.01"))
                    )
                cursor += timedelta(days=1)
            soll_map[mid] = float(gesamt.quantize(Decimal("0.01")))

        return soll_map, feiertage_map, soll_pro_tag
