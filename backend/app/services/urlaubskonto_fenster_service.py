"""
TimeStamps Backend - Employment window of the Urlaubskonten

An account row carries its own copy of eintrittsdatum/austrittsdatum and
every consumer of the entitlement reads that copy through konto_stand. This
module keeps the copy in step with the employee master: as the default when
an account is created, and on every change of the master data or of the
lifecycle (exit, re-entry).

The master describes the current employment. A return starts a new one on
its day; the accounts follow from that year on and keep the years before.
"""
from datetime import date
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import MitarbeiterHistorie
from app.repositories.audit_repo import AuditRepo

# (eintrittsdatum, austrittsdatum); None leaves that side of the window open.
Fenster = Tuple[Optional[date], Optional[date]]
FENSTER_FELDER = ("eintrittsdatum", "austrittsdatum")

# An account with its old and new values.
Aenderung = Tuple[Urlaubskonto, Dict[str, Optional[date]], Dict[str, Optional[date]]]


async def stamm_fenster(db: AsyncSession, tenant_id: UUID, user_id: UUID) -> Fenster:
    """Employment window of the employee master, (None, None) without a row."""
    row = (
        await db.execute(
            select(Mitarbeiter.eintrittsdatum, Mitarbeiter.austrittsdatum).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == user_id,
            )
        )
    ).one_or_none()
    return (row[0], row[1]) if row else (None, None)


async def letzte_rueckkehr(db: AsyncSession, tenant_id: UUID, user_id: UUID) -> Optional[date]:
    """Day of the last return, from the employment history; None without one."""
    return (
        await db.execute(
            select(func.max(MitarbeiterHistorie.gueltig_ab)).where(
                MitarbeiterHistorie.tenant_id == tenant_id,
                MitarbeiterHistorie.mitarbeiter_id == user_id,
                MitarbeiterHistorie.aktion == "wiedereintritt",
            )
        )
    ).scalar_one_or_none()


def fenster_ist_umgekehrt(fenster: Fenster) -> bool:
    """Both sides set and the exit before the entry."""
    return fenster[0] is not None and fenster[1] is not None and fenster[1] < fenster[0]


def fenster_fuer_anlage(form: Fenster, stamm: Fenster) -> Fenster:
    """Window of a new account: a blank form side takes the master value,
    unless that turns the window typed in the form upside down."""
    eintritt = form[0] if form[0] is not None else stamm[0]
    austritt = form[1] if form[1] is not None else stamm[1]
    umgekehrt = fenster_ist_umgekehrt((eintritt, austritt))
    return form if umgekehrt else (eintritt, austritt)


def audit_werte(felder: Dict[str, object]) -> Dict[str, Optional[str]]:
    """Field values for the audit trail: ISO dates, JSON null for "not set"."""
    return {name: str(wert) if wert is not None else None for name, wert in felder.items()}


def ab_jahr(alt_wert: Optional[date], neu_wert: Optional[date]) -> int:
    """First account year a changed side goes into: the earlier of the two
    years it stood in (0 if neither is set)."""
    jahre = [wert.year for wert in (alt_wert, neu_wert) if wert is not None]
    return min(jahre, default=0)


async def fenster_aus_stammsatz_uebernehmen(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    *,
    alt: Fenster,
    neu: Fenster,
    neues_verhaeltnis: bool,
    actor_id: UUID,
    ip_adresse: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> List[Aenderung]:
    """Moves the accounts of an employee onto the window of the master and
    logs every account that really changed.

    A master side that changed goes into the accounts from the earlier of
    its two years on: an exit into the accounts from its year on, so a year
    that ended before keeps its window. After a return (neues_verhaeltnis)
    the accounts follow from the year of return on only; the years before
    keep the window of the former employment. Did the former exit fall into
    the year of return as well, the account of that year keeps its entry and
    is only opened again, so the months before the exit stay counted.
    """
    konten = (
        await db.execute(
            select(Urlaubskonto).where(
                Urlaubskonto.tenant_id == tenant_id,
                Urlaubskonto.user_id == user_id,
            )
        )
    ).scalars().all()

    rueckkehr_jahr = neu[0].year if neues_verhaeltnis and neu[0] is not None else None
    aenderungen: List[Aenderung] = []
    for konto in konten:
        ziel = {}
        for feld, alt_wert, neu_wert in zip(FENSTER_FELDER, alt, neu):
            if neu_wert == alt_wert:
                continue
            if konto.jahr >= (rueckkehr_jahr or ab_jahr(alt_wert, neu_wert)):
                ziel[feld] = neu_wert
        if konto.jahr == rueckkehr_jahr and alt[1] is not None and alt[1].year == rueckkehr_jahr:
            ziel.pop("eintrittsdatum", None)
        alt_felder = {feld: getattr(konto, feld) for feld in ziel}
        if alt_felder == ziel:
            continue
        for feld, wert in ziel.items():
            setattr(konto, feld, wert)
        aenderungen.append((konto, alt_felder, ziel))

    if not aenderungen:
        return aenderungen
    await db.flush()
    for konto, alt_wert, neuer_wert in aenderungen:
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=actor_id,
            aktion="urlaubskonto_update",
            entitaet_typ="urlaubskonto",
            entitaet_id=konto.id,
            alt_wert=audit_werte(alt_wert),
            neuer_wert={**audit_werte(neuer_wert), "anlass": "mitarbeiterstamm"},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
    return aenderungen
