"""
TimeStamps Backend - Analytics-Auswertung (reine Aggregation)

Rechnet aus arbeitstag-Zeilen je Mitarbeiter Kennzahlen fuer Wochen- und
Monatsauswertungen: Soll/Ist/Saldo, kumulativer Saldo, Urlaub/Krank,
Nacht-/Sonntags-/Feiertagsstunden sowie ArbZG-Auffaelligkeiten (§3 Tages-
hoechstzeit, §4 Pausen, §5 Ruhezeit). Keine DB, keine Uhr — der Service
laedt die Zeilen, diese Datei rechnet.

Zuschlagsstunden sind NETTO: Pausen, die in ein Zuschlagsfenster fallen,
werden abgezogen (zeit_auswertung.kategorie_anteil_sek).
"""
import calendar
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
from uuid import UUID

from app.services.zeit_auswertung import (
    feiertag_netto_sek,
    nacht_netto_sek,
    pausen_einer_zeile,
    schichten_einer_zeile,
    sekunden_zu_stunden,
    sonntag_netto_sek,
)

_ZWEI_STELLEN = Decimal("0.01")

# ArbZG-Schwellen (Sekunden)
PAUSE_PFLICHT_AB_SEK = 6 * 3600
PAUSE_MIN_AB_6H_SEK = 30 * 60
PAUSE_MIN_AB_9H_SEK = 45 * 60
MAX_TAGESZEIT_SEK = 10 * 3600
MIN_RUHEZEIT_SEK = 11 * 3600

# Warnungen je Mitarbeiter werden gedeckelt, damit die API-Antwort lesbar
# bleibt; die Zaehler (pausen_verstoesse etc.) bleiben vollstaendig.
MAX_WARNUNGEN = 10

COMPLIANCE_STUFEN = ("keine_daten", "gruen", "gelb", "rot")


def _zwei(wert: Any) -> Decimal:
    return Decimal(str(wert)).quantize(_ZWEI_STELLEN, rounding=ROUND_HALF_UP)


def _stunden_text(sekunden: int) -> str:
    return f"{sekunden / 3600:.1f}".replace(".", ",")


def anzeige_name(mitarbeiter: Any) -> str:
    """Vor-/Nachname bevorzugt, sonst der Anzeigename der Zeile."""
    vorname = (getattr(mitarbeiter, "vorname", None) or "").strip()
    nachname = (getattr(mitarbeiter, "nachname", None) or "").strip()
    if vorname or nachname:
        return f"{vorname} {nachname}".strip()
    return (getattr(mitarbeiter, "name", None) or "").strip()


@dataclass(frozen=True)
class TagesKennzahlen:
    """Kennzahlen eines arbeitstag-Aggregats."""

    tag: date
    soll_stunden: Decimal
    ist_stunden: Decimal
    urlaub_stunden: Decimal
    krank_stunden: Decimal
    nacht_stunden: Decimal
    sonntag_stunden: Decimal
    feiertag_stunden: Decimal
    pausen_verstoss: bool
    tages_verstoss: bool
    ruhezeit_verstoss: bool
    warnungen: Tuple[str, ...]


@dataclass(frozen=True)
class MitarbeiterKennzahlen:
    """Aggregierte Kennzahlen eines Mitarbeiters im Auswertungszeitraum."""

    user_id: UUID
    name: str
    personalnummer: Optional[str]
    kolonne_id: Optional[UUID]
    soll_stunden: Decimal
    ist_stunden: Decimal
    saldo_stunden: Decimal
    kumulativ_saldo_stunden: Decimal
    urlaub_stunden: Decimal
    krank_stunden: Decimal
    nacht_stunden: Decimal
    sonntag_stunden: Decimal
    feiertag_stunden: Decimal
    pausen_verstoesse: int
    tages_verstoesse: int
    ruhezeit_verstoesse: int
    tage: int
    compliance_status: str
    warnungen: Tuple[str, ...]
    jarbschg_verstoesse: int = 0
    mutterschutz_aktiv: bool = False
    schutz_warnungen: Tuple[str, ...] = ()
    ist_festgehalt: bool = False


