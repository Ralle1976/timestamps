"""
TimeStamps Backend - Projekt-Stundenzettel Workflow (MS 13)

The approval state machine: entwurf -> abgegeben -> freigegeben, back to
entwurf with a reason, and the storno of the whole approved sheet with a
reason. Every change logs to the audit trail in the caller's transaction (the
route commits); approval and storno recalculate the Ist-Abgleich of the week
in the same transaction.

A day with stamps beats the sheet: a submission that touches such a day is
refused (409 with the affected days) instead of counting twice.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.stundenzettel import StundenzettelDetail
from app.services.stundenzettel_basis import StundenzettelBasisService
from app.services.stundenzettel_regeln import (
    StundenzettelFehler,
    gesamt_stunden,
    matrixbild,
    pruefe_grund,
    stempel_konflikt_tage,
    tages_ueberschreitung,
)

ENTITAET = "stundenzettel"


class StundenzettelWorkflow(StundenzettelBasisService):
    """Submitting, approving, returning and cancelling a sheet."""

    def __init__(self, session: AsyncSession):
        super().__init__(session)

    async def abgeben(
        self,
        *,
        tenant_id: UUID,
        bogen_id: UUID,
        user_id: UUID,
        notiz: Optional[str] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> StundenzettelDetail:
        bogen = await self.bogen_oder_404(tenant_id, bogen_id)
        self.nur_entwurf(bogen)
        positionen = await self.repo.list_positionen(bogen.id)
        if not positionen:
            raise StundenzettelFehler(409, "Der Stundenzettel hat noch keine Positionen.")
        tag = tages_ueberschreitung(bogen.kw_start, positionen)
        if tag is not None:
            raise StundenzettelFehler(
                422, f"Am {tag.strftime('%d.%m.%Y')} sind mehr als 16 Stunden eingetragen."
            )
        stempel = await self.stempel_der_woche(tenant_id, user_id, bogen.kw_start)
        konflikte = stempel_konflikt_tage(bogen.kw_start, positionen, stempel)
        if konflikte:
            raise StundenzettelFehler(
                409,
                "An Tagen mit Stempeln dürfen keine Stunden im Stundenzettel stehen.",
                stempel_tage=[datum.isoformat() for datum in konflikte],
            )
        bogen.gesamt_stunden = gesamt_stunden(positionen)
        bogen.status = "abgegeben"
        bogen.abgegeben_am = datetime.now(timezone.utc)
        bogen.abgegeben_von = user_id
        bogen.notiz = notiz
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="stundenzettel_abgegeben",
            entitaet_typ=ENTITAET,
            entitaet_id=bogen.id,
            neuer_wert=matrixbild(bogen.kw_start, positionen),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        await self.session.flush()
        return await self.detail(tenant_id, bogen)

    async def freigeben(
        self,
        *,
        tenant_id: UUID,
        bogen_id: UUID,
        user_id: UUID,
        notiz: Optional[str] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> StundenzettelDetail:
        """Approves a submitted sheet; four eyes unless the tenant allows
        self-approval (one-person business). Recalculates the week."""
        bogen = await self.bogen_oder_404(tenant_id, bogen_id)
        self.erwarte(bogen, "abgegeben")
        if bogen.user_id == user_id and not await self.selbstfreigabe(tenant_id):
            raise StundenzettelFehler(
                403, "Der eigene Stundenzettel kann nicht selbst freigegeben werden."
            )
        bogen.status = "freigegeben"
        bogen.freigegeben_am = datetime.now(timezone.utc)
        bogen.freigegeben_von = user_id
        bogen.freigegeben_notiz = notiz
        await self.recalc(
            tenant_id, bogen, "stundenzettel_freigegeben", user_id, ip_adresse, user_agent
        )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="stundenzettel_freigegeben",
            entitaet_typ=ENTITAET,
            entitaet_id=bogen.id,
            neuer_wert={"notiz": notiz, "gesamt_stunden": str(bogen.gesamt_stunden)},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        await self.session.flush()
        return await self.detail(tenant_id, bogen)

    async def zurueckgeben(
        self,
        *,
        tenant_id: UUID,
        bogen_id: UUID,
        user_id: UUID,
        grund: str,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> StundenzettelDetail:
        bogen = await self.bogen_oder_404(tenant_id, bogen_id)
        self.erwarte(bogen, "abgegeben")
        grund = pruefe_grund(grund)
        bogen.status = "entwurf"
        bogen.zurueckgegeben_am = datetime.now(timezone.utc)
        bogen.zurueckgegeben_von = user_id
        bogen.zurueckgabe_grund = grund
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="stundenzettel_zurueckgegeben",
            entitaet_typ=ENTITAET,
            entitaet_id=bogen.id,
            neuer_wert={"grund": grund},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        await self.session.flush()
        return await self.detail(tenant_id, bogen)

    async def stornieren(
        self,
        *,
        tenant_id: UUID,
        bogen_id: UUID,
        user_id: UUID,
        grund: str,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> StundenzettelDetail:
        """Cancels a whole approved sheet (GoBD: never corrected in place).
        The week is recalculated, so the approved hours leave the work day."""
        bogen = await self.bogen_oder_404(tenant_id, bogen_id)
        self.erwarte(bogen, "freigegeben")
        grund = pruefe_grund(grund)
        bogen.status = "storniert"
        bogen.storniert_am = datetime.now(timezone.utc)
        bogen.storniert_von = user_id
        bogen.storno_grund = grund
        await self.recalc(
            tenant_id, bogen, "stundenzettel_storno", user_id, ip_adresse, user_agent
        )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="stundenzettel_storniert",
            entitaet_typ=ENTITAET,
            entitaet_id=bogen.id,
            neuer_wert={"grund": grund},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        await self.session.flush()
        return await self.detail(tenant_id, bogen)
