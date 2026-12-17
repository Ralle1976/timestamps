"""
TimeStamps Backend - §3b EStG Zuschlags-Engine (MS 8)

Minutengenaue Split-Rechnung fuer steuerfreie Zuschlaege (SFN = Sonntag,
Feiertag, Nacht) nach §3b EStG. Bewusst GETRENNT von der ArbZG-Nacht
(23:00-06:00, zeit_auswertung.py): §3b kennt die steuerliche Nacht
20:00-04:00 (Abs. 1), Sonntags-/Feiertagsarbeit 00:00-24:00 (Abs. 2/3),
Samstagsarbeit (Abs. 4, wenn 'regelmaessig und erheblich' — Mandanten-
Entscheid), Vorfeiertags-Zuschlag (reine Tarif-Praxis, konfigurierbar)
und die Kaskadenregel des Abs. 5:

    Kumulierung zulassig, wenn der Zuschlag fuer den Arbeitseinsatz
    DREI STUNDEN UBERSTEIGT oder zwischen 0 und 5 Uhr anfaellt.

Pausen werden PRO KATEGORIE abgezogen (eine Pause zaehlt weder als
Arbeits- noch als Zuschlagszeit), ebenso wie in zeit_auswertung.py.
Wechselschichtzulage ist eine eigene Kategorie (Abs. 1 S. 1 Nr. 2, BMF
24.2.1998): nicht fensterbasiert, sondern ueber das ist_wechselschicht-
Flag der Schicht (BMF-Kriterien organisatorisch, Mandanten-Assertion).

Alle Ueberlappungen werden in UTC gerechnet: bei gleicher tzinfo waere
die Differenz Wandzeit und wuerde an Sommerzeit-Wechseln eine Stunde
falsch zaehlen (siehe tests/unit/test_arbzg_nachtfenster.py).
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, List, Optional, Sequence, Set, Tuple
from zoneinfo import ZoneInfo

LOKALE_ZEITZONE = ZoneInfo("Europe/Berlin")

# Steuerliche Nacht gemaess §3b Abs. 1 EStG: 20:00 bis 04:00 Ortszeit
STEUERLICHE_NACHT_BEGINN = time(20, 0)
STEUERLICHE_NACHT_ENDE = time(4, 0)

# §3b Abs. 5 EStG: Kumulierung, wenn Zuschlag > 3 h oder Anteil 00:00-05:00
KASKADE_MIN_STUNDEN_SEK = 3 * 3600
KASKADE_FENSTER_BEGINN = time(0, 0)
KASKADE_FENSTER_ENDE = 5

# Steuerfreie Grenzen (Prozentsaetze des Stundenlohns, §3b Abs. 1-4)
NACHT_ZUSCHLAG_PCT = 25
SONNTAG_ZUSCHLAG_PCT = 50
FEIERTAG_ZUSCHLAG_PCT = 50
SAMSTAG_ZUSCHLAG_PCT = 25
WECHSELSCHICHT_ZUSCHLAG_PCT = 25

def _bewusst(dt):
    """Naive Zeitstempel als UTC lesen, bewusste unveraendert lassen."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _sekunden(start, ende):
    """Absolute Sekunden zwischen zwei Zeitpunkten (UTC, DST-sicher)."""
    delta = ende.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    return max(int(delta.total_seconds()), 0)


def tagesfenster(tag: date):
    """Lokales Kalenderfenster [00:00, 24:00) eines Tages."""
    start = datetime.combine(tag, time(0, 0), tzinfo=LOKALE_ZEITZONE)
    ende = datetime.combine(tag + timedelta(days=1), time(0, 0), tzinfo=LOKALE_ZEITZONE)
    return start, ende



def steuerliche_nachtfenster(tag: date):
    """Steuerliches Nachtfenster 20:00 des Tages bis 04:00 des Folgetags."""
    start = datetime.combine(tag, STEUERLICHE_NACHT_BEGINN, tzinfo=LOKALE_ZEITZONE)
    ende = datetime.combine(tag + timedelta(days=1), STEUERLICHE_NACHT_ENDE, tzinfo=LOKALE_ZEITZONE)
    return start, ende


def _durchlaufe_tage(start, ende):
    """Alle lokalen Kalendertage, die eine Schicht beruehren kann.

    Beginnt am Vortag: ein Nachtfenster startet am Vortag um 20:00, eine
    Schicht ab 02:00 liegt im Fenster des Vortags.
    """
    tag = start.astimezone(LOKALE_ZEITZONE).date() - timedelta(days=1)
    letzter = ende.astimezone(LOKALE_ZEITZONE).date()
    while tag <= letzter:
        yield tag
        tag += timedelta(days=1)


