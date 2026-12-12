"""
TimeStamps Backend - Zeit-Auswertung (reine Zeitmathematik)

Pure Helfer fuer die Auswertung eines arbeitstag-Aggregats:
Schichtfenster, Ueberlappung mit Nacht-/Sonntags-/Feiertagsfenstern und
Pausenabzug. Keine DB, keine Uhr, keine Seiteneffekte — dadurch ohne
Postgres testbar und von Analytics UND DATEV-Export gemeinsam nutzbar.

Alle Ueberlappungen werden in UTC gerechnet: bei gleicher tzinfo waere die
Differenz Wandzeit und wuerde an Sommerzeit-Wechseln eine Stunde falsch
zaehlen (siehe tests/unit/test_arbzg_nachtfenster.py).
"""
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Callable, Iterable, List, Sequence, Set, Tuple
from zoneinfo import ZoneInfo

LOKALE_ZEITZONE = ZoneInfo("Europe/Berlin")

# Nachtzeit gemaess §2 Abs. 3 ArbZG: 23:00 bis 06:00 Uhr Ortszeit
NACHT_BEGINN = time(23, 0)
NACHT_ENDE = time(6, 0)

Schicht = Tuple[datetime, datetime]
Fenster = Tuple[datetime, datetime]


def _bewusst(dt: datetime) -> datetime:
    """Naive Zeitstempel als UTC behandeln (die DB liefert aware-Werte)."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _sekunden(start: datetime, ende: datetime) -> int:
    """Absolute Sekunden zwischen zwei Zeitpunkten (UTC, DST-sicher)."""
    delta = ende.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    return max(int(delta.total_seconds()), 0)


def tagesfenster(tag: date) -> Fenster:
    """Lokales Kalenderfenster [00:00, 24:00) eines Tages."""
    start = datetime.combine(tag, time(0, 0), tzinfo=LOKALE_ZEITZONE)
    ende = datetime.combine(tag + timedelta(days=1), time(0, 0), tzinfo=LOKALE_ZEITZONE)
    return start, ende


def nachtfenster(tag: date) -> Fenster:
    """Nachtfenster 23:00 des Tages bis 06:00 des Folgetags."""
    start = datetime.combine(tag, NACHT_BEGINN, tzinfo=LOKALE_ZEITZONE)
    ende = datetime.combine(tag + timedelta(days=1), NACHT_ENDE, tzinfo=LOKALE_ZEITZONE)
    return start, ende


def _durchlaufe_tage(start: datetime, ende: datetime) -> Iterable[date]:
    """Alle lokalen Kalendertage, die eine Schicht beruehren kann.

    Beginnt am Vortag: ein Nachtfenster startet am Vortag um 23:00, eine
    Schicht ab 02:00 liegt im Fenster des Vortags.
    """
    tag = start.astimezone(LOKALE_ZEITZONE).date() - timedelta(days=1)
    letzter = ende.astimezone(LOKALE_ZEITZONE).date()
    while tag <= letzter:
        yield tag
        tag += timedelta(days=1)


def _anteil_in_fenstern(start: datetime, ende: datetime, fenster: Sequence[Fenster]) -> int:
    """Ueberlappungssekunden von [start, ende] mit einer Fensterliste."""
    gesamt = 0
    for fenster_start, fenster_ende in fenster:
        von = max(start, fenster_start)
        bis = min(ende, fenster_ende)
        if bis > von:
            gesamt += _sekunden(von, bis)
    return gesamt


def _fenster_nach_tag(
    start: datetime, ende: datetime, passt: Callable[[date], bool]
) -> List[Fenster]:
    """Tagesfenster aller beruehrten Kalendertage, fuer die passt() gilt."""
    return [tagesfenster(tag) for tag in _durchlaufe_tage(start, ende) if passt(tag)]


def nacht_anteil_sek(start: datetime, ende: datetime) -> int:
    """Ueberlappung einer Schicht mit der Nachtzeit (23:00-06:00 Ortszeit)."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start:
        return 0
    fenster = [nachtfenster(tag) for tag in _durchlaufe_tage(start, ende)]
    return _anteil_in_fenstern(start, ende, fenster)


