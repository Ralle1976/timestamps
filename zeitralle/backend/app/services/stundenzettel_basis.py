"""
TimeStamps Backend - Projekt-Stundenzettel Basis (MS 13)

Shared reads and helpers of the weekly sheet: the two list views, the detail
with its matrix, the tenant-checked lookup and the recalculation of the week.
The employee's draft lives in stundenzettel_service, the approval state
machine in stundenzettel_workflow - both build on this class.
"""
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Set
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stundenzettel import Stundenzettel
from app.repositories.audit_repo import AuditRepo
from app.repositories.stundenzettel_repo import StundenzettelRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.schemas.stundenzettel import StundenzettelDetail, StundenzettelKopf
from app.services import stundenzettel_views
from app.services.ist_abgleich_service import IstAbgleichService
from app.services.stundenzettel_regeln import StundenzettelFehler
from app.utils.zeitfenster import lokale_mitternacht

STEMPEL_SEITE = 2000
_STATUS_SATZ = {
    "entwurf": "nicht im Entwurf",
    "abgegeben": "nicht abgegeben",
    "freigegeben": "nicht freigegeben",
}


class StundenzettelBasisService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = StundenzettelRepo(session)
        self.zeit_repo = ZeiteintragRepo(session)
        self.settings = TenantSettingsRepo(session)
        self.audit = AuditRepo(session)

    # --- reads ------------------------------------------------------------

    async def liste(self, *, tenant_id: UUID, user_id: UUID, jahr: int) -> List[StundenzettelKopf]:
        return await self._koepfe(tenant_id, await self.repo.list_jahr(tenant_id, user_id, jahr))

    async def inbox(self, *, tenant_id: UUID) -> List[StundenzettelKopf]:
        return await self._koepfe(tenant_id, await self.repo.list_inbox(tenant_id))

    async def hole(self, *, tenant_id: UUID, bogen_id: UUID) -> StundenzettelDetail:
        return await self.detail(tenant_id, await self.bogen_oder_404(tenant_id, bogen_id))

    async def detail(self, tenant_id: UUID, bogen: Stundenzettel) -> StundenzettelDetail:
        positionen = await self.repo.list_positionen(bogen.id)
        auftraege = await self.repo.auftrag_kopf(
            tenant_id, {position.auftrag_id for position in positionen}
        )
        namen = await self.beteiligte_namen(tenant_id, [bogen])
        return stundenzettel_views.detail(
            bogen,
            positionen,
            user_name=namen.get(bogen.user_id, "Unbekannt"),
            namen=namen,
            auftraege=auftraege,
        )

    async def _koepfe(
        self, tenant_id: UUID, boegen: Sequence[Stundenzettel]
    ) -> List[StundenzettelKopf]:
        namen = await self.beteiligte_namen(tenant_id, boegen)
        return [
            stundenzettel_views.kopf(
                bogen, user_name=namen.get(bogen.user_id, "Unbekannt"), namen=namen
            )
            for bogen in boegen
        ]

    # --- helpers ----------------------------------------------------------

    async def bogen_oder_404(self, tenant_id: UUID, bogen_id: UUID) -> Stundenzettel:
        bogen = await self.repo.get(tenant_id, bogen_id)
        if bogen is None:
            raise StundenzettelFehler(404, "Der Stundenzettel wurde nicht gefunden.")
        return bogen

    def nur_entwurf(self, bogen: Stundenzettel) -> None:
        self.erwarte(bogen, "entwurf")

    def erwarte(self, bogen: Stundenzettel, status: str) -> None:
        if bogen.status != status:
            satz = (
                "Der Stundenzettel ist storniert."
                if bogen.status == "storniert"
                else f"Der Stundenzettel ist {_STATUS_SATZ[status]}."
            )
            raise StundenzettelFehler(409, satz)

    async def selbstfreigabe(self, tenant_id: UUID) -> bool:
        row = await self.settings.get(tenant_id=tenant_id)
        return bool(row is not None and row.stundenzettel_selbstfreigabe)

    async def stempel_der_woche(
        self, tenant_id: UUID, user_id: UUID, kw_start: date
    ) -> List[Any]:
        """All stamps from the Monday to the Monday after (one day of buffer
        for a night shift), page by page - a silent limit would hide the
        conflict of a late week."""
        eintraege: List[Any] = []
        offset = 0
        while True:
            batch = await self.zeit_repo.list_for_user(
                tenant_id=tenant_id,
                user_id=user_id,
                von_datum=lokale_mitternacht(kw_start),
                bis_datum=lokale_mitternacht(kw_start + timedelta(days=8)),
                limit=STEMPEL_SEITE,
                offset=offset,
            )
            eintraege.extend(batch)
            if len(batch) < STEMPEL_SEITE:
                return eintraege
            offset += STEMPEL_SEITE

    async def recalc(
        self,
        tenant_id: UUID,
        bogen: Stundenzettel,
        grund: str,
        user_id: UUID,
        ip_adresse: Optional[str],
        user_agent: Optional[str],
    ) -> None:
        """Recalculates the week in this transaction - a failure undoes the
        status change too (no approved sheet without its work days)."""
        await IstAbgleichService(self.session).recalc_bereich(
            tenant_id=tenant_id,
            user_id=bogen.user_id,
            von=bogen.kw_start,
            bis=bogen.kw_start + timedelta(days=6),
            grund=grund,
            ausloeser_user_id=user_id,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )

    async def beteiligte_namen(
        self, tenant_id: UUID, boegen: Sequence[Stundenzettel]
    ) -> Dict[UUID, str]:
        beteiligte: Set[UUID] = set()
        for bogen in boegen:
            beteiligte.add(bogen.user_id)
            beteiligte.update(
                wert
                for wert in (
                    bogen.abgegeben_von,
                    bogen.freigegeben_von,
                    bogen.zurueckgegeben_von,
                    bogen.storniert_von,
                )
                if wert
            )
        return await self.repo.mitarbeiter_namen(tenant_id, beteiligte)