def _anteil_in_fenstern(start, ende, fenster):
    """Ueberlappungssekunden von [start, ende] mit einer Fensterliste."""
    gesamt = 0
    for fenster_start, fenster_ende in fenster:
        von = max(start, fenster_start)
        bis = min(ende, fenster_ende)
        if bis > von:
            gesamt += _sekunden(von, bis)
    return gesamt


def _fenster_nach_tag(start, ende, passt):
    """Tagesfenster aller beruehrten Kalendertage, fuer die passt() gilt."""
    return [tagesfenster(tag) for tag in _durchlaufe_tage(start, ende) if passt(tag)]


def nacht_anteil_sek(start, ende) -> int:
    """Ueberlappung mit der steuerlichen Nacht (§3b: 20:00-04:00 Ortszeit)."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start:
        return 0
    fenster = [steuerliche_nachtfenster(tag) for tag in _durchlaufe_tage(start, ende)]
    return _anteil_in_fenstern(start, ende, fenster)


def sonntag_anteil_sek(start, ende) -> int:
    """Ueberlappung mit lokalen Sonntagen (00:00-24:00, §3b Abs. 2)."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start:
        return 0
    fenster = _fenster_nach_tag(start, ende, lambda tag: tag.weekday() == 6)
    return _anteil_in_fenstern(start, ende, fenster)


def feiertag_anteil_sek(start, ende, feiertage: Set[date]) -> int:
    """Ueberlappung mit den gesetzlichen Feiertagen des Mandanten (Abs. 3)."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start or not feiertage:
        return 0
    fenster = _fenster_nach_tag(start, ende, lambda tag: tag in feiertage)
    return _anteil_in_fenstern(start, ende, fenster)


def samstag_anteil_sek(start, ende) -> int:
    """Ueberlappung mit lokalen Samstagen (00:00-24:00, §3b Abs. 4)."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start:
        return 0
    fenster = _fenster_nach_tag(start, ende, lambda tag: tag.weekday() == 5)
    return _anteil_in_fenstern(start, ende, fenster)


def vorfeiertag_anteil_sek(start, ende, feiertage: Set[date]) -> int:
    """Ueberlappung mit Vorfeiertagen (Tag VOR einem Feiertag, Tarif-Praxis)."""
    start, ende = _bewusst(start), _bewusst(ende)
    if ende <= start or not feiertage:
        return 0
    fenster = _fenster_nach_tag(
        start, ende, lambda tag: (tag + timedelta(days=1)) in feiertage
    )
    return _anteil_in_fenstern(start, ende, fenster)


# =============================================================================
# Schicht-Split mit Pausenabzug + §3b-Abs.-5-Kaskade
# =============================================================================


@dataclass(frozen=True)
class SfnConfig:
    """Zuschlags-Konfiguration des Mandanten (Prozent = steuerfreie Grenze)."""

    nacht_pct: int = NACHT_ZUSCHLAG_PCT
    sonntag_pct: int = SONNTAG_ZUSCHLAG_PCT
    feiertag_pct: int = FEIERTAG_ZUSCHLAG_PCT
    # None = Kategorie deaktiviert (Samstag braucht 'regelmaessig und
    # erheblich', Vorfeiertag ist reine Tarif-Praxis — beides Mandanten-
    # Entscheidung, deshalb per Default aus).
    samstag_pct: Optional[int] = None
    vorfeiertag_pct: Optional[int] = None
    wechselschicht_pct: int = WECHSELSCHICHT_ZUSCHLAG_PCT
    # §3b Abs. 5: 'kumulativ' (Abs.-5-Bedingung, Default) oder 'hoechster'
    # (nur der hoechste einzelne Zuschlag ist steuerfrei).
    kaskade: str = "kumulativ"


@dataclass(frozen=True)
class SfnSplit:
    """Minutengenaue Split-Ergebnis je Schicht (Netto, Pausen abgezogen)."""

    schicht_start: datetime
    schicht_ende: datetime
    netto_sek: int
    nacht_sek: int
    sonntag_sek: int
    feiertag_sek: int
    samstag_sek: int
    vorfeiertag_sek: int
    # Wechselschicht: NETTO der Schicht (nicht fensterbasiert), nur wenn
    # die Schicht das ist_wechselschicht-Flag traegt.
    wechselschicht_sek: int
    kumuliert: bool          # §3b Abs. 5: Kumulierung zulaessig?
    kaskade_modus: str       # 'kumulativ' | 'hoechster'
    code: Optional[str] = None
    schicht_definition_id: Optional[Any] = None


