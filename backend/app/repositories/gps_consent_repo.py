"""
TimeStamps Backend - GPS-Consent Repository

Persistiert Einwilligungen zur Standorterfassung (DSGVO Art. 7 Abs. 1:
die Verantwortlichkeit fuer den Nachweis liegt beim Verantwortlichen).
record_consent laeuft in der Transaktion des Routers (clock_in) — Consent,
Zeiteintrag und AuditLog werden gemeinsam committet oder gar nicht.

Multi-Tenancy: Jede Query erzwingt tenant_id, niemals aus dem Request-Body.
"""
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gps_consent import GPSConsent


class GPSConsentRepo:
    """Data access for GPSConsent. All methods require tenant_id (from JWT)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def record_consent(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        zweck: str,
        given: bool = True,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
        zeiteintrag_id: Optional[UUID] = None,
    ) -> GPSConsent:
        """Protokolliert eine Einwilligungs-Entscheidung.

        given=False haelt fest, dass die Erfassung ausdruecklich verweigert
        wurde (Nachweis-Wert bei Streit); der Stempel-Pfad zeichnet nur
        erteilte Einwilligungen auf, da GPS ohne Consent per Schema-Validierung
        abgelehnt wird (422).
        """
        consent = GPSConsent(
            tenant_id=tenant_id,
            user_id=user_id,
            zweck=zweck,
            consent_given=given,
            gegeben_am=datetime.now(timezone.utc),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
            zeiteintrag_id=zeiteintrag_id,
        )
        self.session.add(consent)
        await self.session.flush()
        return consent

    async def list_for_user(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> List[GPSConsent]:
        """Complete Einwilligungs-Historie eines Mitarbeiters (Art. 15)."""
        stmt = (
            select(GPSConsent)
            .where(GPSConsent.tenant_id == tenant_id)
            .where(GPSConsent.user_id == user_id)
            .order_by(GPSConsent.gegeben_am.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def revoke(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        zweck: str,
    ) -> List[GPSConsent]:
        """Widerruft alle aktiven Einwilligungen zu einem Zweck (Art. 7 Abs. 3).

        Setzt widerrufen_am statt zu loeschen — der Nachweis ueber Erteilung
        UND Widerruf bleibt vollstaendig. Zurueckgegeben werden nur die
        tatsaechlich geaenderten Zeilen.
        """
        stmt = (
            select(GPSConsent)
            .where(GPSConsent.tenant_id == tenant_id)
            .where(GPSConsent.user_id == user_id)
            .where(GPSConsent.zweck == zweck)
            .where(GPSConsent.consent_given.is_(True))
            .where(GPSConsent.widerrufen_am.is_(None))
        )
        result = await self.session.execute(stmt)
        widerrufen = list(result.scalars().all())

        zeitpunkt = datetime.now(timezone.utc)
        for consent in widerrufen:
            consent.widerrufen_am = zeitpunkt
        if widerrufen:
            await self.session.flush()
        return widerrufen
