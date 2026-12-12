"""
TimeStamps Backend - Planung: Arbeitstage, Feiertage und Ausnahmen (MS 9)

Der SOLL-Planer überspringt standardmäßig Sonntage, gesetzliche Feiertage
und Tage außerhalb des Arbeitszeitmodells. Je Termin und Serie heben
include_saturdays/include_sundays/include_holidays das einzeln auf.
Reine Regeln ohne DB, damit sie ohne PostgreSQL testbar bleiben.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Iterable, List, Mapping, Optional, Sequence

from app.utils.schichtpaarung import LOKALE_ZEITZONE

STANDARD_ARBEITSTAGE = ("mo", "di", "mi", "do", "fr")
WOCHENTAG_KURZEL = ("mo", "di", "mi", "do", "fr", "sa", "so")

HINDERNIS_SONNTAG = "sonntag"
HINDERNIS_SAMSTAG = "samstag"
HINDERNIS_FEIERTAG = "feiertag"
HINDERNIS_ARBEITSTAG = "arbeitstag"

ARBZG_ERSATZRUHETAG = (
    "ArbZG §9/§11: Arbeit an Sonn- und Feiertagen ist grundsätzlich verboten; "
    "Ausnahmen brauchen einen Ersatzruhetag."
)
ESTG_ZUSCHLAG = (
    "§3b EStG: Sonn-/Feiertagszuschläge sind nur auf den Grundlohn steuerfrei "
    "(Zuschlagslogik MS 8)."
)
ARBZG_VERSCHOBEN = (
    "ArbZG §11: Ein auf einen Arbeitstag verschobener Feiertagstermin lässt den "
    "Anspruch auf Ersatzruhetag unberührt."
)


@dataclass(frozen=True)
class Segment:
    """One continuous planned block of a multi-day entry."""

    von: datetime
    bis: datetime


def hindernis(
    tag: date,
    *,
    arbeitstage: Sequence[str] = STANDARD_ARBEITSTAGE,
    feiertage: Mapping[date, str] = None,
    include_saturdays: bool = False,
    include_sundays: bool = False,
    include_holidays: bool = False,
) -> Optional[str]:
    """Why a day is not planned, or None when it may be planned."""
    feiertage = feiertage or {}
    kurz = WOCHENTAG_KURZEL[tag.weekday()]
    if tag in feiertage and not include_holidays:
        return HINDERNIS_FEIERTAG
    if kurz == "so":
        return None if include_sundays else HINDERNIS_SONNTAG
    if kurz == "sa":
        if include_saturdays or "sa" in arbeitstage:
            return None
        return HINDERNIS_SAMSTAG
    return None if kurz in arbeitstage else HINDERNIS_ARBEITSTAG


def erlaubte_tage(
    von: date,
    bis: date,
    *,
    arbeitstage: Sequence[str] = STANDARD_ARBEITSTAGE,
    feiertage: Mapping[date, str] = None,
    include_saturdays: bool = False,
    include_sundays: bool = False,
    include_holidays: bool = False,
) -> List[date]:
    """Calendar days of [von, bis] the planner may use (default: skip)."""
    if bis < von:
        return []
    tage: List[date] = []
    tag = von
    while tag <= bis:
        if hindernis(
            tag,
            arbeitstage=arbeitstage,
            feiertage=feiertage,
            include_saturdays=include_saturdays,
            include_sundays=include_sundays,
            include_holidays=include_holidays,
        ) is None:
            tage.append(tag)
        tag += timedelta(days=1)
    return tage


def tages_segmente(
    start: datetime,
    ende: datetime,
    tage: Iterable[date],
) -> List[Segment]:
    """Split a span into one block per allowed day, keeping the daily times.

    The first and last block are clipped to the requested start/end; an
    end time on or before the start time rolls into the next day.
    """
    lokaler_start = start.astimezone(LOKALE_ZEITZONE)
    lokales_ende = ende.astimezone(LOKALE_ZEITZONE)
    start_zeit = lokaler_start.time().replace(tzinfo=None)
    ende_zeit = lokales_ende.time().replace(tzinfo=None)
    ueber_nacht = ende_zeit <= start_zeit

    segmente: List[Segment] = []
    for tag in tage:
        von = datetime.combine(tag, start_zeit, tzinfo=LOKALE_ZEITZONE)
        bis = datetime.combine(tag, ende_zeit, tzinfo=LOKALE_ZEITZONE)
        if ueber_nacht:
            bis += timedelta(days=1)
        von = max(von, start)
        bis = min(bis, ende)
        if bis <= von:
            continue
        # consecutive allowed days stay one continuous block (the requested span)
        if segmente and segmente[-1].bis.date() == tag - timedelta(days=1):
            segmente[-1] = Segment(segmente[-1].von, bis)
        else:
            segmente.append(Segment(von, bis))
    return segmente


def arbzg_hinweise(
    *,
    include_sundays: bool,
    include_holidays: bool,
    verschoben: bool = False,
) -> List[str]:
    """Legal hints for work on Sundays/holidays and shifted holidays."""
    hinweise: List[str] = []
    if include_sundays or include_holidays:
        hinweise.append(ARBZG_ERSATZRUHETAG)
        hinweise.append(ESTG_ZUSCHLAG)
    if verschoben:
        hinweise.append(ARBZG_VERSCHOBEN)
    return hinweise


def zeit_am_tag(tag: date, zeit: time) -> datetime:
    return datetime.combine(tag, zeit, tzinfo=LOKALE_ZEITZONE)