@dataclass(frozen=True)
class SchutzStatus:
    """JArbSchG-/MuSchG-Lage eines Mitarbeiters im Zeitraum (aus der DB)."""

    minderjaehrig: bool = False
    jarbschg_verstoesse: int = 0
    jarbschg_kritisch: int = 0
    mutterschutz_aktiv: bool = False
    beschaeftigungsverbot: bool = False

    def warnungen(self) -> Tuple[str, ...]:
        """Schutzhinweise; nur Daten, die im Zeitraum relevant sind."""
        hinweise: List[str] = []
        if self.minderjaehrig:
            hinweise.append(
                "JArbSchG: minderjährige Beschäftigung — §8 (max. 8 h/Tag, "
                "40 h/Woche) und §11 (Pausen) prüfen."
            )
        if self.jarbschg_verstoesse:
            hinweise.append(
                f"JArbSchG: {self.jarbschg_verstoesse} dokumentierte "
                f"Verstoß/Verstöße im Zeitraum."
            )
        if self.mutterschutz_aktiv:
            hinweise.append(
                "MuSchG: Mutterschutz aktiv — Nacht-/Sonntagsarbeit und "
                "§3-Grenzen nur mit Ausnahme."
            )
        if self.beschaeftigungsverbot:
            hinweise.append(
                "MuSchG: Beschäftigungsverbot im Zeitraum — keine "
                "Arbeitsstunden zulässig."
            )
        return tuple(hinweise)


def _schutz_rot(schutz: SchutzStatus, kennzahlen: "MitarbeiterKennzahlen") -> bool:
    """Harte Schutzverstoesse: kritische JArbSchG-Meldung oder Arbeit
    trotz Beschäftigungsverbot."""
    if schutz.jarbschg_kritisch > 0:
        return True
    return schutz.beschaeftigungsverbot and kennzahlen.ist_stunden > 0


def _schutz_gelb(schutz: SchutzStatus) -> bool:
    """Dokumentationspflichtige Schutzlage (Minderjaehrigkeit, MuSchG,
    nicht-kritische JArbSchG-Verstoesse)."""
    if schutz.minderjaehrig or schutz.jarbschg_verstoesse > 0:
        return True
    return schutz.mutterschutz_aktiv or schutz.beschaeftigungsverbot


@dataclass(frozen=True)
class MitarbeiterAuswertung:
    """Kennzahlen + Tageswerte (Tageswerte speisen die Verlaufsserie)."""

    kennzahlen: MitarbeiterKennzahlen
    tage: Tuple[TagesKennzahlen, ...]


@dataclass(frozen=True)
class SerienPunkt:
    """Ein Balken der Verlaufsdarstellung (Tag oder Kalenderwoche)."""

    label: str
    von: date
    bis: date
    soll_stunden: Decimal
    ist_stunden: Decimal
    saldo_stunden: Decimal


@dataclass(frozen=True)
class SummenKennzahlen:
    soll_stunden: Decimal
    ist_stunden: Decimal
    saldo_stunden: Decimal
    kumulativ_saldo_stunden: Decimal
    urlaub_stunden: Decimal
    krank_stunden: Decimal
    nacht_stunden: Decimal
    sonntag_stunden: Decimal
    feiertag_stunden: Decimal
    pausen_verstoesse: int
    tages_verstoesse: int
    ruhezeit_verstoesse: int
    mitarbeiter: int
    compliance_status: str


# =============================================================================
# Tages-/Mitarbeiterwerte
# =============================================================================


