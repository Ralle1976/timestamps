"""
TimeStamps Backend - Planung: Arbeitstage mit DB-Anbindung (MS 9)

Loads the tenant calendar and holidays, then uses the pure rules of
planung_arbeitstage: which days may be planned and how a multi-day span
splits around skipped days.
"""
from datetime import date, datetime
from typing import List, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.services.planung_arbeitstage import (
    STANDARD_ARBEITSTAGE,
    Segment,
    erlaubte_tage,
    tages_segmente,
)
from app.services.planung_fehler import Ungueltig
from app.services.planung_konflikt import lokale_tage


class PlanungArbeitstageService:
    def __init__(self, session: AsyncSession):
        self.stammdaten = PlanungStammdatenRepo(session)

    async def arbeitstage(self, tenant_id) -> Tuple[str, ...]:
        kalender = await self.stammdaten.get_kalender(tenant_id=tenant_id)
        if kalender is not None and kalender.arbeitstage_liste:
            return tuple(kalender.arbeitstage_liste)
        return STANDARD_ARBEITSTAGE

    async def feiertage(self, tenant_id, von: date, bis: date) -> dict:
        return await self.stammdaten.feiertage(tenant_id=tenant_id, von=von, bis=bis)

    async def segmente(
        self,
        tenant_id,
        *,
        start: datetime,
        ende: datetime,
        include_saturdays: bool,
        include_sundays: bool,
        include_holidays: bool,
    ) -> List[Segment]:
        """Allowed daily blocks; a span over only allowed days stays one block."""
        alle_tage = lokale_tage(start, ende)
        tage = erlaubte_tage(
            alle_tage[0],
            alle_tage[-1],
            arbeitstage=await self.arbeitstage(tenant_id),
            feiertage=await self.feiertage(tenant_id, alle_tage[0], alle_tage[-1]),
            include_saturdays=include_saturdays,
            include_sundays=include_sundays,
            include_holidays=include_holidays,
        )
        if not tage:
            raise Ungueltig(
                "Im Zeitraum liegt kein erlaubter Arbeitstag – Ausnahme-Flags setzen"
            )
        # tages_segmente merges consecutive allowed days back into one block
        return tages_segmente(start, ende, tage)

    async def pruefe_zeitraum(
        self,
        tenant_id,
        *,
        start: datetime,
        ende: datetime,
        include_saturdays: bool,
        include_sundays: bool,
        include_holidays: bool,
    ) -> None:
        """A changed span may not silently swallow skipped days; set the flags."""
        alle_tage = lokale_tage(start, ende)
        tage = erlaubte_tage(
            alle_tage[0],
            alle_tage[-1],
            arbeitstage=await self.arbeitstage(tenant_id),
            feiertage=await self.feiertage(tenant_id, alle_tage[0], alle_tage[-1]),
            include_saturdays=include_saturdays,
            include_sundays=include_sundays,
            include_holidays=include_holidays,
        )
        if len(tage) != len(alle_tage):
            raise Ungueltig(
                "Der Zeitraum umfasst Sonntage, Feiertage oder freie Tage – "
                "include_sundays/include_holidays setzen oder Zeitraum kürzen"
            )
