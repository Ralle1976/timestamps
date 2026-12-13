"""
TimeStamps Backend - Planung: gemeinsame Stammdaten-Helfer (MS 9)

Checks and payload helpers both master-data services need, so the rules are
not duplicated: tenant-bound references, weekday text, audit values.
"""
from datetime import date
from decimal import Decimal
from typing import Optional, Sequence
from uuid import UUID

from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.services.planung_fehler import Ungueltig

ARBEITSTAGE_REIHENFOLGE = ("mo", "di", "mi", "do", "fr", "sa", "so")


def audit_wert(**werte) -> dict:
    """Audit payload with values the JSON column can store."""
    return {
        schluessel: (
            str(wert) if isinstance(wert, (UUID, Decimal, date)) else wert
        )
        for schluessel, wert in werte.items()
    }


async def pruefe_kolonne(
    repo: PlanungStammdatenRepo, tenant_id: UUID, kolonne_id: Optional[UUID]
) -> Optional[UUID]:
    if kolonne_id is None:
        return None
    if await repo.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id) is None:
        raise Ungueltig("kolonne_id verweist auf kein Objekt dieses Mandanten")
    return kolonne_id


async def pruefe_qualifikation(
    repo: PlanungStammdatenRepo,
    tenant_id: UUID,
    qualifikation_id: Optional[UUID],
    *,
    feld: str = "benoetigte_qualifikation_id",
) -> Optional[UUID]:
    if qualifikation_id is None:
        return None
    if await repo.get_qualifikation(
        tenant_id=tenant_id, qualifikation_id=qualifikation_id
    ) is None:
        raise Ungueltig(f"{feld} verweist auf kein Objekt dieses Mandanten")
    return qualifikation_id


def arbeitstage_text(tage: Optional[Sequence]) -> Optional[str]:
    """Ordered weekday text ("mo,di,fr") or None when the calendar applies."""
    if not tage:
        return None
    werte = {
        tag.value if hasattr(tag, "value") else str(tag)
        for tag in tage
    }
    return ",".join(tag for tag in ARBEITSTAGE_REIHENFOLGE if tag in werte) or None