def tag_kennzahlen(zeile: Any, feiertage: Set[date]) -> TagesKennzahlen:
    """Kennzahlen eines Tages aus einer arbeitstag-Zeile."""
    schichten = schichten_einer_zeile(zeile)
    pausen = pausen_einer_zeile(zeile)

    nacht = nacht_netto_sek(schichten, pausen)
    sonntag = sonntag_netto_sek(schichten, pausen)
    feiertag = feiertag_netto_sek(schichten, pausen, feiertage)

    soll = _zwei(getattr(zeile, "soll_stunden", 0) or 0)
    saldierung = getattr(zeile, "saldierung_typ", "frei")
    urlaub = soll if saldierung == "urlaub" else Decimal("0.00")
    krank = soll if saldierung == "krank" else Decimal("0.00")

    netto_sek = int(getattr(zeile, "netto_gerundet_sek", 0) or 0)
    brutto_sek = int(getattr(zeile, "brutto_sek", 0) or 0)
    pausen_sek = int(getattr(zeile, "pausen_sek", 0) or 0)
    ist = _zwei(Decimal(netto_sek) / Decimal(3600) + urlaub + krank)

    warnungen: List[str] = []
    pausen_verstoss = False
    if brutto_sek > 9 * 3600 and pausen_sek < PAUSE_MIN_AB_9H_SEK:
        pausen_verstoss = True
        warnungen.append(
            f"ArbZG §4: {_stunden_text(brutto_sek)} h Anwesenheit am "
            f"{zeile.tag.isoformat()} mit weniger als 45 Min Pause."
        )
    elif brutto_sek > PAUSE_PFLICHT_AB_SEK and pausen_sek < PAUSE_MIN_AB_6H_SEK:
        pausen_verstoss = True
        warnungen.append(
            f"ArbZG §4: {_stunden_text(brutto_sek)} h Anwesenheit am "
            f"{zeile.tag.isoformat()} mit weniger als 30 Min Pause."
        )

    tages_verstoss = netto_sek > MAX_TAGESZEIT_SEK
    if tages_verstoss:
        warnungen.append(
            f"ArbZG §3: {_stunden_text(netto_sek)} h Arbeitszeit am "
            f"{zeile.tag.isoformat()} — Hoechstgrenze 10 h ueberschritten."
        )

    return TagesKennzahlen(
        tag=zeile.tag,
        soll_stunden=soll,
        ist_stunden=ist,
        urlaub_stunden=_zwei(urlaub),
        krank_stunden=_zwei(krank),
        nacht_stunden=sekunden_zu_stunden(nacht),
        sonntag_stunden=sekunden_zu_stunden(sonntag),
        feiertag_stunden=sekunden_zu_stunden(feiertag),
        pausen_verstoss=pausen_verstoss,
        tages_verstoss=tages_verstoss,
        ruhezeit_verstoss=False,
        warnungen=tuple(warnungen),
    )


def _ruhezeit_verstoesse(
    tage: Sequence[TagesKennzahlen], schichten_je_tag: Dict[date, List[Tuple[datetime, datetime]]]
) -> Dict[date, Tuple[bool, Optional[str]]]:
    """§5 ArbZG: mindestens 11 h zwischen dem Ende der letzten und dem
    Beginn der naechsten Arbeit. Liefert je Tag (Verstoss, Warnung)."""
    ergebnis: Dict[date, Tuple[bool, Optional[str]]] = {}
    letztes_ende: Optional[datetime] = None
    for tag in tage:
        schichten = schichten_je_tag.get(tag.tag) or []
        if not schichten:
            continue
        beginn = min(start for start, _ in schichten)
        ende = max(ende for _, ende in schichten)
        if letztes_ende is not None and beginn > letztes_ende:
            pause_sek = int((beginn - letztes_ende).total_seconds())
            if 0 <= pause_sek < MIN_RUHEZEIT_SEK:
                ergebnis[tag.tag] = (
                    True,
                    f"ArbZG §5: nur {_stunden_text(pause_sek)} h Ruhezeit vor "
                    f"dem {tag.tag.isoformat()} (mind. 11 h).",
                )
        letztes_ende = ende
    return ergebnis


def compliance_status(kennzahlen: MitarbeiterKennzahlen) -> str:
    """Ampel: rot bei §3/§4/§5-Verstoss, gelb bei Sonn-/Feiertagsarbeit
    (dokumentationspflichtige §10-Ausnahme), gruen ohne Auffaelligkeit."""
    if kennzahlen.tage == 0:
        return "keine_daten"
    if (
        kennzahlen.pausen_verstoesse
        or kennzahlen.tages_verstoesse
        or kennzahlen.ruhezeit_verstoesse
    ):
        return "rot"
    if kennzahlen.sonntag_stunden > 0 or kennzahlen.feiertag_stunden > 0:
        return "gelb"
    return "gruen"


