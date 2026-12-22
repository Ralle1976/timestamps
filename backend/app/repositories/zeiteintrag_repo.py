"""
TimeStamps Backend - Zeiteintrag Repository

Kapselt DB-Zugriffe für Zeiteinträge. Schreib-Operationen sind transaktional
mit dem Audit-Log verknüpft (siehe audit_repo), damit GoBD-Vollständigkeit
erhalten bleibt: kein Zeiteintrag ohne Audit-Eintrag.

Multi-Tenancy: Jede Query erzwingt `tenant_id`-Filterung aus dem JWT, nie
aus Request-Body oder Query-Parametern.
"""
from datetime import datetime, timezone
from typing import List, Optional, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.zeiteintrag import Zeiteintrag


class ZeiteintragRepo:
    """Data access for Zeiteintrag. All methods require tenant_id (from JWT)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        typ: str,
        timestamp: datetime,
        timestamp_gerundet: Optional[datetime],
        notiz: Optional[str] = None,
        intern_notiz: Optional[str] = None,
        kunden_leistungsbeschreibung: Optional[str] = None,
        auftrag_id: Optional[UUID] = None,
        kolonne_id: Optional[UUID] = None,
        gps_lat: Optional[float] = None,
        gps_lng: Optional[float] = None,
        gps_accuracy_m: Optional[float] = None,
        gps_status: Optional[str] = None,
        gps_source_hint: Optional[str] = None,
        gps_platform: Optional[str] = None,
        gps_zone_status: Optional[str] = None,
        distance_to_target_m: Optional[float] = None,
        matched_standort_id: Optional[UUID] = None,
        device_info: Optional[str] = None,
        is_manual: bool = False,
        herkunft: str = "stempel",
        geklont_von_zeiteintrag_id: Optional[UUID] = None,
        erstellt_von_user_id: Optional[UUID] = None,
        korrektur_von_id: Optional[UUID] = None,
        herkunft_grund: Optional[str] = None,
        occurred_at_utc: Optional[datetime] = None,
        server_received_at_utc: Optional[datetime] = None,
        event_timezone: Optional[str] = None,
        client_clock_drift_sec: Optional[int] = None,
    ) -> Zeiteintrag:
        resolved_intern = intern_notiz if intern_notiz is not None else (
            notiz if kunden_leistungsbeschreibung is None else None
        )
        entry = Zeiteintrag(
            tenant_id=tenant_id,
            user_id=user_id,
            typ=typ,
            timestamp=timestamp,
            timestamp_gerundet=timestamp_gerundet,
            notiz=notiz if notiz is not None else resolved_intern,
            intern_notiz=resolved_intern,
            kunden_leistungsbeschreibung=kunden_leistungsbeschreibung,
            auftrag_id=auftrag_id,
            kolonne_id=kolonne_id,
            gps_lat=gps_lat,
            gps_lng=gps_lng,
            gps_accuracy_m=gps_accuracy_m,
            gps_status=gps_status,
            gps_source_hint=gps_source_hint,
            gps_platform=gps_platform,
            gps_zone_status=gps_zone_status,
            distance_to_target_m=distance_to_target_m,
            matched_standort_id=matched_standort_id,
            device_info=device_info,
            is_manual=is_manual,
            herkunft=herkunft,
            geklont_von_zeiteintrag_id=geklont_von_zeiteintrag_id,
            erstellt_von_user_id=erstellt_von_user_id,
            korrektur_von_id=korrektur_von_id,
            herkunft_grund=herkunft_grund,
            occurred_at_utc=occurred_at_utc,
            server_received_at_utc=server_received_at_utc or timestamp,
            event_timezone=event_timezone or "Europe/Berlin",
            client_clock_drift_sec=client_clock_drift_sec,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def list_for_user(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        von_datum: Optional[datetime] = None,
        bis_datum: Optional[datetime] = None,
        typ: Optional[str] = None,
        typen: Optional[Sequence[str]] = None,
        limit: int = 50,
        offset: int = 0,
        include_stornierte: bool = False,
    ) -> List[Zeiteintrag]:
        """Zeiteinträge des Users. Stornierte sind ausgeblendet (GoBD-Storno
        statt DELETE): sie existieren für Audit/GDPR weiter, nicht aber im
        Arbeitsbild. include_stornierte=True nur für Sonderpfade."""
        stmt = (
            select(Zeiteintrag)
            .where(Zeiteintrag.tenant_id == tenant_id)
            .where(Zeiteintrag.user_id == user_id)
        )
        if not include_stornierte:
            stmt = stmt.where(Zeiteintrag.is_storniert.is_(False))
        if von_datum is not None:
            stmt = stmt.where(Zeiteintrag.timestamp >= von_datum)
        if bis_datum is not None:
            stmt = stmt.where(Zeiteintrag.timestamp <= bis_datum)
        if typ is not None:
            stmt = stmt.where(Zeiteintrag.typ == typ)
        if typen is not None:
            stmt = stmt.where(Zeiteintrag.typ.in_(typen))
        # Sekundaerschluessel: gleiche Timestamps kommen vor (Stempel im
        # selben Sekundenbruchteil); ohne stabile Ordnung wuerden
        # Offset-Paginationen Zeilen doppeln oder auslassen.
        stmt = stmt.order_by(Zeiteintrag.timestamp.desc(), Zeiteintrag.id.desc())
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_for_tenant_range(
        self,
        *,
        tenant_id: UUID,
        von_datum: datetime,
        bis_datum: datetime,
        user_ids: Optional[List[UUID]] = None,
        include_stornierte: bool = False,
    ) -> List[Zeiteintrag]:
        """Alle Zeiteintraege des Mandanten in einem Zeitfenster (Matrix/Export).

        Nur fuer Sachbearbeiter-Pfade: der Router muss die Rolle geprueft
        haben, bevor er diese (nicht user-scoped) Abfrage aufruft.
        """
        stmt = (
            select(Zeiteintrag)
            .where(Zeiteintrag.tenant_id == tenant_id)
            .where(Zeiteintrag.timestamp >= von_datum)
            .where(Zeiteintrag.timestamp <= bis_datum)
        )
        if not include_stornierte:
            stmt = stmt.where(Zeiteintrag.is_storniert.is_(False))
        if user_ids is not None:
            stmt = stmt.where(Zeiteintrag.user_id.in_(user_ids))
        stmt = stmt.order_by(Zeiteintrag.timestamp.asc(), Zeiteintrag.id.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get(
        self,
        *,
        tenant_id: UUID,
        entry_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> Optional[Zeiteintrag]:
        stmt = (
            select(Zeiteintrag)
            .where(Zeiteintrag.tenant_id == tenant_id)
            .where(Zeiteintrag.id == entry_id)
        )
        if user_id is not None:
            stmt = stmt.where(Zeiteintrag.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_notiz(
        self,
        *,
        tenant_id: UUID,
        entry_id: UUID,
        user_id: UUID,
        neue_notiz: str,
    ) -> Optional[Zeiteintrag]:
        entry = await self.get(
            tenant_id=tenant_id,
            entry_id=entry_id,
            user_id=user_id,
        )
        if entry is None:
            return None
        entry.notiz = neue_notiz
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def storno(
        self,
        *,
        tenant_id: UUID,
        entry_id: UUID,
        user_id: UUID,
        storniert_von: UUID,
        storno_grund: str,
        storniert_am: datetime,
    ) -> Optional[Zeiteintrag]:
        """Storno statt Löschung (GoBD): Flags setzen, Zeile bleibt.

        Tenant/User-Scoping wie get() — ein fremder Eintrag verhält sich
        wie ein nicht existierender (Router antwortet 404).
        """
        entry = await self.get(
            tenant_id=tenant_id,
            entry_id=entry_id,
            user_id=user_id,
        )
        if entry is None:
            return None

        entry.is_storniert = True
        entry.storniert_am = storniert_am
        entry.storniert_von = storniert_von
        entry.storno_grund = storno_grund
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry
