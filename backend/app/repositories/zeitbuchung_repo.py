"""
TimeStamps Backend - Zeitbuchung Repository (MS 2, Schicht B)
Data access fuer zeiteintrag_leistungen. Multi-Tenancy: jede Query
erzwingt tenant_id; Schreib-OPs flushen — Commit/Audit uebernimmt der
Router in derselben Transaktion (Muster auftrag_repo/zeiteintrag_repo).
"""
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.monatsabschluss import Monatsabschluss
from app.models.regiebericht import Regiebericht
from app.models.stundenzettel import Stundenzettel
from app.models.zeitbuchung import Zeitbuchung
from app.utils.schichtpaarung import lokales_datum


class ZeitbuchungRepo:
    """Data access for Zeitbuchung. All methods require tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(
        self, *, tenant_id: UUID, buchung_id: UUID
    ) -> Optional[Zeitbuchung]:
        stmt = (
            select(Zeitbuchung)
            .where(Zeitbuchung.tenant_id == tenant_id)
            .where(Zeitbuchung.id == buchung_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_fuer_user(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        limit: int = 100,
    ) -> List[Zeitbuchung]:
        stmt = (
            select(Zeitbuchung)
            .where(Zeitbuchung.tenant_id == tenant_id)
            .where(Zeitbuchung.user_id == user_id)
            .order_by(Zeitbuchung.start_zeit.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_fuer_auftrag(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        limit: int = 500,
    ) -> List[Zeitbuchung]:
        stmt = (
            select(Zeitbuchung)
            .where(Zeitbuchung.tenant_id == tenant_id)
            .where(Zeitbuchung.auftrag_id == auftrag_id)
            .order_by(Zeitbuchung.start_zeit.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def offene_buchung(
        self, *, tenant_id: UUID, user_id: UUID
    ) -> Optional[Zeitbuchung]:
        """Die eine offene Buchung des Mitarbeiters (NULL = keine)."""
        stmt = (
            select(Zeitbuchung)
            .where(Zeitbuchung.tenant_id == tenant_id)
            .where(Zeitbuchung.user_id == user_id)
            .where(Zeitbuchung.end_zeit.is_(None))
            .where(Zeitbuchung.is_storniert == False)  # noqa: E712
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def offene_buchung_sperrend(
        self, *, tenant_id: UUID, user_id: UUID
    ) -> Optional[Zeitbuchung]:
        """Offene Buchung mit Zeilensperre (FOR UPDATE) — gegen das
        Doppel-Klick-Rennen bei parallelen Starts."""
        stmt = (
            select(Zeitbuchung)
            .where(Zeitbuchung.tenant_id == tenant_id)
            .where(Zeitbuchung.user_id == user_id)
            .where(Zeitbuchung.end_zeit.is_(None))
            .where(Zeitbuchung.is_storniert == False)  # noqa: E712
            .with_for_update()
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def ueberschneidung(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        start_zeit: datetime,
        end_zeit: Optional[datetime],
        exclude_buchung_id: Optional[UUID] = None,
    ) -> Optional[Zeitbuchung]:
        """Erste ueberlappende (nicht stornierte) Buchung des Mitarbeiters.

        Halboffene Intervalle (start <= s < e): eine Buchung, die genau an
        der Endzeit des Anderen beginnt, ueberschneidet nicht. Offene
        Buchungen (end NULL) ueberschneiden alles Nachfolgende.
        """
        if end_zeit is not None and end_zeit <= start_zeit:
            return None

        bestaetigt = (
            Zeitbuchung.tenant_id == tenant_id,
            Zeitbuchung.user_id == user_id,
            Zeitbuchung.is_storniert == False,  # noqa: E712
        )
        stmt = select(Zeitbuchung).where(*bestaetigt)

        # Ein bestehendes Intervall [bs, be) ueberlappt [s, e), wenn
        # bs < e UND (be IS NULL OR be > s). Bei neuer offener Buchung
        # (e = oo) reicht: be IS NULL OR be > s.
        if end_zeit is None:
            stmt = stmt.where(
                Zeitbuchung.end_zeit.is_(None)
                | (Zeitbuchung.end_zeit > start_zeit)
            )
        else:
            stmt = stmt.where(
                (Zeitbuchung.start_zeit < end_zeit)
                & (
                    Zeitbuchung.end_zeit.is_(None)
                    | (Zeitbuchung.end_zeit > start_zeit)
                )
            )

        if exclude_buchung_id is not None:
            stmt = stmt.where(Zeitbuchung.id != exclude_buchung_id)

        result = await self.session.execute(stmt.limit(1))
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        auftrag_id: UUID,
        auftrag_leistung_id: Optional[UUID] = None,
        zeiteintrag_id: Optional[UUID] = None,
        kolonne_id: Optional[UUID] = None,
        start_zeit: Optional[datetime] = None,
        end_zeit: Optional[datetime] = None,
        notiz: Optional[str] = None,
        intern_notiz: Optional[str] = None,
        kunden_leistungsbeschreibung: Optional[str] = None,
        ist_produktiv: bool = True,
        ist_bezahlt: bool = True,
        unproduktiv_grund: Optional[str] = None,
        start_gps_lat: Optional[float] = None,
        start_gps_lng: Optional[float] = None,
        start_gps_accuracy_m: Optional[float] = None,
        start_gps_status: Optional[str] = None,
        start_gps_source_hint: Optional[str] = None,
        start_gps_platform: Optional[str] = None,
        start_gps_zone_status: Optional[str] = None,
        start_distance_to_target_m: Optional[float] = None,
        start_matched_standort_id: Optional[UUID] = None,
    ) -> Zeitbuchung:
        # Fail-safe § 5.4: Legacy-notiz landet immer mindestens als intern_notiz
        resolved_intern = intern_notiz if intern_notiz is not None else (
            notiz if kunden_leistungsbeschreibung is None else None
        )
        entry = Zeitbuchung(
            tenant_id=tenant_id,
            user_id=user_id,
            auftrag_id=auftrag_id,
            auftrag_leistung_id=auftrag_leistung_id,
            zeiteintrag_id=zeiteintrag_id,
            kolonne_id=kolonne_id,
            start_zeit=start_zeit or datetime.now(timezone.utc),
            end_zeit=end_zeit,
            notiz=notiz if notiz is not None else resolved_intern,
            intern_notiz=resolved_intern,
            kunden_leistungsbeschreibung=kunden_leistungsbeschreibung,
            ist_produktiv=ist_produktiv,
            ist_bezahlt=ist_bezahlt,
            unproduktiv_grund=unproduktiv_grund,
            start_gps_lat=start_gps_lat,
            start_gps_lng=start_gps_lng,
            start_gps_accuracy_m=start_gps_accuracy_m,
            start_gps_status=start_gps_status,
            start_gps_source_hint=start_gps_source_hint,
            start_gps_platform=start_gps_platform,
            start_gps_zone_status=start_gps_zone_status,
            start_distance_to_target_m=start_distance_to_target_m,
            start_matched_standort_id=start_matched_standort_id,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def beenden(
        self,
        entry: Zeitbuchung,
        *,
        end_zeit: Optional[datetime] = None,
        end_gps_lat: Optional[float] = None,
        end_gps_lng: Optional[float] = None,
        end_gps_accuracy_m: Optional[float] = None,
        end_gps_status: Optional[str] = None,
        end_gps_source_hint: Optional[str] = None,
        end_gps_platform: Optional[str] = None,
        end_gps_zone_status: Optional[str] = None,
        end_distance_to_target_m: Optional[float] = None,
        end_matched_standort_id: Optional[UUID] = None,
    ) -> Zeitbuchung:
        """Offene Buchung abschliessen (Objekt muss bereits geladen sein)."""
        entry.end_zeit = end_zeit or datetime.now(timezone.utc)
        if end_gps_lat is not None:
            entry.end_gps_lat = end_gps_lat
        if end_gps_lng is not None:
            entry.end_gps_lng = end_gps_lng
        if end_gps_accuracy_m is not None:
            entry.end_gps_accuracy_m = end_gps_accuracy_m
        if end_gps_status is not None:
            entry.end_gps_status = end_gps_status
        if end_gps_source_hint is not None:
            entry.end_gps_source_hint = end_gps_source_hint
        if end_gps_platform is not None:
            entry.end_gps_platform = end_gps_platform
        if end_gps_zone_status is not None:
            entry.end_gps_zone_status = end_gps_zone_status
        if end_distance_to_target_m is not None:
            entry.end_distance_to_target_m = end_distance_to_target_m
        if end_matched_standort_id is not None:
            entry.end_matched_standort_id = end_matched_standort_id
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def set_notiz(
        self,
        entry: Zeitbuchung,
        notiz: Optional[str] = None,
        *,
        intern_notiz: Optional[str] = None,
        kunden_leistungsbeschreibung: Optional[str] = None,
        start_gps_lat: Optional[float] = None,
        start_gps_lng: Optional[float] = None,
        start_gps_accuracy_m: Optional[float] = None,
        start_gps_status: Optional[str] = None,
        start_gps_source_hint: Optional[str] = None,
        start_gps_platform: Optional[str] = None,
        start_gps_zone_status: Optional[str] = None,
        start_distance_to_target_m: Optional[float] = None,
        start_matched_standort_id: Optional[UUID] = None,
    ) -> Zeitbuchung:
        if notiz is not None:
            entry.notiz = notiz
            if intern_notiz is None and kunden_leistungsbeschreibung is None:
                entry.intern_notiz = notiz
        if intern_notiz is not None:
            entry.intern_notiz = intern_notiz or None
            if notiz is None:
                entry.notiz = intern_notiz or None
        if kunden_leistungsbeschreibung is not None:
            entry.kunden_leistungsbeschreibung = kunden_leistungsbeschreibung or None
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def storno(
        self,
        entry: Zeitbuchung,
        *,
        storniert_von: UUID,
        grund: str,
    ) -> Zeitbuchung:
        """Storno statt physischer Loeschung (GoBD)."""
        entry.is_storniert = True
        entry.storniert_am = datetime.now(timezone.utc)
        entry.storniert_von = storniert_von
        entry.storno_grund = grund
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def hat_gobd_notiz_sperre(
        self, *, tenant_id: UUID, buchung: Zeitbuchung
    ) -> Optional[str]:
        """Prueft § 5.4 GoBD-Sperre (signierter Regiebericht, GoBD-Monat, freigegebener Stundenzettel)."""
        regie_hit = (
            await self.session.execute(
                select(Regiebericht.id).where(
                    Regiebericht.tenant_id == tenant_id,
                    Regiebericht.zeitbuchung_id == buchung.id,
                    Regiebericht.status == "signiert",
                ).limit(1)
            )
        ).scalar_one_or_none()
        if regie_hit is not None:
            return "Signierter Regiebericht sperrt direkte Notizänderung (nur Nachtrag im Audit-Log)"

        tag = lokales_datum(buchung.start_zeit)
        monat_lock = (
            await self.session.execute(
                select(Monatsabschluss.id).where(
                    Monatsabschluss.tenant_id == tenant_id,
                    Monatsabschluss.user_id == buchung.user_id,
                    Monatsabschluss.jahr == tag.year,
                    Monatsabschluss.monat == tag.month,
                    Monatsabschluss.stufe == "lohn",
                ).limit(1)
            )
        ).scalar_one_or_none()
        if monat_lock is not None:
            return "Festgeschriebener GoBD-Monat sperrt direkte Notizänderung"

        kw_start = tag - timedelta(days=tag.weekday())
        sz_lock = (
            await self.session.execute(
                select(Stundenzettel.id).where(
                    Stundenzettel.tenant_id == tenant_id,
                    Stundenzettel.user_id == buchung.user_id,
                    Stundenzettel.kw_start == kw_start,
                    Stundenzettel.status == "freigegeben",
                ).limit(1)
            )
        ).scalar_one_or_none()
        if sz_lock is not None:
            return "Freigegebener Stundenzettel sperrt direkte Notizänderung"
        return None