def sonntag_anteil_sek(start: datetime, ende: datetime) -> int:
    """Ueberlappung einer Schicht mit lokalen Sonntagen (00:00-24:00)."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start:
        return 0
    fenster = _fenster_nach_tag(start, ende, lambda tag: tag.weekday() == 6)
    return _anteil_in_fenstern(start, ende, fenster)


def feiertag_anteil_sek(start: datetime, ende: datetime, feiertage: Set[date]) -> int:
    """Ueberlappung einer Schicht mit den Feiertagen des Mandanten."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start or not feiertage:
        return 0
    fenster = _fenster_nach_tag(start, ende, lambda tag: tag in feiertage)
    return _anteil_in_fenstern(start, ende, fenster)


def kategorie_anteil_sek(
    schichten: Sequence[Schicht],
    pausen: Sequence[Fenster],
    fenster_fn: Callable[[datetime, datetime], Sequence[Fenster]],
) -> int:
    """Netto-Anteil einer Kategorie ueber alle Schichten.

    Brutto-Ueberlappung mit den Kategorie-Fenstern minus der Pausen, die in
    dieselben Fenster fallen. So zaehlt eine Pause weder als Arbeits- noch
    als Zuschlagszeit; pro Schicht wird bei 0 geklemmt.
    """
    gesamt = 0
    for schicht_start, schicht_ende in schichten:
        if schicht_ende <= schicht_start:
            continue
        fenster = fenster_fn(schicht_start, schicht_ende)
        if not fenster:
            continue
        brutto = _anteil_in_fenstern(schicht_start, schicht_ende, fenster)
        pausen_anteil = 0
        for pausen_start, pausen_ende in pausen:
            von = max(pausen_start, schicht_start)
            bis = min(pausen_ende, schicht_ende)
            if bis > von:
                pausen_anteil += _anteil_in_fenstern(von, bis, fenster)
        gesamt += max(brutto - pausen_anteil, 0)
    return gesamt


def nacht_netto_sek(schichten: Sequence[Schicht], pausen: Sequence[Fenster]) -> int:
    return kategorie_anteil_sek(
        schichten, pausen, lambda s, e: [nachtfenster(t) for t in _durchlaufe_tage(s, e)]
    )


def sonntag_netto_sek(schichten: Sequence[Schicht], pausen: Sequence[Fenster]) -> int:
    return kategorie_anteil_sek(
        schichten,
        pausen,
        lambda s, e: _fenster_nach_tag(s, e, lambda tag: tag.weekday() == 6),
    )


def feiertag_netto_sek(
    schichten: Sequence[Schicht], pausen: Sequence[Fenster], feiertage: Set[date]
) -> int:
    if not feiertage:
        return 0
    return kategorie_anteil_sek(
        schichten,
        pausen,
        lambda s, e: _fenster_nach_tag(s, e, lambda tag: tag in feiertage),
    )


def schichten_einer_zeile(zeile: Any) -> List[Schicht]:
    """Abgeschlossene Schichtfenster einer arbeitstag-Zeile (erste + weitere)."""
    schichten: List[Schicht] = []
    start = getattr(zeile, "schicht_start", None)
    ende = getattr(zeile, "schicht_ende", None)
    if start is not None and ende is not None:
        schichten.append((_bewusst(start), _bewusst(ende)))
    for eintrag in getattr(zeile, "weitere_schichten", None) or []:
        if eintrag.get("start") and eintrag.get("ende"):
            schichten.append(
                (
                    _bewusst(datetime.fromisoformat(eintrag["start"])),
                    _bewusst(datetime.fromisoformat(eintrag["ende"])),
                )
            )
    return schichten


def pausen_einer_zeile(zeile: Any) -> List[Fenster]:
    """Pausen-Union einer arbeitstag-Zeile als Zeitfenster."""
    pausen: List[Fenster] = []
    for eintrag in getattr(zeile, "pausen", None) or []:
        if eintrag.get("start") and eintrag.get("ende"):
            pausen.append(
                (
                    _bewusst(datetime.fromisoformat(eintrag["start"])),
                    _bewusst(datetime.fromisoformat(eintrag["ende"])),
                )
            )
    return pausen


def sekunden_zu_stunden(sekunden: int):
    """Sekunden -> Stunden mit 2 Dezimalstellen (kaufmaennisch)."""
    from decimal import ROUND_HALF_UP, Decimal

    return (Decimal(sekunden) / Decimal(3600)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
