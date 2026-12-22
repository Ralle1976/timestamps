"""
TimeStamps Backend - Gemeinsame Helfer der Urlaubskonten-Router

Bildet ein Konto auf die Antwort-Schemata (mit und ohne Live-Stand) und löst
die Angaben aus dem Mitarbeiterstamm dazu auf. Bewusst ohne eigenen Router:
Die Routen liegen in urlaubskonten.py (Kontenverwaltung, Admin) und
urlaubskonten_abfragen.py (Abfragen für alle Angemeldeten).
"""
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.schemas.urlaubskonto import KontoMitStandResponse, UrlaubskontoResponse


def _konto_response(
    konto,
    *,
    mitarbeiter_name: Optional[str] = None,
    personalnummer: Optional[str] = None,
    mitarbeiter_aktiv: Optional[bool] = None,
    vertreter_name: Optional[str] = None,
    vertreter_aktiv: Optional[bool] = None,
) -> UrlaubskontoResponse:
    """Map an account row to its API response schema."""
    now = datetime.now(timezone.utc)
    return UrlaubskontoResponse(
        id=konto.id,
        tenant_id=konto.tenant_id,
        user_id=konto.user_id,
        mitarbeiter_name=mitarbeiter_name,
        personalnummer=personalnummer,
        mitarbeiter_aktiv=mitarbeiter_aktiv,
        vertreter_id=konto.vertreter_id,
        vertreter_name=vertreter_name,
        vertreter_aktiv=vertreter_aktiv,
        jahr=konto.jahr,
        jahresanspruch_tage=float(konto.jahresanspruch_tage),
        uebertrag_tage=float(konto.uebertrag_tage),
        eintrittsdatum=konto.eintrittsdatum,
        austrittsdatum=konto.austrittsdatum,
        verfallen_am=konto.verfallen_am,
        verreichte_tage_snapshot=(
            float(konto.verreichte_tage_snapshot)
            if konto.verreichte_tage_snapshot is not None
            else None
        ),
        notiz=konto.notiz,
        created_at=konto.created_at or now,
        updated_at=konto.updated_at or now,
    )


def _konto_mit_stand(
    konto,
    stand: dict,
    *,
    mitarbeiter_name: Optional[str] = None,
    personalnummer: Optional[str] = None,
    mitarbeiter_aktiv: Optional[bool] = None,
    vertreter_name: Optional[str] = None,
    vertreter_aktiv: Optional[bool] = None,
) -> KontoMitStandResponse:
    """Konto-Rohdaten + Live-Stand kombinieren."""
    return KontoMitStandResponse(
        konto=_konto_response(
            konto,
            mitarbeiter_name=mitarbeiter_name,
            personalnummer=personalnummer,
            mitarbeiter_aktiv=mitarbeiter_aktiv,
            vertreter_name=vertreter_name,
            vertreter_aktiv=vertreter_aktiv,
        ),
        stand=stand,
    )


async def _mitarbeiter_namen_map(
    db: AsyncSession, tenant_id: uuid.UUID, user_ids: List[Optional[uuid.UUID]]
) -> Dict[uuid.UUID, Tuple[str, Optional[str], bool]]:
    ids = [uid for uid in user_ids if uid is not None]
    if not ids:
        return {}
    rows = (
        await db.execute(
            select(
                Mitarbeiter.id, Mitarbeiter.name, Mitarbeiter.personalnummer, Mitarbeiter.is_active
            ).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id.in_(ids),
            )
        )
    ).all()
    return {uid: (name, pnr, bool(aktiv)) for uid, name, pnr, aktiv in rows}


async def _stamm_angaben(db: AsyncSession, tenant_id: uuid.UUID, konto) -> dict:
    """Angaben aus dem Mitarbeiterstamm fuer die Antwort zu einem Konto: Name,
    Personalnummer und Status des Kontoinhabers, dazu Name und Status seines
    Vertreters (#222). Aufgeloest wird nur innerhalb des Mandanten."""
    ohne = (None, None, None)
    namen = await _mitarbeiter_namen_map(db, tenant_id, [konto.user_id, konto.vertreter_id])
    vertreter_name, _, vertreter_aktiv = namen.get(konto.vertreter_id, ohne)
    return {
        "mitarbeiter_name": namen.get(konto.user_id, ohne)[0],
        "personalnummer": namen.get(konto.user_id, ohne)[1],
        "mitarbeiter_aktiv": namen.get(konto.user_id, ohne)[2],
        "vertreter_name": vertreter_name,
        "vertreter_aktiv": vertreter_aktiv,
    }
