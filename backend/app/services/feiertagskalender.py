"""
TimeStamps Backend - Feiertagskalender-Engine (MS 12)

Pure Feiertagsberechnung für die DACH-Region ohne DB-Zugriff und ohne
externe Abhängigkeiten: alle 16 deutschen Bundesländer plus Österreich
(vollständig, 13 gesetzliche Feiertage) und Schweiz (Näherung: die
bundesweit verbreiteten Feiertage; Kantons-Feiertage pflegt der Mandant
manuell nach — 26 Kantone sind keine wertbare Built-in-Liste).

Halbe Feiertage (halber_tag=True) zählen 0.5 in der Arbeitstage-Rechnung
der Urlaubskonto-Engine. Konvention: 24.12. und 31.12. gelten in allen
DE-Regionen als halbe Feiertage (betriebsübliche Praxis, in Sachsen
gesetzlich als halber Feiertag). AT/CH bekommen sie NICHT automatisch.

Region-Codes: "de-<bundesland-kürzel>" (z.B. "de-by"), "at", "ch".
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Iterable, Optional


@dataclass(frozen=True)
class FeiertagInfo:
    datum: date
    bezeichnung: str
    halber_tag: bool = False


def _easter(jahr: int) -> date:
    """Ostersonntag (Meeus/Jones/Butcher, gregorianisch, 1583+)."""
    a = jahr % 19
    b, c = divmod(jahr, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    monat = (h + ell - 7 * m + 114) // 31
    tag = ((h + ell - 7 * m + 114) % 31) + 1
    return date(jahr, monat, tag)


# Bundesweite DE-Feiertage als (monat, tag, bezeichnung); bewegliche
# Feiertage kommen zusätzlich aus den Oster-Offsets.
_DE_FEST = (
    (1, 1, "Neujahr"),
    (5, 1, "Tag der Arbeit"),
    (10, 3, "Tag der Deutschen Einheit"),
    (12, 25, "1. Weihnachtstag"),
    (12, 26, "2. Weihnachtstag"),
)
# (offset_zu_Ostersonntag, bezeichnung) — bundesweit
_DE_OSTER_BUNDESWEIT = (
    (-2, "Karfreitag"),
    (1, "Ostermontag"),
    (39, "Christi Himmelfahrt"),
    (50, "Pfingstmontag"),
)

_HALBE = (
    (12, 24, "Heiligabend"),
    (12, 31, "Silvester"),
)

# Regionale Zusatz-Feiertage je Bundesland-Kürzel
_DE_FEST_REGIONAL = {
    "de-bw": ((1, 6, "Heilige Drei Könige"), (11, 1, "Allerheiligen")),
    "de-by": ((1, 6, "Heilige Drei Könige"), (11, 1, "Allerheiligen")),
    "de-be": ((3, 8, "Internationaler Frauentag"),),
    "de-bb": ((10, 31, "Reformationstag"),),
    "de-hb": ((10, 31, "Reformationstag"),),
    "de-hh": ((10, 31, "Reformationstag"),),
    "de-he": (),
    "de-mv": ((10, 31, "Reformationstag"),),
    "de-ni": ((10, 31, "Reformationstag"),),
    "de-nw": ((11, 1, "Allerheiligen"),),
    "de-rp": ((11, 1, "Allerheiligen"),),
    "de-sl": ((8, 15, "Mariä Himmelfahrt"), (11, 1, "Allerheiligen")),
    "de-sn": ((10, 31, "Reformationstag"),),
    "de-st": ((10, 31, "Reformationstag"),),
    "de-sh": ((10, 31, "Reformationstag"),),
    "de-th": ((9, 20, "Weltkindertag"), (10, 31, "Reformationstag")),
}
_DE_OSTER_REGIONAL = {
    "de-bw": ((60, "Fronleichnam"),),
    "de-by": ((60, "Fronleichnam"),),
    "de-he": ((60, "Fronleichnam"),),
    "de-nw": ((60, "Fronleichnam"),),
    "de-rp": ((60, "Fronleichnam"),),
    "de-sl": ((60, "Fronleichnam"),),
}

# Buß- und Bettag: nur Sachsen, letzter Mittwoch vor dem 23.11.
_BUSS_UND_BETTAG = "de-sn"

_AT_FEST = (
    (1, 1, "Neujahr"),
    (1, 6, "Heilige Drei Könige"),
    (5, 1, "Staatsfeiertag"),
    (8, 15, "Mariä Himmelfahrt"),
    (10, 26, "Nationalfeiertag"),
    (11, 1, "Allerheiligen"),
    (12, 8, "Mariä Empfängnis"),
    (12, 25, "Christtag"),
    (12, 26, "Stefanitag"),
)
_AT_OSTER = (
    (1, "Ostermontag"),
    (39, "Christi Himmelfahrt"),
    (50, "Pfingstmontag"),
    (60, "Fronleichnam"),
)

# Schweiz: Näherung — bundesweit verbreitete Feiertage. Kantonal
# zusätzliche Tage (Berchtoldstag, Kantonsspezifika) pflegt der Mandant.
_CH_FEST = (
    (1, 1, "Neujahr"),
    (8, 1, "Nationalfeiertag"),
    (12, 25, "Weihnachten"),
    (12, 26, "Stephanstag"),
)
_CH_OSTER = (
    (-2, "Karfreitag"),
    (1, "Ostermontag"),
    (39, "Auffahrt"),
    (50, "Pfingstmontag"),
)

_BUNDESLAENDER = {
    "de-bw": "Baden-Württemberg",
    "de-by": "Bayern",
    "de-be": "Berlin",
    "de-bb": "Brandenburg",
    "de-hb": "Bremen",
    "de-hh": "Hamburg",
    "de-he": "Hessen",
    "de-mv": "Mecklenburg-Vorpommern",
    "de-ni": "Niedersachsen",
    "de-nw": "Nordrhein-Westfalen",
    "de-rp": "Rheinland-Pfalz",
    "de-sl": "Saarland",
    "de-sn": "Sachsen",
    "de-st": "Sachsen-Anhalt",
    "de-sh": "Schleswig-Holstein",
    "de-th": "Thüringen",
    "at": "Österreich",
    "ch": "Schweiz (bundesweit verbreitete Feiertage)",
}


def region_gueltig(region: str) -> bool:
    return region in _BUNDESLAENDER


def regionen() -> dict[str, str]:
    """Region-Codes mit Labels (für die API-Auswahl im Frontend)."""
    return dict(_BUNDESLAENDER)


def feiertage_bundesweit(jahr: int) -> list[FeiertagInfo]:
    """Alle 9 bundeseinheitlichen DE-Feiertage plus 24.12./31.12. (halber Tag)."""
    result: dict[date, FeiertagInfo] = {}
    for m, t, name in _DE_FEST:
        d = date(jahr, m, t)
        result[d] = FeiertagInfo(d, name, False)
    ostern = _easter(jahr)
    for off, name in _DE_OSTER_BUNDESWEIT:
        d = ostern + timedelta(days=off)
        result[d] = FeiertagInfo(d, name, False)
    for m, t, name in _HALBE:
        d = date(jahr, m, t)
        result[d] = FeiertagInfo(d, name, True)
    return [result[d] for d in sorted(result)]


def bundesweite_feiertage_de(jahr: int) -> set[date]:
    """Nur die 9 bundeseinheitlichen gesetzlichen Voll-Feiertage (ohne 24.12./31.12.)."""
    return {
        f.datum
        for f in feiertage_bundesweit(jahr)
        if not f.halber_tag
    }


def feiertage_fuer_jahr(
    region: str,
    jahr: int,
    *,
    augsburg_friedensfest: bool = False,
) -> list[FeiertagInfo]:
    """Alle Feiertage der Region im Jahr, aufsteigend nach Datum."""
    if not region_gueltig(region):
        raise ValueError(f"Unbekannte Region: {region!r}")
    result: dict[date, FeiertagInfo] = {}

    def add(d: date, name: str, halber: bool = False) -> None:
        result[d] = FeiertagInfo(d, name, halber)

    if region.startswith("de-"):
        for m, t, name in _DE_FEST:
            add(date(jahr, m, t), name)
        ostern = _easter(jahr)
        for off, name in _DE_OSTER_BUNDESWEIT:
            add(ostern + timedelta(days=off), name)
        for m, t, name in _DE_FEST_REGIONAL.get(region, ()):
            add(date(jahr, m, t), name)
        if region == "de-mv" and jahr >= 2023:
            add(date(jahr, 3, 8), "Internationaler Frauentag")
        if region == "de-by" and augsburg_friedensfest:
            add(date(jahr, 8, 8), "Augsburger Friedensfest")
        for off, name in _DE_OSTER_REGIONAL.get(region, ()):
            add(ostern + timedelta(days=off), name)
        if region == _BUSS_UND_BETTAG:
            # letzter Mittwoch strikt vor dem 23.11. (Mittwoch = weekday 2)
            d22 = date(jahr, 11, 22)
            add(d22 - timedelta(days=(d22.weekday() - 2) % 7), "Buß- und Bettag")
        # Betriebsübliche halbe Feiertage (SN: gesetzlich halber Feiertag)
        for m, t, name in _HALBE:
            add(date(jahr, m, t), name, halber=True)
    elif region == "at":
        for m, t, name in _AT_FEST:
            add(date(jahr, m, t), name)
        ostern = _easter(jahr)
        for off, name in _AT_OSTER:
            add(ostern + timedelta(days=off), name)
    else:  # "ch"
        for m, t, name in _CH_FEST:
            add(date(jahr, m, t), name)
        ostern = _easter(jahr)
        for off, name in _CH_OSTER:
            add(ostern + timedelta(days=off), name)

    return [result[d] for d in sorted(result)]


def feiertage_fuer_zeitraum(
    region: str,
    von: date,
    bis: date,
    *,
    augsburg_friedensfest: bool = False,
) -> list[FeiertagInfo]:
    """Alle Feiertage der Region im inklusiven Datumsbereich (jahresuebergreifend)."""
    if von > bis:
        return []
    alle: list[FeiertagInfo] = []
    for jahr in range(von.year, bis.year + 1):
        for f in feiertage_fuer_jahr(
            region, jahr, augsburg_friedensfest=augsburg_friedensfest
        ):
            if von <= f.datum <= bis:
                alle.append(f)
    return alle


def arbeitstage_fuer_zeitraum(
    von: date,
    bis: date,
    arbeitstage_woche: frozenset[int] | None,
    feiertage: list[FeiertagInfo] | None = None,
    betriebsferien: list[tuple[date, date]] | None = None,
) -> Decimal:
    """Arbeitstage im inklusiven Zeitraum als Decimal (x.0 oder x.5).

    Zählt die Kalendertage, deren Wochentag in `arbeitstage_woche` liegt
    (Python weekday()-Indizes; None = alle Tage zählen), zieht Feiertage
    ab (voll = Tag gestrichen, halb = 0.5 Rest) und Betriebsferien-Tage
    (Tag gestrichen, nur wenn der Tag sonst zählen würde).
    """
    if von > bis:
        return Decimal("0")
    feiertage_map = {f.datum: f for f in (feiertage or [])}
    ferien = list(betriebsferien or [])
    gesamt = Decimal("0")
    for offset in range((bis - von).days + 1):
        tag = von + timedelta(days=offset)
        wochen_tag_ok = arbeitstage_woche is None or tag.weekday() in arbeitstage_woche
        if wochen_tag_ok:
            f = feiertage_map.get(tag)
            if f is None:
                wert = Decimal("1")
            elif f.halber_tag:
                wert = Decimal("0.5")
            else:
                wert = Decimal("0")
            if wert > 0:
                for fvon, fbis in ferien:
                    if fvon <= tag <= fbis:
                        wert = Decimal("0")
                        break
            gesamt += wert
    return gesamt


def _normalisiere_region(bundesland: str) -> str:
    code = bundesland.strip().lower()
    if len(code) == 2 and code not in ("at", "ch") and not code.startswith("de-"):
        return f"de-{code}"
    return code


def feiertage_bundesland(jahr: int, bundesland: str) -> dict[date, str]:
    """Gesetzliche Voll-Feiertage eines Bundeslands/DACH-Codes als {Datum: Name}."""
    region = _normalisiere_region(bundesland)
    return {
        f.datum: f.bezeichnung
        for f in feiertage_fuer_jahr(region, jahr)
        if not f.halber_tag
    }


def ist_feiertag(datum: date, bundesland: Optional[str]) -> Optional[str]:
    """Feiertagsname fuer ein Datum oder None, falls kein gesetzlicher Feiertag."""
    if not bundesland:
        return None
    return feiertage_bundesland(datum.year, bundesland).get(datum)


def ist_halber_feiertag(datum: date) -> Optional[str]:
    """Betriebsuebliche halbe Feiertage (24.12. Heiligabend, 31.12. Silvester)."""
    for monat, tag, name in _HALBE:
        if (datum.month, datum.day) == (monat, tag):
            return name
    return None


def _als_datum(wert: object) -> Optional[date]:
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    if isinstance(wert, str) and wert:
        try:
            return date.fromisoformat(wert[:10])
        except ValueError:
            return None
    return None


def ist_betriebsferien(zeitraeume: Optional[Iterable[dict]], datum: date) -> bool:
    """True wenn datum inklusiv in einem konfigurierten Betriebsferien-Zeitraum liegt."""
    for eintrag in zeitraeume or ():
        if not isinstance(eintrag, dict):
            continue
        von = _als_datum(eintrag.get("von"))
        bis = _als_datum(eintrag.get("bis"))
        if von is not None and bis is not None and von <= datum <= bis:
            return True
    return False
