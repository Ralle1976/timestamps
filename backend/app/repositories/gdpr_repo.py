"""
TimeStamps Backend - GDPR Export Repository

Kapselt alle Lese-Queries fuer den Art.-15-Export ueber SQLAlchemy asyncpg.
Multi-Tenancy: jede Query erzwingt tenant_id, damit kein Cross-Tenant-Zugriff
moeglich ist.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.audit_log import AuditLog
from app.models.gps_consent import GPSConsent
from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import KontoBewegung
from app.models.zeiteintrag import Zeiteintrag
from app.utils.zeitfenster import kalendertag_filter

# Audit-Log im Export begrenzen: Art. 15 verlangt Vollstaendigkeit der
# Kategorien, nicht jede einzelne Zeile — 1000 neueste Eintraege decken
# regulaere Nutzerhistorien ab.
AUDIT_LOG_LIMIT = 1000


class GDPRRepo:
    """Read-only data access for the GDPR Art. 15 export."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def resolve_mitarbeiter_id(
        self, user_id: UUID, tenant_id: UUID
    ) -> Optional[UUID]:
        """Resolve the caller-supplied id to mitarbeiter.id.

        get_current_user liefert bereits mitarbeiter.id, daher wird zuerst
        der Primaerschluessel geprueft (Router-Pfad, ein indizierter Hit).
        Der Fallback auf auth_user_id bleibt als Sicherheitsnetz fuer
        Aufrufer ausserhalb des Routers (Scripts/Integrationstests), die
        noch die JWT-sub reichen — ohne ihn lieferte der Export still
        leere Daten.
        """
        for spalte in (Mitarbeiter.id, Mitarbeiter.auth_user_id):
            stmt = (
                select(Mitarbeiter.id)
                .where(spalte == user_id)
                .where(Mitarbeiter.tenant_id == tenant_id)
            )
            result = await self.session.execute(stmt)
            found = result.scalar_one_or_none()
            if found is not None:
                return found
        return None

    async def get_mitarbeiter(
        self, user_id: UUID, tenant_id: UUID
    ) -> Optional[Mitarbeiter]:
        """Stammdaten-Zeile inkl. Kolonne-Name (selectinload statt Join)."""
        stmt = (
            select(Mitarbeiter)
            .where(Mitarbeiter.id == user_id)
            .where(Mitarbeiter.tenant_id == tenant_id)
            .options(selectinload(Mitarbeiter.kolonne))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_zeiteintraege(
        self,
        user_id: UUID,
        tenant_id: UUID,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> List[Zeiteintrag]:
        """Zeiteintraege des Users, optional auf einen Zeitraum eingeschraenkt.

        Die Filter sind Kalendertage: '2026-01-31' schliesst den ganzen
        31.01. ein. Ohne die Umrechnung auf Ortszeit (kalendertag_filter)
        endete der Filter um 00:00 - der letzte Tag fehlte im Auskunft-
        Export (Art. 15 DSGVO).
        """
        fenster_start, fenster_ende = kalendertag_filter(date_from, date_to)
        stmt = (
            select(Zeiteintrag)
            .where(Zeiteintrag.user_id == user_id)
            .where(Zeiteintrag.tenant_id == tenant_id)
            .options(
                selectinload(Zeiteintrag.auftrag),
                selectinload(Zeiteintrag.kolonne),
            )
            .order_by(Zeiteintrag.timestamp.desc())
        )
        if fenster_start is not None:
            stmt = stmt.where(Zeiteintrag.timestamp >= fenster_start)
        if fenster_ende is not None:
            stmt = stmt.where(Zeiteintrag.timestamp <= fenster_ende)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_antraege(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[Antrag]:
        stmt = (
            select(Antrag)
            .where(Antrag.user_id == user_id)
            .where(Antrag.tenant_id == tenant_id)
            .options(selectinload(Antrag.genehmiger))
            .order_by(Antrag.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_arbeitszeitkonto(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[Arbeitszeitkonto]:
        stmt = (
            select(Arbeitszeitkonto)
            .where(Arbeitszeitkonto.user_id == user_id)
            .where(Arbeitszeitkonto.tenant_id == tenant_id)
            .order_by(Arbeitszeitkonto.monat.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_urlaubskonten(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[Urlaubskonto]:
        stmt = (
            select(Urlaubskonto)
            .where(Urlaubskonto.user_id == user_id)
            .where(Urlaubskonto.tenant_id == tenant_id)
            .order_by(Urlaubskonto.jahr.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_konto_bewegungen(
        self,
        user_id: UUID,
        tenant_id: UUID,
        konto_typ: Optional[str] = None,
    ) -> List[KontoBewegung]:
        stmt = (
            select(KontoBewegung)
            .where(KontoBewegung.user_id == user_id)
            .where(KontoBewegung.tenant_id == tenant_id)
        )
        if konto_typ is not None:
            stmt = stmt.where(KontoBewegung.konto_typ == konto_typ)
        stmt = stmt.order_by(
            KontoBewegung.gueltig_am.desc(),
            KontoBewegung.created_at.desc(),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_audit_log(
        self, user_id: UUID, tenant_id: UUID, limit: int = AUDIT_LOG_LIMIT
    ) -> List[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.user_id == user_id)
            .where(AuditLog.tenant_id == tenant_id)
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_gps_consents(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[GPSConsent]:
        """Einwilligungs-Historie zur Standorterfassung (Art. 15 + Art. 7)."""
        stmt = (
            select(GPSConsent)
            .where(GPSConsent.user_id == user_id)
            .where(GPSConsent.tenant_id == tenant_id)
            .order_by(GPSConsent.gegeben_am.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
