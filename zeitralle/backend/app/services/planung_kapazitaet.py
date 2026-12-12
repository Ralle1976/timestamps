"""
TimeStamps Backend - Kapazitaetsrechnung (MS 9, ohne DB)

Gross capacity per resource and day, minus blocked days, compared with the
planned hours. What-if factors scale one resource type linearly.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import FrozenSet, Iterator, Mapping, Optional, Sequence, Tuple

from app.services.planung_konflikt import lokale_tage

GRUEN = "gruen"
GELB = "gelb"
ROT = "rot"
GRAU = "grau"
GELB_AB = Decimal(85)
VOLLSTAENDIG = "vollstaendig"
UNVOLLSTAENDIG = "unvollstaendig"

STUNDEN = Decimal("0.01")
PROZENT = Decimal("0.1")
WOCHENTAG_KURZEL = ("mo", "di", "mi", "do", "fr", "sa", "so")


@dataclass(frozen=True)
class KapazitaetsRessource:
    typ: str
    # None = no data basis (no calendar, no target hours)
    tages_soll: Optional[Decimal]
    # effective working days (resource or tenant calendar)
    arbeitstage: Tuple[str, ...]
    gesperrt: FrozenSet[date]


@dataclass(frozen=True)
class KapazitaetTag:
    datum: date
    ist_arbeitstag: bool
    ist_feiertag: bool
    feiertag: Optional[str]
    brutto_stunden: Decimal
    abwesenheit_stunden: Decimal
    netto_stunden: Decimal
    geplant_stunden: Decimal
    auslastung_prozent: Optional[Decimal]
    ampel: str


@dataclass(frozen=True)
class KapazitaetSumme:
    brutto_stunden: Decimal
    abwesenheit_stunden: Decimal
    netto_stunden: Decimal
    geplant_stunden: Decimal
    auslastung_prozent: Optional[Decimal]
    ampel: str


@dataclass(frozen=True)
class Kapazitaet:
    von: date
    bis: date
    summe: KapazitaetSumme
    tage: Tuple[KapazitaetTag, ...]
    datenbasis: str
    hinweise: Tuple[str, ...]


def runden(wert: Decimal, stellen: Decimal = STUNDEN) -> Decimal:
    return wert.quantize(stellen, rounding=ROUND_HALF_UP)


def ampel(auslastung: Optional[Decimal], geplant: Decimal = Decimal(0)) -> str:
    """Green below 85 %, yellow up to 100 %, red above; grey without data."""
    if auslastung is None:
        return ROT if geplant > 0 else GRAU
    if auslastung > 100:
        return ROT
    if auslastung >= GELB_AB:
        return GELB
    return GRUEN


def verteilte_stunden(start, ende) -> Tuple[Tuple[date, Decimal], ...]:
    """An entry's hours split evenly over the local days it spans."""
    dauer = Decimal((ende - start).total_seconds()) / Decimal(3600)
    tage = lokale_tage(start, ende)
    anteil = dauer / Decimal(len(tage))
    return tuple((tag, anteil) for tag in tage)


def rechne_kapazitaet(
    von: date,
    bis: date,
    ressourcen: Sequence[KapazitaetsRessource],
    geplant: Mapping[date, Decimal],
    feiertage: Mapping[date, str],
    faktoren: Optional[Mapping[str, Decimal]] = None,
    hinweise: Sequence[str] = (),
) -> Kapazitaet:
    """Net capacity per day and the load of the planned hours.

    faktoren scales the gross capacity of a resource type (what-if: X
    employees instead of n); planned hours are never scaled.
    """
    if von > bis:
        raise ValueError("bis liegt vor von")
    faktoren = faktoren or {}
    tage = tuple(
        _rechne_tag(tag, ressourcen, geplant, feiertage, faktoren)
        for tag in _kalendertage(von, bis)
    )
    ohne_daten = sum(1 for r in ressourcen if r.tages_soll is None)

    brutto = sum((t.brutto_stunden for t in tage), Decimal(0))
    abwesenheit = sum((t.abwesenheit_stunden for t in tage), Decimal(0))
    netto = sum((t.netto_stunden for t in tage), Decimal(0))
    geplant_summe = sum((t.geplant_stunden for t in tage), Decimal(0))
    auslastung = runden(geplant_summe / netto * 100, PROZENT) if netto > 0 else None
    summe = KapazitaetSumme(
        brutto, abwesenheit, netto, geplant_summe, auslastung,
        ampel(auslastung, geplant_summe),
    )

    hinweis_liste = list(hinweise)
    if ohne_daten:
        hinweis_liste.append(
            f"{ohne_daten} Ressource(n) ohne Tages-Soll-Stunden – "
            "für sie wird keine Kapazität gerechnet"
        )
    if not ressourcen:
        hinweis_liste.append("Keine Ressourcen im gewählten Bereich")
    return Kapazitaet(
        von, bis, summe, tage,
        UNVOLLSTAENDIG if ohne_daten or not ressourcen else VOLLSTAENDIG,
        tuple(hinweis_liste),
    )


def _kalendertage(von: date, bis: date) -> Iterator[date]:
    tag = von
    while tag <= bis:
        yield tag
        tag = date.fromordinal(tag.toordinal() + 1)


def _rechne_tag(
    tag: date,
    ressourcen: Sequence[KapazitaetsRessource],
    geplant: Mapping[date, Decimal],
    feiertage: Mapping[date, str],
    faktoren: Mapping[str, Decimal],
) -> KapazitaetTag:
    feiertag = feiertage.get(tag)
    kurzel = WOCHENTAG_KURZEL[tag.weekday()]
    brutto = Decimal(0)
    abwesenheit = Decimal(0)
    ist_arbeitstag = False

    for r in ressourcen:
        if r.tages_soll is None or feiertag is not None or kurzel not in r.arbeitstage:
            continue
        ist_arbeitstag = True
        soll = runden(r.tages_soll * faktoren.get(r.typ, Decimal(1)))
        brutto += soll
        if tag in r.gesperrt:
            abwesenheit += soll

    netto = brutto - abwesenheit if brutto > abwesenheit else Decimal(0)
    geplant_tag = runden(geplant.get(tag, Decimal(0)))
    auslastung = runden(geplant_tag / netto * 100, PROZENT) if netto > 0 else None
    return KapazitaetTag(
        tag, ist_arbeitstag, feiertag is not None, feiertag,
        runden(brutto), runden(abwesenheit), runden(netto), geplant_tag,
        auslastung, ampel(auslastung, geplant_tag),
    )
