"""
TimeStamps Backend - Urlaubskonto-Engine (MS 12)

Pure Rechenlogik des Jahres-Urlaubskontos, ohne Datenbank: anteiliger
Anspruch bei Ein-/Austritt (1/12 je voller Beschäftigungsmonat,
§3-BUrlG-Logik), Verfallsdatum (§7 BUrlG, Standard 31.03.) und
Urlaubstage eines Zeitraums (Arbeitstage ohne Wochenenden/Feiertage/
Betriebsferien). Der tenant-eigene Kalenderkontext und der Konto-Stand
liegen in app.services.urlaubskonto_service.
"""
import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence, Tuple

from app.models.arbeitszeitkalender import WOCHENTAGE
from app.services.feiertagskalender import arbeitstage_fuer_zeitraum


def anteiliger_anspruch_wochenmodell(
    jahresanspruch: Decimal,
    arbeitstage_pro_woche: int,
    referenz_arbeitstage_pro_woche: int = 5,
) -> Decimal:
    """Rechnet einen Jahresurlaubsanspruch (Standard 5-Tage-Woche) auf Teil-/Vollzeit-Wochentage um."""
    if arbeitstage_pro_woche <= 0 or referenz_arbeitstage_pro_woche <= 0:
        return Decimal("0.0")
    skaliert = (
        Decimal(jahresanspruch)
        * Decimal(arbeitstage_pro_woche)
        / Decimal(referenz_arbeitstage_pro_woche)
    )
    return skaliert.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def anteiliger_anspruch(
    jahresanspruch: Decimal,
    jahr: int,
    eintrittsdatum: Optional[date] = None,
    austrittsdatum: Optional[date] = None,
    *,
    wochenarbeitstage: Optional[int] = None,
    referenz_wochenarbeitstage: int = 5,
) -> Decimal:
    """Anteiliger Jahresanspruch: 1/12 je voller Beschäftigungsmonat im
    Kalenderjahr (§3 BUrlG-Logik). Ein Monat zählt, wenn der ganze
    Kalendermonat im Beschäftigungszeitraum liegt — kaufmännisch gerundet
    auf eine Dezimalstelle. Optional Umrechnung auf Teilzeit/4-/6-Tage-Woche."""
    basis = (
        anteiliger_anspruch_wochenmodell(
            jahresanspruch, wochenarbeitstage, referenz_wochenarbeitstage
        )
        if wochenarbeitstage is not None
        else Decimal(jahresanspruch)
    )
    jahres_anfang, jahres_ende = date(jahr, 1, 1), date(jahr, 12, 31)
    start = max(eintrittsdatum, jahres_anfang) if eintrittsdatum else jahres_anfang
    ende = min(austrittsdatum, jahres_ende) if austrittsdatum else jahres_ende
    if start > ende:
        return Decimal("0.0")
    monate = 0
    for m in range(1, 13):
        monats_anfang = date(jahr, m, 1)
        monats_ende = date(jahr, m, calendar.monthrange(jahr, m)[1])
        if start <= monats_anfang and ende >= monats_ende:
            monate += 1
    anteilig = basis * Decimal(monate) / Decimal(12)
    return anteilig.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def standard_verfallen_am(jahr: int) -> date:
    """Standard-Verfallsdatum des Resturlaubs: 31.03. des Folgejahres (§7 BUrlG)."""
    return date(jahr + 1, 3, 31)


def arbeitstage_aus_zeitmodell(
    konfiguration: Optional[dict],
    regelwerk: Optional[dict] = None,
) -> Optional[frozenset[int]]:
    """Extrahiert die gueltigen Wochentag-Indizes (0=Mo..6=So) aus einem Zeitmodell."""
    if isinstance(konfiguration, dict):
        tage_raw = konfiguration.get("arbeitstage")
        if isinstance(tage_raw, (list, tuple, set, frozenset)) and tage_raw:
            indizes: set[int] = set()
            for item in tage_raw:
                if isinstance(item, int) and 0 <= item <= 6:
                    indizes.add(item)
                elif isinstance(item, str):
                    key = item.strip().lower()
                    if key in WOCHENTAGE:
                        indizes.add(WOCHENTAGE.index(key))
            if indizes:
                return frozenset(indizes)

    if isinstance(regelwerk, dict):
        wt_min = regelwerk.get("weekly_target_min_by_weekday")
        if isinstance(wt_min, (list, tuple)) and len(wt_min) >= 5:
            indizes = {
                idx for idx, val in enumerate(wt_min[:7]) if isinstance(val, (int, float)) and val > 0
            }
            if indizes:
                return frozenset(indizes)
    return None


def _arbeitstage_fuer_tag_in_slices(
    tag: date,
    default_set: Optional[frozenset[int]],
    zeitmodell_slices: Sequence[Tuple[date, Optional[date], frozenset[int]]],
) -> Optional[frozenset[int]]:
    for von, bis, tage_set in zeitmodell_slices:
        if von <= tag and (bis is None or tag <= bis):
            return tage_set
    return default_set


def arbeitstage_im_zeitraum(
    von_datum: date,
    bis_datum: date,
    kontext: dict,
) -> Decimal:
    """Urlaubstage eines Zeitraums = Arbeitstage (Zeitmodell vor Tenant-Kalender)
    abzüglich Feiertage (voll/halb) und Betriebsferien."""
    zm_slices = kontext.get("zeitmodell_slices") or ()
    if not zm_slices:
        return arbeitstage_fuer_zeitraum(
            von_datum,
            bis_datum,
            kontext["arbeitstage_set"],
            kontext["feiertage"],
            kontext["betriebsferien"],
        )
    if von_datum > bis_datum:
        return Decimal("0")

    gesamt = Decimal("0")
    for offset in range((bis_datum - von_datum).days + 1):
        tag = von_datum + timedelta(days=offset)
        aktives_set = _arbeitstage_fuer_tag_in_slices(
            tag, kontext["arbeitstage_set"], zm_slices
        )
        gesamt += arbeitstage_fuer_zeitraum(
            tag,
            tag,
            aktives_set,
            kontext["feiertage"],
            kontext["betriebsferien"],
        )
    return gesamt
