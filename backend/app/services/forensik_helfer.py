"""Gemeinsame Helfer der Forensik-Lader: Fenster, Namen, Sperren."""
from datetime import date, datetime
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.tenant_settings import TenantSettings
from app.repositories.stundenzettel_repo import mitarbeiter_name
from app.services.forensik_regeln import SCHWELLEN, Festschreibungen, als_utc


def im_fenster(spalte: ColumnElement, start: datetime, ende: datetime) -> Tuple[ColumnElement, ColumnElement]:
    return spalte >= start, spalte <= ende


async def zeilen_laden(db: AsyncSession, stmt) -> List[Mapping]:
    result = await db.execute(stmt)
    return result.mappings().all()


def uuid_aus_wert(wert: object) -> Optional[UUID]:
    """Kennung aus einem JSON-Wert; Unlesbares bleibt unbekannt statt Fehler."""
    try:
        return UUID(str(wert))
    except (TypeError, ValueError):
        return None


def uuid_aus_json(quellen: Sequence[Optional[Mapping]], *schluessel: str) -> Optional[UUID]:
    for quelle in quellen:
        for schluessel_name in schluessel:
            if quelle is None:
                break
            kennung = uuid_aus_wert(quelle.get(schluessel_name))
            if kennung is not None:
                return kennung
    return None


def datum_aus_wert(wert: object) -> Optional[date]:
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    try:
        return date.fromisoformat(str(wert)[:10])
    except (TypeError, ValueError):
        return None


def kuerzen(wert: object, laenge: int = 120) -> str:
    """Text einzeilig und begrenzt; fehlende Werte stehen als Strich, nicht als 'None'."""
    if wert is None:
        return "–"
    text = " ".join(str(wert).split())
    return text if len(text) <= laenge else text[: laenge - 1] + "…"


async def namen_laden(db: AsyncSession, tenant_id: UUID, ids: Iterable[UUID]) -> Dict[UUID, str]:
    """Anzeigenamen einer Menge von Mitarbeitenden in einer Abfrage."""
    schluessel = sorted({kennung for kennung in ids if kennung is not None})
    if not schluessel:
        return {}
    stmt = select(
        Mitarbeiter.id, Mitarbeiter.name, Mitarbeiter.vorname, Mitarbeiter.nachname
    ).where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id.in_(schluessel))
    return {
        zeile["id"]: mitarbeiter_name(zeile["name"], zeile["vorname"], zeile["nachname"])
        for zeile in await zeilen_laden(db, stmt)
    }


async def festschreibungen_laden(
    db: AsyncSession, tenant_id: UUID, ab_jahr: int
) -> Festschreibungen:
    """Monate der Lohn-Stufe mit Festschreibung seit `ab_jahr`."""
    m = Monatsabschluss
    stmt = select(m.user_id, m.jahr, m.monat, m.festgeschrieben_am).where(
        m.tenant_id == tenant_id,
        m.festgeschrieben_am.is_not(None),
        m.jahr >= ab_jahr,
    )
    return {
        (zeile["user_id"], zeile["jahr"], zeile["monat"]): als_utc(zeile["festgeschrieben_am"])
        for zeile in await zeilen_laden(db, stmt)
    }


async def drift_schwelle_laden(db: AsyncSession, tenant_id: UUID) -> int:
    """Warnschwelle der Mandanteneinstellung, sonst der Standard."""
    stmt = select(TenantSettings.clock_drift_warn_sec).where(
        TenantSettings.tenant_id == tenant_id
    )
    result = await db.execute(stmt)
    wert = result.scalar_one_or_none()
    return int(wert) if wert else SCHWELLEN["drift_standard_sec"]
