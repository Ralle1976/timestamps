"""
TimeStamps Backend - Pausenautomatik Planung (MS 13)

Pure planning of the statutory break (ArbZG §4) for one closed shift: where a
missing break has to be documented so that the record matches the law, split
into blocks of at least 15 minutes. No database, no FastAPI.

The automation documents the break it would have given - it does not replace
the employer actually granting it (that warning belongs in the help, not in
the code).
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional, Sequence, Tuple

SEK_PRO_MINUTE = 60
SECHS_STUNDEN = 6 * 3600
NEUN_STUNDEN = 9 * 3600
MIN_BLOCK = 15 * SEK_PRO_MINUTE
MAX_BLOCK = 45 * SEK_PRO_MINUTE

PLATZIERUNG_MITTE = "mitte"
PLATZIERUNG_FEST = "fest"


@dataclass(frozen=True)
class Pause:
    start: datetime
    ende: datetime

    @property
    def sekunden(self) -> int:
        return int((self.ende - self.start).total_seconds())


@dataclass(frozen=True)
class PausePlan:
    pausen: List[Pause]
    nach_sechs_stunden: bool
    uebersprungen_grund: Optional[str] = None


def _sek(spanne: Tuple[datetime, datetime]) -> int:
    return int((spanne[1] - spanne[0]).total_seconds())


def pflichtpause_sek(netto_sek: int) -> int:
    """ArbZG §4: more than 9 hours -> 45 minutes, more than 6 -> 30, else none."""
    if netto_sek > NEUN_STUNDEN:
        return 45 * SEK_PRO_MINUTE
    if netto_sek > SECHS_STUNDEN:
        return 30 * SEK_PRO_MINUTE
    return 0


def pause_fenster(
    schicht_start: datetime, schicht_ende: datetime, pausen: Sequence[Pause]
) -> List[Tuple[datetime, datetime]]:
    """Recorded pauses clipped to the shift and merged, chronological."""
    innen = sorted(
        (max(pause.start, schicht_start), min(pause.ende, schicht_ende))
        for pause in pausen
    )
    verschmolzen: List[Tuple[datetime, datetime]] = []
    for start, ende in innen:
        if ende <= start:
            continue
        if verschmolzen and start <= verschmolzen[-1][1]:
            verschmolzen[-1] = (verschmolzen[-1][0], max(verschmolzen[-1][1], ende))
        else:
            verschmolzen.append((start, ende))
    return verschmolzen


def freie_spannen(
    schicht_start: datetime, schicht_ende: datetime, pausen: Sequence[Pause]
) -> List[Tuple[datetime, datetime]]:
    """The shift without its pauses, longest span first."""
    spannen: List[Tuple[datetime, datetime]] = []
    cursor = schicht_start
    for start, ende in pause_fenster(schicht_start, schicht_ende, pausen):
        if start > cursor:
            spannen.append((cursor, start))
        cursor = max(cursor, ende)
    if cursor < schicht_ende:
        spannen.append((cursor, schicht_ende))
    return sorted(spannen, key=_sek, reverse=True)


def unbezahlte_pause_sek(
    schicht_start: datetime, schicht_ende: datetime, pausen: Sequence[Pause]
) -> int:
    """All recorded pause seconds inside the shift (reduces gross to net)."""
    return sum(_sek(fenster) for fenster in pause_fenster(schicht_start, schicht_ende, pausen))


def anrechenbare_pause_sek(
    schicht_start: datetime, schicht_ende: datetime, pausen: Sequence[Pause]
) -> int:
    """ArbZG §4 Satz 2 qualifying break seconds: ONLY blocks >= 15 minutes."""
    return sum(
        _sek(fenster)
        for fenster in pause_fenster(schicht_start, schicht_ende, pausen)
        if _sek(fenster) >= MIN_BLOCK
    )


def erfasste_pause_sek(
    schicht_start: datetime, schicht_ende: datetime, pausen: Sequence[Pause]
) -> int:
    """Qualifying ArbZG break seconds (>= 15 min per block; <15m yields 0s credit)."""
    return anrechenbare_pause_sek(schicht_start, schicht_ende, pausen)


def teile_bloecke(fehlbedarf_sek: int) -> List[int]:
    """Split the missing break into blocks of 15 to 45 minutes (seconds).

    Fewer than 15 minutes cannot be documented as a break at all, so the
    result is empty then (the caller reports it as skipped).
    """
    if fehlbedarf_sek < MIN_BLOCK:
        return []
    anzahl = max(1, -(-fehlbedarf_sek // MAX_BLOCK))
    basis, rest = divmod(fehlbedarf_sek, anzahl)
    return [basis + (1 if index < rest else 0) for index in range(anzahl)]


def _netto_vor(
    zeitpunkt: datetime,
    schicht_start: datetime,
    pausen: Sequence[Pause],
) -> int:
    """Worked seconds from the shift start to a moment (pauses before it excluded)."""
    vorher = [
        fenster for fenster in pause_fenster(schicht_start, zeitpunkt, pausen)
    ]
    return int((zeitpunkt - schicht_start).total_seconds()) - sum(_sek(f) for f in vorher)


def _start_mitte(spanne: Tuple[datetime, datetime], block: int) -> datetime:
    return spanne[0] + (spanne[1] - spanne[0]) / 2 - timedelta(seconds=block / 2)


def _verteile(
    spannen: Sequence[Tuple[datetime, datetime]],
    bloecke: Sequence[int],
    *,
    schicht_start: datetime,
    pausen: Sequence[Pause],
    platzierung: str,
    feste_uhrzeit: Optional[datetime],
) -> Tuple[List[Pause], Optional[str]]:
    """Places the blocks in the free spans, longest span first: the first block
    follows the placement rule, the following ones attach to it."""
    verbleibend = list(bloecke)
    ergebnis: List[Pause] = []
    for spanne in spannen:
        if not verbleibend:
            break
        if _sek(spanne) < MIN_BLOCK:
            continue
        start = _start_mitte(spanne, verbleibend[0])
        if not ergebnis and platzierung == PLATZIERUNG_FEST and feste_uhrzeit is not None:
            if spanne[0] <= feste_uhrzeit <= spanne[1] - timedelta(seconds=verbleibend[0]):
                start = feste_uhrzeit
        if not ergebnis:
            start = _vor_der_grenze(start, spanne, verbleibend[0], schicht_start, pausen)
        while verbleibend:
            block = verbleibend[0]
            ende = start + timedelta(seconds=block)
            if ende > spanne[1]:
                break
            ergebnis.append(Pause(start=start, ende=ende))
            verbleibend.pop(0)
            start = ende
    if not verbleibend:
        return ergebnis, None
    if not ergebnis:
        return [], "Keine pausenfreie Spanne groß genug für einen Block ab 15 Minuten."
    return ergebnis, "Ein Teil der Pause passt nicht mehr in die pausenfreien Spannen."


def _vor_der_grenze(
    start: datetime,
    spanne: Tuple[datetime, datetime],
    block: int,
    schicht_start: datetime,
    pausen: Sequence[Pause],
) -> datetime:
    """Prefer a block that ends before six hours of work are reached."""
    ueber = _netto_vor(start + timedelta(seconds=block), schicht_start, pausen) - SECHS_STUNDEN
    if ueber <= 0:
        return start
    kandidat = max(spanne[0], start - timedelta(seconds=ueber))
    return kandidat if kandidat + timedelta(seconds=block) <= spanne[1] else start


def plane_pausen(
    *,
    schicht_start: datetime,
    schicht_ende: datetime,
    vorhandene_pausen: Sequence[Pause],
    soll_pause_sek: int,
    platzierung: str = PLATZIERUNG_MITTE,
    feste_uhrzeit: Optional[datetime] = None,
    netto_sek: Optional[int] = None,
) -> PausePlan:
    """Plan for one closed shift.

    soll_pause_sek is the break the tenant wants documented (the maximum of the
    statutory minimum and its own setting); netto_sek defaults to the shift
    minus its recorded pauses.
    """
    if schicht_ende <= schicht_start:
        return PausePlan([], False, "Die Schicht ist nicht geschlossen.")
    unbezahlt = unbezahlte_pause_sek(schicht_start, schicht_ende, vorhandene_pausen)
    erfasste = erfasste_pause_sek(schicht_start, schicht_ende, vorhandene_pausen)
    netto = netto_sek if netto_sek is not None else int(
        (schicht_ende - schicht_start).total_seconds()
    ) - unbezahlt
    # ArbZG §4 starts above six hours of work - below that nothing is owed,
    # and documenting a break there would invent one.
    if netto <= SECHS_STUNDEN:
        return PausePlan([], False, None)
    soll = max(pflichtpause_sek(netto), soll_pause_sek)
    fehlbedarf = soll - erfasste
    if soll <= 0 or fehlbedarf <= 0:
        return PausePlan([], False, None)
    bloecke = teile_bloecke(fehlbedarf)
    if not bloecke:
        return PausePlan(
            [], False,
            "Es fehlen weniger als 15 Minuten - das ist kein dokumentierbarer Pausenblock.",
        )
    pausen, grund = _verteile(
        freie_spannen(schicht_start, schicht_ende, vorhandene_pausen),
        bloecke,
        schicht_start=schicht_start,
        pausen=vorhandene_pausen,
        platzierung=platzierung,
        feste_uhrzeit=feste_uhrzeit,
    )
    nach_sechs = any(
        _netto_vor(pause.start, schicht_start, vorhandene_pausen) >= SECHS_STUNDEN
        for pause in pausen
    )
    return PausePlan(pausen, nach_sechs, grund)
