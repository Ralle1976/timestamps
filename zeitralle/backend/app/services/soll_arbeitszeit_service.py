"""
TimeStamps Backend - Soll-Arbeitszeit-Service
Berechnet die Soll-Arbeitszeit eines Zeitraums aus dem Tenant-Kalender
(Arbeitstage + Soll-Wochenstunden, abzüglich tenant-eigener Feiertage).

Der Kern ist eine reine Funktion (kein DB-Zugriff), die Fassade lädt
Kalender + Feiertage und delegiert.

TODO Folgetask (Ist-Abgleich): Gegenüberstellung Soll vs. Ist aus den
Zeiteinträgen (kommen/gehen-Tag-Paarung). Die Ist-Dauer wird dann
dauer-basiert via app.utils.rundung.RundungsService.berechne_arbeitsdauer
gerundet (einmalige Netto-Rundung, keine Doppelrundung) — bewusst NICHT
Teil dieses MVPs.
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Set
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitszeitkalender import WOCHENTAGE, Arbeitszeitkalender
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo

_ZWEI_STELLEN = Decimal("0.01")


def soll_stunden_fuer_zeitraum(
    arbeitstage: list[str],
    soll_wochenstunden: Decimal,
    tages_soll: Decimal,
    feiertage: Set[date],
    von: date,
    bis: date,
) -> Decimal:
    """
    Berechnet die Soll-Arbeitsstunden für den Zeitraum [von, bis] inklusive.

    Gezählt werden alle Tage, deren Wochentag in `arbeitstage` liegt UND
    die kein Feiertag sind; das Ergebnis ist anzahl_arbeitstage * tages_soll
    (2 Dezimalstellen, ROUND_HALF_UP).

    Args:
        arbeitstage: Gültige Tages-Kürzel (mo, di, mi, do, fr, sa, so).
        soll_wochenstunden: Wochen-Soll des Kalenders — Teil der Signatur,
            weil der Ist-Abgleich-Folgetask wochenbasierte Pro-rata-Rechnung
            braucht; das MVP rechnet ausschließlich über `tages_soll`.
        tages_soll: Tages-Soll (z.B. vom Kalender-Property `tages_soll`).
        feiertage: Feiertage des Tenants (diese Tage zählen nicht).
        von: Erster Tag des Zeitraums (inklusive).
        bis: Letzter Tag des Zeitraums (inklusive).

    Returns:
        Soll-Stunden als Decimal mit 2 Dezimalstellen; "0.00" bei
        von > bis oder leerer Arbeitstage-Liste.
    """
    if von > bis or not arbeitstage:
        return Decimal("0.00")

    arbeitstage_set = set(arbeitstage)
    anzahl = 0
    tag = von
    while tag <= bis:
        if WOCHENTAGE[tag.weekday()] in arbeitstage_set and tag not in feiertage:
            anzahl += 1
        tag += timedelta(days=1)

    return (Decimal(anzahl) * tages_soll).quantize(
        _ZWEI_STELLEN, rounding=ROUND_HALF_UP
    )


class SollArbeitszeitService:
    """
    Dünne asynchrone Fassade: lädt Kalender + Feiertage des Tenants
    (über das Repo) und rechnet damit. Kein eigener DB-Zugriff abseits
    des Repos.
    """

    def __init__(self, session: AsyncSession):
        self.repo = ArbeitszeitkalenderRepo(session)

    async def lade_kalender(self, *, tenant_id: UUID) -> Optional[Arbeitszeitkalender]:
        """Aktiver Kalender des Tenants (MVP: immer der neueste Satz)."""
        return await self.repo.get_kalender(tenant_id=tenant_id)

    async def lade_feiertage(self, *, tenant_id: UUID) -> Set[date]:
        """Alle Feiertagstage des Tenants als Menge (für die Soll-Rechnung)."""
        feiertage = await self.repo.list_feiertage(tenant_id=tenant_id)
        return {f.datum for f in feiertage}

    async def soll_fuer_zeitraum(self, *, tenant_id: UUID, von: date, bis: date) -> Decimal:
        """
        Soll-Stunden für den Zeitraum; wirft LookupError, wenn der Tenant
        keinen Kalender konfiguriert hat (Router mappt auf 404).
        """
        kalender = await self.lade_kalender(tenant_id=tenant_id)
        if kalender is None:
            raise LookupError("Kein Arbeitszeitkalender für Tenant konfiguriert")

        return soll_stunden_fuer_zeitraum(
            arbeitstage=kalender.arbeitstage_liste,
            soll_wochenstunden=Decimal(kalender.soll_wochenstunden),
            tages_soll=kalender.tages_soll,
            feiertage=await self.lade_feiertage(tenant_id=tenant_id),
            von=von,
            bis=bis,
        )