@dataclass(frozen=True)
class TagSplit:
    """Aggregat je Arbeitstag (Start-Tag-Konvention arbeitstag.tag)."""

    tag: date
    splits: Tuple[SfnSplit, ...] = ()
    code: Optional[str] = None

    def summe(self, feld: str) -> int:
        return sum(getattr(s, feld) for s in self.splits)


def _pausen_netto_in_fenstern(schicht, pausen, fenster):
    """Brutto-Anteil in den Fenstern minus Pausen, die hineinfallen."""
    brutto = _anteil_in_fenstern(schicht[0], schicht[1], fenster)
    pause_abzug = 0
    for p_start, p_ende in pausen:
        p_start, p_ende = _bewusst(p_start), _bewusst(p_ende)
        abzug = _anteil_nach_tag_start(p_start, p_ende, fenster)
        pause_abzug += abzug
    return max(brutto - pause_abzug, 0)


def _anteil_nach_tag_start(p_start, p_ende, fenster):
    """Pausen-Anteil, der in die Fenster faellt (helfer fuer _pausen_netto)."""
    return _anteil_in_fenstern(p_start, p_ende, fenster)


def _kaskade_pruefung(schicht, pausen, zuschlag_fenster) -> bool:
    """§3b Abs. 5: Zuschlag > 3 h ODER Zuschlagsanteil in 00:00-05:00?"""
    zuschlag_netto = _pausen_netto_in_fenstern(schicht, pausen, zuschlag_fenster)
    if zuschlag_netto > KASKADE_MIN_STUNDEN_SEK:
        return True
    anteil_00_05 = 0
    for tag in _durchlaufe_tage(schicht[0], schicht[1]):
        fenster = (
            datetime.combine(tag, KASKADE_FENSTER_BEGINN, tzinfo=LOKALE_ZEITZONE),
            datetime.combine(tag, time(5, 0), tzinfo=LOKALE_ZEITZONE),
        )
        anteil_00_05 += _anteil_in_fenstern(
            schicht[0], schicht[1], [fenster]
        )
    return anteil_00_05 > 0


def splitte_schicht(
    *,
    schicht: Tuple[datetime, datetime],
    pausen: Sequence[Tuple[datetime, datetime]] = (),
    feiertage: Optional[Set[date]] = None,
    config: Optional[SfnConfig] = None,
    code: Optional[str] = None,
    ist_wechselschicht: bool = False,
) -> SfnSplit:
    """Minutengenaue §3b-Split-Rechnung fuer eine Schicht.

    Pausen werden pro Kategorie abgezogen; kumuliert nach Abs. 5 ('> 3 h
    oder Anteil in 00:00-05:00'), bzw. False im Modus 'hoechster'.
    """
    cfg = config or SfnConfig()
    feiertage = feiertage or set()
    start, ende = _bewusst(schicht[0]), _bewusst(schicht[1])
    if ende <= start:
        raise ValueError("Schicht-Ende vor dem Beginn")

    netto = _sekunden(start, ende)
    for p_start, p_ende in pausen:
        p_start, p_ende = _bewusst(p_start), _bewusst(p_ende)
        netto -= _anteil_in_fenstern(p_start, p_ende, [(start, ende)])
    netto = max(netto, 0)

    nacht_fenster = [steuerliche_nachtfenster(tag) for tag in _durchlaufe_tage(start, ende)]
    nacht_sek = _pausen_netto_in_fenstern((start, ende), pausen, nacht_fenster)

    sonntag_fenster = _fenster_nach_tag(start, ende, lambda t: t.weekday() == 6)
    sonntag_sek = _pausen_netto_in_fenstern((start, ende), pausen, sonntag_fenster)

    feiertag_fenster = _fenster_nach_tag(start, ende, lambda t: t in feiertage)
    feiertag_sek = _pausen_netto_in_fenstern((start, ende), pausen, feiertag_fenster)

    if cfg.samstag_pct is not None:
        samstag_fenster = _fenster_nach_tag(start, ende, lambda t: t.weekday() == 5)
        samstag_sek = _pausen_netto_in_fenstern((start, ende), pausen, samstag_fenster)
    else:
        samstag_sek = 0

    if cfg.vorfeiertag_pct is not None:
        vorfeiertag_sek = vorfeiertag_anteil_sek(start, ende, feiertage)
        if pausen:
            vorfeiertag_fenster = _fenster_nach_tag(
                start, ende, lambda t: (t + timedelta(days=1)) in feiertage
            )
            vorfeiertag_sek = _pausen_netto_in_fenstern(
                (start, ende), pausen, vorfeiertag_fenster
            )
    else:
        vorfeiertag_sek = 0

    wechselschicht_sek = netto if ist_wechselschicht else 0

    zuschlag_fenster_gesamt = nacht_fenster + sonntag_fenster + feiertag_fenster
    if cfg.samstag_pct is not None:
        zuschlag_fenster_gesamt += samstag_fenster
    if cfg.vorfeiertag_pct is not None:
        vorf_fenster = _fenster_nach_tag(
            start, ende, lambda t: (t + timedelta(days=1)) in feiertage
        )
        zuschlag_fenster_gesamt += vorf_fenster

    if cfg.kaskade == "hoechster":
        kumuliert = False
    else:
        kumuliert = _kaskade_pruefung((start, ende), pausen, zuschlag_fenster_gesamt)

    return SfnSplit(
        schicht_start=start,
        schicht_ende=ende,
        netto_sek=netto,
        nacht_sek=nacht_sek,
        sonntag_sek=sonntag_sek,
        feiertag_sek=feiertag_sek,
        samstag_sek=samstag_sek,
        vorfeiertag_sek=vorfeiertag_sek,
        wechselschicht_sek=wechselschicht_sek,
        kumuliert=kumuliert,
        kaskade_modus=cfg.kaskade,
        code=code,
    )