def werte_mitarbeiter_aus(
    *,
    zeilen: Iterable[Any],
    mitarbeiter: Any,
    feiertage: Set[date],
    vortrag_stunden: Decimal = Decimal("0.00"),
    schutz: Optional[SchutzStatus] = None,
) -> MitarbeiterAuswertung:
    """Aggregiert alle arbeitstag-Zeilen eines Mitarbeiters im Zeitraum.

    `schutz` traegt die JArbSchG-/MuSchG-Lage (Service-Query); sie kann die
    Ampel auf gelb/rot heben, ohne die ArbZG-Zaehler zu veraendern.
    """
    schutz = schutz or SchutzStatus()
    sortiert = sorted(zeilen, key=lambda z: z.tag)
    schichten_je_tag = {z.tag: schichten_einer_zeile(z) for z in sortiert}
    basis = [tag_kennzahlen(z, feiertage) for z in sortiert]
    ruhezeit = _ruhezeit_verstoesse(basis, schichten_je_tag)

    tage: List[TagesKennzahlen] = []
    for tag in basis:
        verstoss, warnung = ruhezeit.get(tag.tag, (False, None))
        warnungen = tag.warnungen + ((warnung,) if warnung else ())
        tage.append(
            TagesKennzahlen(
                tag=tag.tag,
                soll_stunden=tag.soll_stunden,
                ist_stunden=tag.ist_stunden,
                urlaub_stunden=tag.urlaub_stunden,
                krank_stunden=tag.krank_stunden,
                nacht_stunden=tag.nacht_stunden,
                sonntag_stunden=tag.sonntag_stunden,
                feiertag_stunden=tag.feiertag_stunden,
                pausen_verstoss=tag.pausen_verstoss,
                tages_verstoss=tag.tages_verstoss,
                ruhezeit_verstoss=verstoss,
                warnungen=warnungen,
            )
        )

    soll = sum((t.soll_stunden for t in tage), Decimal("0.00"))
    ist = sum((t.ist_stunden for t in tage), Decimal("0.00"))
    saldo = _zwei(ist - soll)
    kennzahlen = MitarbeiterKennzahlen(
        user_id=mitarbeiter.id,
        name=anzeige_name(mitarbeiter),
        personalnummer=getattr(mitarbeiter, "personalnummer", None),
        kolonne_id=getattr(mitarbeiter, "kolonne_id", None),
        soll_stunden=_zwei(soll),
        ist_stunden=_zwei(ist),
        saldo_stunden=saldo,
        kumulativ_saldo_stunden=_zwei(vortrag_stunden + saldo),
        urlaub_stunden=_zwei(sum((t.urlaub_stunden for t in tage), Decimal("0.00"))),
        krank_stunden=_zwei(sum((t.krank_stunden for t in tage), Decimal("0.00"))),
        nacht_stunden=_zwei(sum((t.nacht_stunden for t in tage), Decimal("0.00"))),
        sonntag_stunden=_zwei(sum((t.sonntag_stunden for t in tage), Decimal("0.00"))),
        feiertag_stunden=_zwei(sum((t.feiertag_stunden for t in tage), Decimal("0.00"))),
        pausen_verstoesse=sum(1 for t in tage if t.pausen_verstoss),
        tages_verstoesse=sum(1 for t in tage if t.tages_verstoss),
        ruhezeit_verstoesse=sum(1 for t in tage if t.ruhezeit_verstoss),
        tage=len(tage),
        compliance_status="keine_daten",
        warnungen=(),
    )
    status = compliance_status(kennzahlen)
    if _schutz_rot(schutz, kennzahlen):
        status = "rot"
    elif _schutz_gelb(schutz) and status != "rot":
        status = "gelb"
    warnungen = tuple(
        w for t in tage for w in t.warnungen
    )
    schutz_warnungen = schutz.warnungen()
    if len(warnungen) > MAX_WARNUNGEN:
        warnungen = warnungen[:MAX_WARNUNGEN] + (
            f"… {len(warnungen) - MAX_WARNUNGEN} weitere Hinweise (siehe Tageswerte).",
        )
    if kennzahlen.sonntag_stunden > 0 or kennzahlen.feiertag_stunden > 0:
        warnungen = warnungen + (
            "ArbZG §9/§10: Sonn-/Feiertagsarbeit ist dokumentationspflichtig.",
        )
    warnungen = warnungen + schutz_warnungen
    ist_festgehalt = bool(
        getattr(mitarbeiter, "ist_festgehalt", False)
        or str(getattr(mitarbeiter, "verguetungsart", "") or "").strip().lower()
        in ("festgehalt", "monatsgehalt", "pauschale")
    )
    kennzahlen = replace(
        kennzahlen,
        compliance_status=status,
        warnungen=warnungen,
        jarbschg_verstoesse=schutz.jarbschg_verstoesse,
        mutterschutz_aktiv=schutz.mutterschutz_aktiv,
        schutz_warnungen=schutz_warnungen,
        ist_festgehalt=ist_festgehalt,
    )
    return MitarbeiterAuswertung(kennzahlen=kennzahlen, tage=tuple(tage))


