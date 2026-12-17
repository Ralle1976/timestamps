"""
Reine Paarungs- und Clip-Logik fuer Schichten und Pausen.

Kein DB-Zugriff, keine I/O - damit sind die Regeln direkt testbar und
koennen von mehreren Services geteilt werden (ArbZG-Pruefung und
Ist-Abgleich muessen dieselbe Sicht haben, sonst weicht die
Compliance-Pruefung von der Abrechnung ab).

Regeln:
- Schichten: kommen->gehen FIFO. Ende=None => offene Schicht.
- Pausen: pause_start->pause_ende FIFO, Pausen werden auf das
  Schichtfenster geclippt und ueberlappende Intervalle vereinigt
  (kein doppelter Abzug).
- Eine Schicht gehoert zu ihrem START-Tag (Europe/Berlin) - eine
  Nachtschicht 22:00-06:00 zaehlt zum Vortag.
"""
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Arbeitszeit-Tagessgrenze in Ortszeit (Fallback: Europe/Berlin)
LOKALE_ZEITZONE = ZoneInfo("Europe/Berlin")

Schicht = Tuple[datetime, Optional[datetime]]

# Gemeinsam fuer ArbZG-Gate und Korrektur-Vorschau: pause_ende ist eine
# Arbeitsaufnahme, beginnt aber keine Schicht - auch wenn es nach dem Gehen
# liegt (gerundete Automatik-Pause); sonst waere es ein Weg um die Ruhezeit (#38).
SCHICHTBEGINN_TYPEN = ("kommen", "dienstgang")
ARBEITSAUFNAHME_TYPEN = SCHICHTBEGINN_TYPEN + ("pause_ende",)
# Eintraege, die eine Schicht beginnen oder beenden: Ruhezeit-Gate und
# /meine/status lesen nur die zwei neuesten davon, damit Pausen-Stempel das
# letzte Gehen nicht aus einem begrenzten Abfragefenster draengen koennen.
SCHICHTGRENZEN_TYPEN = ("gehen",) + SCHICHTBEGINN_TYPEN


def aware(ts: datetime) -> datetime:
    """DB/asyncpg liefert aware timestamps; naive (Tests) gelten als UTC."""
    return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)


def resolve_zeitzone(
    tz_name: Optional[str],
    *,
    fallback_on_invalid: bool = False,
) -> ZoneInfo:
    """Loest einen IANA-Zeitzonennamen zu ZoneInfo auf.

    Bei None oder leerem String wird Europe/Berlin verwendet.
    Ungueltige Namen loesen ValueError aus, sofern fallback_on_invalid=False.
    """
    if tz_name is None or not str(tz_name).strip():
        return LOKALE_ZEITZONE
    cleaned = str(tz_name).strip()
    try:
        return ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        if fallback_on_invalid:
            return LOKALE_ZEITZONE
        raise ValueError(f"Ungueltige Zeitzone: {tz_name!r}") from exc


def lokales_datum_in_tz(
    ts: datetime,
    tz_name: Optional[str] = None,
    *,
    fallback_on_invalid: bool = False,
) -> date:
    """Lokales Kalenderdatum eines Zeitstempels in der angegebenen Zeitzone."""
    tz = resolve_zeitzone(tz_name, fallback_on_invalid=fallback_on_invalid)
    return aware(ts).astimezone(tz).date()


def lokales_datum(ts: datetime, tz_name: Optional[str] = None) -> date:
    """Lokales Kalenderdatum (Standard: Europe/Berlin) eines Zeitstempels."""
    return lokales_datum_in_tz(ts, tz_name)


def split_schicht_nach_tag(
    start: datetime,
    ende: datetime,
    tz_name: Optional[str] = None,
    *,
    fallback_on_invalid: bool = False,
) -> List[Tuple[date, datetime, datetime]]:
    """Teilt ein Zeitintervall [start, ende) DST-sicher an lokalen Mitternachtsgrenzen."""
    start_utc = aware(start).astimezone(timezone.utc)
    end_utc = aware(ende).astimezone(timezone.utc)
    if end_utc <= start_utc:
        return []

    tz = resolve_zeitzone(tz_name, fallback_on_invalid=fallback_on_invalid)
    segmente: List[Tuple[date, datetime, datetime]] = []
    cur_utc = start_utc
    while cur_utc < end_utc:
        cur_date = cur_utc.astimezone(tz).date()
        next_midnight_local = datetime.combine(
            cur_date + timedelta(days=1), time(0, 0), tzinfo=tz
        )
        next_midnight_utc = next_midnight_local.astimezone(timezone.utc)
        seg_end_utc = min(end_utc, next_midnight_utc)
        if seg_end_utc <= cur_utc:
            # Guard against pathological tz transitions
            seg_end_utc = end_utc
        segmente.append((cur_date, cur_utc, seg_end_utc))
        cur_utc = seg_end_utc
    return segmente


