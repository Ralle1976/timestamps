"""
TimeStamps Backend - Konflikt-Wächter der Planung (MS 9, ohne DB)

Checks one planned entry against what is already known about its
resources. The DB service fills the RessourcePruefung records, this module
only decides. Absences are dates without any reason (Art. 9 GDPR): the
guard never learns whether someone is ill or on vacation.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Iterable, List, Mapping, Optional, Tuple
from uuid import UUID

from app.utils.schichtpaarung import LOKALE_ZEITZONE, lokales_datum

DOPPELT_GEBUCHT = "doppelt_gebucht"
SPERRZEIT = "sperrzeit"
ABWESENHEIT = "abwesenheit"
BEDIENER_FEHLT = "bediener_fehlt"
FREIER_TAG = "freier_tag"

BLOCKIERT = "blockiert"
WARNUNG = "warnung"

MITARBEITER = "mitarbeiter"
MASCHINE = "maschine"
# only people can operate a machine
BEDIENER_TYPEN = ("mitarbeiter", "extern")

SPERRZEIT_LABEL = {
    "wartung": "Wartung",
    "tuev_uvv": "TÜV/UVV-Prüfung",
    "abwesenheit": "Abwesenheit",
    "sonstiges": "Sperrzeit",
}
WOCHENTAG_KURZEL = ("mo", "di", "mi", "do", "fr", "sa", "so")
WOCHENTAG_NAME = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


@dataclass(frozen=True)
class Belegung:
    """Another entry that counts as planned and occupies the resource."""

    eintrag_id: UUID
    titel: str
    start: datetime
    ende: datetime


@dataclass(frozen=True)
class Sperrung:
    typ: str
    von: date
    bis: date
    bezeichnung: Optional[str] = None


@dataclass(frozen=True)
class Nachweis:
    qualifikation_id: UUID
    code: str
    gueltig_bis: Optional[date]


@dataclass(frozen=True)
class RessourcePruefung:
    ressource_id: UUID
    name: str
    typ: str
    # effective working days; None = unknown, so no working-day warning
    arbeitstage: Optional[Tuple[str, ...]] = None
    # (id, code) of the qualification a machine demands from its operator
    benoetigte_qualifikation: Optional[Tuple[UUID, str]] = None
    belegungen: Tuple[Belegung, ...] = ()
    sperrungen: Tuple[Sperrung, ...] = ()
    # (von, bis) of approved or displayed absences - dates only
    abwesenheiten: Tuple[Tuple[date, date], ...] = ()
    qualifikationen: Tuple[Nachweis, ...] = ()


@dataclass(frozen=True)
class Konflikt:
    typ: str
    grad: str
    meldung: str
    ressource_id: Optional[UUID] = None
    ressource_name: Optional[str] = None
    eintrag_id: Optional[UUID] = None
    titel: Optional[str] = None
    von: Optional[datetime] = None
    bis: Optional[datetime] = None
    datum: Optional[date] = None


def lokale_tage(start: datetime, ende: datetime) -> List[date]:
    """Calendar days an entry touches (local time, ende exclusive)."""
    erster = lokales_datum(start)
    letzter = lokales_datum(ende - timedelta(microseconds=1))
    return [erster + timedelta(days=i) for i in range((letzter - erster).days + 1)]


def _ueberlappt(von: date, bis: date, anderer_von: date, anderer_bis: date) -> bool:
    return von <= anderer_bis and bis >= anderer_von


def _lokal(ts: datetime) -> datetime:
    # the DB hands out UTC; the planner reads local time
    return ts.astimezone(LOKALE_ZEITZONE)


def pruefe_eintrag(
    start: datetime,
    ende: datetime,
    ressourcen: Iterable[RessourcePruefung],
    freie_tage: Optional[Mapping[date, str]] = None,
) -> List[Konflikt]:
    """All conflicts of an entry; blocking ones first.

    freie_tage maps holiday dates to their name. Working-day and holiday
    warnings never block - a planner may well schedule a Saturday shift.
    """
    freie_tage = freie_tage or {}
    tage = lokale_tage(start, ende)
    konflikte: List[Konflikt] = []

    for r in ressourcen:
        for b in r.belegungen:
            if b.start < ende and start < b.ende:
                konflikte.append(Konflikt(
                    DOPPELT_GEBUCHT, BLOCKIERT,
                    f"{r.name} ist bereits verplant: „{b.titel}“ von "
                    f"{_lokal(b.start):%d.%m.%Y %H:%M} bis {_lokal(b.ende):%d.%m.%Y %H:%M} Uhr",
                    r.ressource_id, r.name, b.eintrag_id, b.titel, b.start, b.ende,
                    lokales_datum(max(b.start, start)),
                ))
        for s in r.sperrungen:
            if _ueberlappt(tage[0], tage[-1], s.von, s.bis):
                label = SPERRZEIT_LABEL.get(s.typ, s.typ)
                zusatz = f" ({s.bezeichnung})" if s.bezeichnung else ""
                konflikte.append(Konflikt(
                    SPERRZEIT, BLOCKIERT,
                    f"{r.name}: {label} vom {s.von:%d.%m.%Y} bis {s.bis:%d.%m.%Y}{zusatz}",
                    r.ressource_id, r.name, None, None, None, None, max(s.von, tage[0]),
                ))
        if r.typ == MITARBEITER:
            for von, bis in r.abwesenheiten:
                if _ueberlappt(tage[0], tage[-1], von, bis):
                    konflikte.append(Konflikt(
                        ABWESENHEIT, BLOCKIERT,
                        f"{r.name} ist abwesend (genehmigt oder angezeigt) vom "
                        f"{von:%d.%m.%Y} bis {bis:%d.%m.%Y}",
                        r.ressource_id, r.name, None, None, None, None, max(von, tage[0]),
                    ))

    konflikte.extend(bediener_pruefen(ressourcen, tage[0]))

    for r in ressourcen:
        for tag in tage:
            if tag in freie_tage:
                konflikte.append(Konflikt(
                    FREIER_TAG, WARNUNG,
                    f"{r.name}: Feiertag am {tag:%d.%m.%Y} ({freie_tage[tag]})",
                    r.ressource_id, r.name, None, None, None, None, tag,
                ))
            elif r.arbeitstage is not None and WOCHENTAG_KURZEL[tag.weekday()] not in r.arbeitstage:
                konflikte.append(Konflikt(
                    FREIER_TAG, WARNUNG,
                    f"{r.name}: kein Arbeitstag am {tag:%d.%m.%Y} ({WOCHENTAG_NAME[tag.weekday()]})",
                    r.ressource_id, r.name, None, None, None, None, tag,
                ))

    konflikte.sort(key=lambda k: (k.grad != BLOCKIERT, k.datum or date.min))
    return konflikte


def bediener_pruefen(ressourcen: Iterable[RessourcePruefung], stichtag: date) -> List[Konflikt]:
    """A machine with a required qualification needs an assigned operator
    whose ticket is still valid on the first day of the entry. The board
    (Planungstafel) reuses the rule through planungstafel_bedienpflicht."""
    pruefungen = list(ressourcen)
    bediener = [r for r in pruefungen if r.typ in BEDIENER_TYPEN]
    konflikte: List[Konflikt] = []
    for r in pruefungen:
        if r.typ != MASCHINE or r.benoetigte_qualifikation is None:
            continue
        qual_id, code = r.benoetigte_qualifikation
        befugt = any(
            n.qualifikation_id == qual_id and (n.gueltig_bis is None or n.gueltig_bis >= stichtag)
            for b in bediener
            for n in b.qualifikationen
        )
        if not befugt:
            konflikte.append(Konflikt(
                BEDIENER_FEHLT, BLOCKIERT,
                f"Kein qualifizierter Bediener für {r.name} am {stichtag:%d.%m.%Y} "
                f"(erforderlich: {code})",
                r.ressource_id, r.name, None, None, None, None, stichtag,
            ))
    return konflikte


def blockiert(konflikte: Iterable[Konflikt]) -> bool:
    return any(k.grad == BLOCKIERT for k in konflikte)


def konflikt_meldung(konflikte: Iterable[Konflikt]) -> str:
    """Short German headline for the 409 answer."""
    liste = list(konflikte)
    n_block = sum(1 for k in liste if k.grad == BLOCKIERT)
    n_warn = len(liste) - n_block
    return f"{n_block} blockierende Konflikte, {n_warn} Warnungen"