def summen(kennzahlen: Sequence[MitarbeiterKennzahlen]) -> SummenKennzahlen:
    """Mandantensumme; die Ampel ist die schlechteste Einzelampel."""
    def _sum(feld: str) -> Decimal:
        return _zwei(sum((getattr(k, feld) for k in kennzahlen), Decimal("0.00")))

    status = "keine_daten"
    for k in kennzahlen:
        if k.compliance_status == "rot":
            status = "rot"
            break
        if k.compliance_status == "gelb" and status != "gelb":
            status = "gelb"
        if k.compliance_status == "gruen" and status == "keine_daten":
            status = "gruen"
    return SummenKennzahlen(
        soll_stunden=_sum("soll_stunden"),
        ist_stunden=_sum("ist_stunden"),
        saldo_stunden=_sum("saldo_stunden"),
        kumulativ_saldo_stunden=_sum("kumulativ_saldo_stunden"),
        urlaub_stunden=_sum("urlaub_stunden"),
        krank_stunden=_sum("krank_stunden"),
        nacht_stunden=_sum("nacht_stunden"),
        sonntag_stunden=_sum("sonntag_stunden"),
        feiertag_stunden=_sum("feiertag_stunden"),
        pausen_verstoesse=sum(k.pausen_verstoesse for k in kennzahlen),
        tages_verstoesse=sum(k.tages_verstoesse for k in kennzahlen),
        ruhezeit_verstoesse=sum(k.ruhezeit_verstoesse for k in kennzahlen),
        mitarbeiter=len(kennzahlen),
        compliance_status=status,
    )


# =============================================================================
# Zeitraum + Verlaufsserie
# =============================================================================


def zeitraum_fuer(typ: str, stichtag: date) -> Tuple[date, date, str]:
    """(von, bis, Label) fuer 'woche' (ISO Mo-So) oder 'monat'."""
    if typ == "woche":
        von = stichtag - timedelta(days=stichtag.weekday())
        bis = von + timedelta(days=6)
        return von, bis, f"KW {von.isocalendar().week:02d} {von.year}"
    if typ == "monat":
        von = stichtag.replace(day=1)
        bis = date(
            stichtag.year, stichtag.month,
            calendar.monthrange(stichtag.year, stichtag.month)[1],
        )
        return von, bis, f"{stichtag.month:02d}/{stichtag.year}"
    raise ValueError(f"Unbekannter Zeitraumtyp: {typ!r}")


def _wochen_label(tag: date) -> str:
    return f"KW {tag.isocalendar().week:02d}"


def serien_buckets(typ: str, von: date, bis: date) -> List[Tuple[str, date, date]]:
    """Balken-Buckets: Woche => Tage, Monat => Kalenderwochen (geclippt)."""
    if von > bis:
        return []
    if typ == "woche":
        return [
            (tag.isoformat(), tag, tag)
            for tag in (von + timedelta(days=i) for i in range((bis - von).days + 1))
        ]
    if typ == "monat":
        buckets: List[Tuple[str, date, date]] = []
        tag = von
        while tag <= bis:
            wochen_ende = min(tag + timedelta(days=6 - tag.weekday()), bis)
            buckets.append((_wochen_label(tag), tag, wochen_ende))
            tag = wochen_ende + timedelta(days=1)
        return buckets
    raise ValueError(f"Unbekannter Zeitraumtyp: {typ!r}")


def serie_aus_tagen(
    tage: Sequence[TagesKennzahlen], buckets: Sequence[Tuple[str, date, date]]
) -> List[SerienPunkt]:
    """Summiert Tageskennzahlen in die Buckets (auch leer = 0-Balken)."""
    punkte: List[SerienPunkt] = []
    for label, von, bis in buckets:
        im_bucket = [t for t in tage if von <= t.tag <= bis]
        soll = _zwei(sum((t.soll_stunden for t in im_bucket), Decimal("0.00")))
        ist = _zwei(sum((t.ist_stunden for t in im_bucket), Decimal("0.00")))
        punkte.append(
            SerienPunkt(
                label=label,
                von=von,
                bis=bis,
                soll_stunden=soll,
                ist_stunden=ist,
                saldo_stunden=_zwei(ist - soll),
            )
        )
    return punkte
