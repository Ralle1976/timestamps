"""Anomalie-Regeln der Audit-Forensik: rein, deterministisch, ohne Datenbank.

Jede Regel liest ein Ereignis und einen Kontext (Festschreibungen, Schwellen)
und haengt hoechstens eine Anomalie an. Die Regeln liefern Hinweise, keine
Beweise: ein Nachtstempel kann eine legale Nachtschicht sein. Darum tragen
Anomalien einen Grad und stehen die Schwellen in der Antwort.

Zeitachse ist fuer alle Ereignisse die Erfassungszeit (wann die Zeile
geschrieben wurde). Ein nachtraeglich erfasster Stempel steht damit im
Zeitraum seiner Erfassung - genau dort, wo eine Pruefung ihn sucht.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from app.utils.schichtpaarung import LOKALE_ZEITZONE

# (mitarbeiter_id, jahr, monat) -> festgeschrieben_am der Lohn-Stufe
Festschreibungen = Dict[Tuple[UUID, int, int], datetime]

SCHWELLEN: Dict[str, int] = {
    "rueckwirkend_tage": 31,
    "spaet_erfasst_stunden": 72,
    "drift_standard_sec": 300,
    "nachtstempel_von_stunde": 23,
    "nachtstempel_bis_stunde": 4,
    "haeufung_storno_anzahl": 3,
    "haeufung_storno_minuten": 60,
    "haeufung_korrekturen_anzahl": 5,
}

# Ereignisse, deren Nachtraeglichkeit einen bereits festgeschriebenen Monat beruehrt
_LOHN_RELEVANT = frozenset(
    {"stempel", "storno", "entscheidung", "satz", "zeitmodell", "konto", "aenderung"}
)
# Ereignisse mit Wirkungsdatum, das weit vor der Erfassung liegen kann
_RUECKWIRKEND = frozenset({"satz", "zeitmodell", "konto"})
_GRAD_FOLGE = {"hoch": 0, "mittel": 1, "niedrig": 2}
_MONATE = (
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
)


@dataclass
class Anomalie:
    code: str
    grad: str
    text: str


@dataclass
class Ereignis:
    id: str
    typ: str
    zeitpunkt: datetime
    titel: str
    mitarbeiter_id: Optional[UUID] = None
    akteur_id: Optional[UUID] = None
    wirksam_ab: Optional[date] = None
    details: Dict[str, str] = field(default_factory=dict)
    anomalien: List[Anomalie] = field(default_factory=list)
    mitarbeiter_name: Optional[str] = None
    akteur_name: Optional[str] = None
    # Regel-Eingaben, die nicht in die Antwort gehen
    stempelzeit: Optional[datetime] = None
    herkunft: Optional[str] = None
    drift_sec: Optional[int] = None


def als_utc(zeitpunkt: datetime) -> datetime:
    """Die Datenbank liefert Zeitzonen-bewusste Zeiten; naive gelten als UTC."""
    return zeitpunkt if zeitpunkt.tzinfo else zeitpunkt.replace(tzinfo=timezone.utc)


def lokal(zeitpunkt: datetime) -> datetime:
    return als_utc(zeitpunkt).astimezone(LOKALE_ZEITZONE)


def format_zeit(zeitpunkt: datetime) -> str:
    return lokal(zeitpunkt).strftime("%d.%m.%Y %H:%M")


def format_tag(tag: date) -> str:
    return tag.strftime("%d.%m.%Y")


def ist_nachtstempel(stempelzeit: datetime) -> bool:
    stunde = lokal(stempelzeit).hour
    return (
        stunde >= SCHWELLEN["nachtstempel_von_stunde"]
        or stunde < SCHWELLEN["nachtstempel_bis_stunde"]
    )


def _nach_festgeschreibung(
    ereignis: Ereignis, sperren: Festschreibungen
) -> Optional[Anomalie]:
    if (
        ereignis.typ not in _LOHN_RELEVANT
        or ereignis.mitarbeiter_id is None
        or ereignis.wirksam_ab is None
    ):
        return None
    schluessel = (ereignis.mitarbeiter_id, ereignis.wirksam_ab.year, ereignis.wirksam_ab.month)
    sperre = sperren.get(schluessel)
    if sperre is None or als_utc(sperre) >= als_utc(ereignis.zeitpunkt):
        return None
    return Anomalie(
        "NACH_FESTSCHREIBUNG",
        "hoch",
        f"Wirksam ab {format_tag(ereignis.wirksam_ab)}, der Monat wurde am "
        f"{format_zeit(sperre)} festgeschrieben - danach erfasst.",
    )


def _rueckwirkend(ereignis: Ereignis) -> Optional[Anomalie]:
    if ereignis.typ not in _RUECKWIRKEND or ereignis.wirksam_ab is None:
        return None
    tage = (lokal(ereignis.zeitpunkt).date() - ereignis.wirksam_ab).days
    if tage <= SCHWELLEN["rueckwirkend_tage"]:
        return None
    return Anomalie(
        "RUECKWIRKEND",
        "mittel",
        f"Wirksam ab {format_tag(ereignis.wirksam_ab)}, erst {tage} Tage danach erfasst.",
    )


def _spaet_erfasst(ereignis: Ereignis) -> Optional[Anomalie]:
    if (
        ereignis.typ != "stempel"
        or ereignis.herkunft != "manuell"
        or ereignis.stempelzeit is None
    ):
        return None
    stunden = (
        als_utc(ereignis.zeitpunkt) - als_utc(ereignis.stempelzeit)
    ).total_seconds() / 3600
    if stunden <= SCHWELLEN["spaet_erfasst_stunden"]:
        return None
    # ueber 72 Stunden sind immer mindestens drei Tage
    tage = int(stunden // 24)
    return Anomalie(
        "SPAET_ERFASST",
        "mittel",
        f"Stempelzeit {format_zeit(ereignis.stempelzeit)}, erst {tage} Tage spaeter erfasst.",
    )


def _drift_spitze(ereignis: Ereignis, drift_schwelle: int) -> Optional[Anomalie]:
    if ereignis.typ != "stempel" or ereignis.drift_sec is None:
        return None
    if abs(ereignis.drift_sec) < drift_schwelle:
        return None
    return Anomalie(
        "DRIFT_SPITZE",
        "mittel",
        f"Geraete-Uhr {ereignis.drift_sec:+d} Sekunden neben der Serverzeit "
        f"(Schwelle {drift_schwelle} s).",
    )


def _nachtstempel(ereignis: Ereignis) -> Optional[Anomalie]:
    if (
        ereignis.typ != "stempel"
        or ereignis.stempelzeit is None
        or not ist_nachtstempel(ereignis.stempelzeit)
    ):
        return None
    uhrzeit = lokal(ereignis.stempelzeit).strftime("%H:%M")
    return Anomalie(
        "NACHTSTEMPEL",
        "niedrig",
        f"Stempel um {uhrzeit} Uhr (zwischen 23 und 4 Uhr).",
    )


def _eigenentscheid(ereignis: Ereignis) -> Optional[Anomalie]:
    if (
        ereignis.typ != "entscheidung"
        or ereignis.akteur_id is None
        or ereignis.akteur_id != ereignis.mitarbeiter_id
    ):
        return None
    return Anomalie(
        "EIGENENTSCHEID", "hoch", "Der eigene Korrekturantrag wurde selbst entschieden."
    )


def pruefe_einzeln(
    ereignis: Ereignis, sperren: Festschreibungen, drift_schwelle: int
) -> None:
    """Alle Regeln ohne Bezug zu anderen Ereignissen."""
    funde = (
        _nach_festgeschreibung(ereignis, sperren),
        _rueckwirkend(ereignis),
        _spaet_erfasst(ereignis),
        _drift_spitze(ereignis, drift_schwelle),
        _nachtstempel(ereignis),
        _eigenentscheid(ereignis),
    )
    for fund in funde:
        if fund is not None:
            _fuege_hinzu(ereignis, fund)


def _fuege_hinzu(ereignis: Ereignis, fund: Anomalie) -> None:
    """Anomalie anfuegen; hoch zuerst, damit die UI den wichtigsten Fund nennt."""
    ereignis.anomalien.append(fund)
    ereignis.anomalien.sort(key=lambda e: _GRAD_FOLGE[e.grad])


def pruefe_haeufung(ereignisse: List[Ereignis]) -> None:
    """Regeln ueber mehrere Ereignisse: Storno-Serien und Korrektur-Haeufung."""
    je_akteur: Dict[UUID, List[Ereignis]] = defaultdict(list)
    for ereignis in ereignisse:
        if ereignis.typ == "storno" and ereignis.akteur_id is not None:
            je_akteur[ereignis.akteur_id].append(ereignis)
    for gruppe in je_akteur.values():
        gruppe.sort(key=lambda e: als_utc(e.zeitpunkt))
        _markiere_storno_serie(gruppe)

    je_monat: Dict[Tuple[UUID, int, int], List[Ereignis]] = defaultdict(list)
    for ereignis in ereignisse:
        if ereignis.typ == "korrektur" and ereignis.mitarbeiter_id is not None:
            monat = lokal(ereignis.zeitpunkt)
            je_monat[(ereignis.mitarbeiter_id, monat.year, monat.month)].append(ereignis)
    for (_, jahr, monat), gruppe in je_monat.items():
        if len(gruppe) < SCHWELLEN["haeufung_korrekturen_anzahl"]:
            continue
        text = (
            f"{len(gruppe)} Korrekturantraege fuer diese Person "
            f"im {_MONATE[monat - 1]} {jahr}."
        )
        for ereignis in gruppe:
            _fuege_hinzu(ereignis, Anomalie("HAEUFUNG_KORREKTUREN", "mittel", text))


def _markiere_storno_serie(gruppe: List[Ereignis]) -> None:
    """Stornos desselben Akteurs in einem gleitenden Fenster; jede Serie
    zaehlt als ein Block, damit alle ihre Ereignisse dieselbe Zahl nennen.
    Eine Kette laenger als das Fenster bleibt ein Block, zwei Serien mit
    Luecke dazwischen werden getrennt gezaehlt."""
    anzahl = SCHWELLEN["haeufung_storno_anzahl"]
    fenster = timedelta(minutes=SCHWELLEN["haeufung_storno_minuten"])
    zeiten = [als_utc(e.zeitpunkt) for e in gruppe]
    in_serie = [False] * len(gruppe)
    start = 0
    for ende, zeit in enumerate(zeiten):
        while zeit - zeiten[start] > fenster:
            start += 1
        if ende - start + 1 >= anzahl:
            for i in range(start, ende + 1):
                in_serie[i] = True
    i = 0
    while i < len(gruppe):
        if not in_serie[i]:
            i += 1
            continue
        block = i + 1
        while block < len(gruppe) and in_serie[block] and zeiten[block] - zeiten[block - 1] <= fenster:
            block += 1
        text = f"{block - i} Stornos desselben Akteurs {_spanne_text(zeiten[block - 1] - zeiten[i])}."
        for ereignis in gruppe[i:block]:
            _fuege_hinzu(ereignis, Anomalie("HAEUFUNG_STORNO", "mittel", text))
        i = block


def _spanne_text(spanne: timedelta) -> str:
    """Die tatsaechliche Spanne der Serie, nicht das Suchfenster."""
    minuten = spanne.total_seconds() // 60
    if minuten == 0:
        return "zur gleichen Zeit" if not spanne else "innerhalb einer Minute"
    return f"innerhalb von {int(minuten)} Minuten"


def schwellen_fuer_antwort(drift_schwelle: int) -> Dict[str, int]:
    return {**SCHWELLEN, "drift_sec": drift_schwelle}