def paare_schichten(eintraege: Iterable[Any]) -> Tuple[List[Schicht], List[str]]:
    """Paart kommen->gehen FIFO. Ende=None => offene Schicht (keine Anomalie).

    Anomalien: kommen ohne gehen (inkl. kommen-kommen), gehen ohne kommen.
    """
    schichten: List[Schicht] = []
    anomalien: List[str] = []
    offen: Optional[datetime] = None
    for e in sorted(eintraege, key=lambda x: aware(x.timestamp)):
        if e.typ == "kommen":
            if offen is not None:
                anomalien.append(f"kommen_ohne_gehen:{aware(offen).isoformat()}")
            offen = e.timestamp
        elif e.typ == "gehen":
            if offen is None:
                anomalien.append(f"gehen_ohne_kommen:{aware(e.timestamp).isoformat()}")
            else:
                schichten.append((offen, e.timestamp))
                offen = None
    if offen is not None:
        schichten.append((offen, None))
    return schichten, anomalien


def schichten_nach_tag(
    eintraege: Iterable[Any],
    *,
    default_tz: Optional[str] = None,
    fallback_on_invalid: bool = False,
) -> Tuple[Dict[date, List[Schicht]], List[str]]:
    """Paart Schichten und ordnet sie ihrem lokalen Start-Tag (via event_timezone) zu."""
    schichten: List[Tuple[datetime, Optional[datetime], Optional[str]]] = []
    anomalien: List[str] = []
    offen: Optional[Tuple[datetime, Optional[str]]] = None

    for e in sorted(eintraege, key=lambda x: aware(x.timestamp)):
        if e.typ == "kommen":
            if offen is not None:
                anomalien.append(f"kommen_ohne_gehen:{aware(offen[0]).isoformat()}")
            tz_val = getattr(e, "event_timezone", None) or default_tz
            offen = (e.timestamp, tz_val)
        elif e.typ == "gehen":
            if offen is None:
                anomalien.append(f"gehen_ohne_kommen:{aware(e.timestamp).isoformat()}")
            else:
                schichten.append((offen[0], e.timestamp, offen[1]))
                offen = None
    if offen is not None:
        schichten.append((offen[0], None, offen[1]))

    nach_tag: Dict[date, List[Schicht]] = {}
    for start, ende, tz_val in schichten:
        tag = lokales_datum_in_tz(
            start, tz_val, fallback_on_invalid=fallback_on_invalid
        )
        nach_tag.setdefault(tag, []).append((start, ende))
    return nach_tag, anomalien


def paare_pausen(eintraege: Iterable[Any]) -> List[Schicht]:
    """Paart pause_start->pause_ende FIFO. Ende=None => laufende Pause
    (wird beim Clip auf das Schichtfenster zum Schichtende hin geschlossen);
    ein zweiter pause_start ueberschreibt den offenen Start (Union-aequivalent).
    """
    pausen: List[Schicht] = []
    offen: Optional[datetime] = None
    for e in sorted(eintraege, key=lambda x: aware(x.timestamp)):
        if e.typ == "pause_start":
            offen = e.timestamp
        elif e.typ == "pause_ende" and offen is not None:
            pausen.append((offen, e.timestamp))
            offen = None
    if offen is not None:
        pausen.append((offen, None))
    return pausen


def pausen_in_fenster(
    pausen: List[Schicht], fenster_start: datetime, fenster_ende: datetime
) -> List[Tuple[datetime, datetime]]:
    """Clippt Pausen auf das Schichtfenster; offene Pausen enden am Fensterrand."""
    auschnitt: List[Tuple[datetime, datetime]] = []
    for ps, pe in pausen:
        s = max(aware(ps), aware(fenster_start))
        e = aware(fenster_ende) if pe is None else min(aware(pe), aware(fenster_ende))
        if e > s:
            auschnitt.append((s, e))
    return auschnitt


def merge_intervalle(
    intervalle: List[Tuple[datetime, datetime]]
) -> List[Tuple[datetime, datetime]]:
    """Union ueberlappender/angrenzender Intervalle (kein Doppelabzug)."""
    merged: List[List[datetime]] = []
    for s, e in sorted(intervalle):
        if merged and s <= merged[-1][1]:
            if e > merged[-1][1]:
                merged[-1][1] = e
        else:
            merged.append([s, e])
    return [(s, e) for s, e in merged]


def netto_je_schicht(
    schichten: List[Schicht],
    pausen: List[Schicht],
    *,
    offenes_ende: datetime,
) -> List[Tuple[datetime, datetime, float]]:
    """Netto-Arbeitszeit je Schicht.

    Liefert (start, ende, netto_sek) je Schicht. Offene Schichten enden
    an 'offenes_ende' (fuer die ArbZG-Vorpruefung der Referenzzeitpunkt).
    Pausen sind auf das Schichtfenster geclippt und vereinigt - eine Pause
    teilweise ausserhalb der Schicht zaehlt nur anteilig.
    """
    ergebnis: List[Tuple[datetime, datetime, float]] = []
    for start, ende in schichten:
        fenster_ende = ende if ende is not None else offenes_ende
        if fenster_ende <= start:
            continue
        fenster = merge_intervalle(pausen_in_fenster(pausen, start, fenster_ende))
        pause_sek = sum((pe - ps).total_seconds() for ps, pe in fenster)
        brutto_sek = (fenster_ende - start).total_seconds()
        ergebnis.append((start, fenster_ende, max(brutto_sek - pause_sek, 0.0)))
    return ergebnis