# =============================================================================
# Tages-Aggregat + Beginn-Tag-Prinzip
# =============================================================================


def splitte_nach_kalendertag(
    *,
    schicht: Tuple[datetime, datetime],
    pausen: Sequence[Tuple[datetime, datetime]] = (),
) -> List[Tuple[date, int]]:
    """Ist-Dauer je BERUEHRTEN Kalendertag (Beginn-Tag-Prinzip 'kalendertag').

    Gegenstueck zur Start-Tag-Konvention des arbeitstag-Aggregats: eine
    Schicht 22:00-06:00 liefert [(start-tag, 2h), (folgetag, 6h)].
    """
    start, ende = _bewusst(schicht[0]), _bewusst(schicht[1])
    if ende <= start:
        raise ValueError("Schicht-Ende vor dem Beginn")
    anteile: List[Tuple[date, int]] = []
    for tag in _durchlaufe_tage(start, ende):
        anteil = _anteil_in_fenstern(start, ende, [tagesfenster(tag)])
        if anteil > 0:
            anteile.append((tag, anteil))
    return anteile


def tag_split(
    *,
    tag: date,
    schichten: Sequence[Tuple[datetime, datetime]],
    pausen: Sequence[Tuple[datetime, datetime]] = (),
    feiertage: Optional[Set[date]] = None,
    config: Optional[SfnConfig] = None,
    codes: Optional[Sequence[Optional[str]]] = None,
    ist_wechselschicht: Sequence[bool] = (),
) -> TagSplit:
    """Split je Schicht des Tages, aggregiert in einen TagSplit."""
    cfg = config or SfnConfig()
    feiertage = feiertage or set()
    splits: List[SfnSplit] = []
    for i, schicht in enumerate(schichten):
        splits.append(
            splitte_schicht(
                schicht=schicht,
                pausen=pausen,
                feiertage=feiertage,
                config=cfg,
                code=codes[i] if codes and i < len(codes) else None,
                ist_wechselschicht=bool(
                    ist_wechselschicht[i] if i < len(ist_wechselschicht) else False
                ),
            )
        )
    return TagSplit(tag=tag, splits=tuple(splits))


def berechne_sfn_steuer_sv_deckel(
    grundlohn_eur,
    zuschlags_stunden,
    prozent_satz: int,
    *,
    jahr: int = 2026,
):
    """Apply statutory §3b EStG tax-free (50 EUR/h) and SV-free (25 EUR/h) caps."""
    from decimal import Decimal, ROUND_HALF_UP
    from app.domain.calc_engine.models import statutory_params_by_year

    params = statutory_params_by_year(jahr)
    lohn = Decimal(str(grundlohn_eur))
    stunden = Decimal(str(zuschlags_stunden))
    faktor = Decimal(prozent_satz) / Decimal("100")

    gesamt = stunden * lohn * faktor
    steuerfrei = stunden * min(lohn, params.sfn_tax_free_base_cap_eur) * faktor
    sv_frei = stunden * min(lohn, params.sfn_sv_free_base_cap_eur) * faktor
    q = Decimal("0.01")
    return {
        "gesamt_eur": gesamt.quantize(q, rounding=ROUND_HALF_UP),
        "steuerfrei_eur": steuerfrei.quantize(q, rounding=ROUND_HALF_UP),
        "steuerpflichtig_eur": max(Decimal("0"), gesamt - steuerfrei).quantize(q, rounding=ROUND_HALF_UP),
        "sv_frei_eur": sv_frei.quantize(q, rounding=ROUND_HALF_UP),
        "sv_pflichtig_eur": max(Decimal("0"), gesamt - sv_frei).quantize(q, rounding=ROUND_HALF_UP),
    }
