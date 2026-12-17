"""
TimeStamps Backend - Planungstafel: Wegezeit- und Ueberlappungsregel (Planer 2.0)

Zwei nicht stornierte/abgesagte Einsaetze derselben Ressource, gleicher
Tag, verschiedener Auftrag, VERSCHIEDENER Slot:
- Luecke (Start des spaeteren minus Ende des frueheren) unter der
  erforderlichen Luecke -> wegezeit, hart: false (Hinweis).
- Luecke < 0 (Zeiten ueberlappen sich) -> doppelbelegung, hart: true.
Die erforderliche Luecke ist immer mindestens der Mindestpuffer (Ruest-
und Umladezeit). Haben beide Auftraege einen Standort-Pin, kommt die
Fahrzeit nach Luftlinie dazu (wegezeit_service); ohne Koordinaten gilt
weiterhin nur der Puffer.
Gleicher Slot bleibt der bestehenden slot-basierten Doppelbelegungs-Regel
ueberlassen, gleicher Auftrag erzeugt nichts. Reine Funktionen ohne
DB-Zugriff. Die Luecke wird in Minuten relativ zum Einsatz-Tag gerechnet;
ein Nacht-Einsatz (22-06) endet damit am Folgetag 06:00.
"""
from datetime import time, timedelta
from typing import List, Mapping, Optional, Sequence, Tuple
from uuid import UUID

from app.services.wegezeit_service import (
    STANDARD_MINDESTPUFFER_MIN, erforderliche_luecke_minuten,
)

# (lat, lng) je Auftrag - Primaerpunkt des Auftrags (Repo: list_primare_standorte)
Standorte = Mapping[UUID, tuple]

# Slot-Standardzeiten (Start, Ende); nacht kreuzt Mitternacht
SLOT_ZEITEN = {
    "frueh": (time(6, 0), time(14, 0)),
    "tag": (time(8, 0), time(17, 0)),
    "spaet": (time(14, 0), time(22, 0)),
    "nacht": (time(22, 0), time(6, 0)),
}


def _start_minuten(einsatz) -> int:
    zeit = getattr(einsatz, "start_zeit", None) or SLOT_ZEITEN.get(einsatz.slot, SLOT_ZEITEN["tag"])[0]
    return zeit.hour * 60 + zeit.minute


def _ende_minuten(einsatz) -> int:
    zeit = getattr(einsatz, "end_zeit", None) or SLOT_ZEITEN.get(einsatz.slot, SLOT_ZEITEN["tag"])[1]
    minuten = zeit.hour * 60 + zeit.minute
    if minuten < _start_minuten(einsatz):
        minuten += 24 * 60  # Ende ueber Mitternacht (z. B. nacht 22-06)
    return minuten


def _luecke_minuten(frueher, spaeter) -> int:
    """Start des spaeteren minus Ende des frueheren, in Minuten."""
    tage = (spaeter.datum - frueher.datum).days * 24 * 60
    return tage + _start_minuten(spaeter) - _ende_minuten(frueher)


def _ist_aktiv(einsatz) -> bool:
    return (
        getattr(einsatz, "is_storniert", False) is not True
        and getattr(einsatz, "status", None) != "abgesagt"
        and getattr(einsatz, "auftrag_id", None) is not None
    )


def _erforderliche_luecke(
    frueher, spaeter, standorte: Optional[Standorte],
) -> int:
    """Mindestluecke fuer das Paar: der Puffer - plus Fahrzeit, sobald beide
    Auftraege einen Standort-Pin haben."""
    pins = standorte or {}
    von, nach = pins.get(frueher.auftrag_id), pins.get(spaeter.auftrag_id)
    if von is None or nach is None:
        return STANDARD_MINDESTPUFFER_MIN
    return erforderliche_luecke_minuten(*von, *nach)


def _paar_konflikt(
    frueher, spaeter, standorte: Optional[Standorte] = None,
) -> Optional[Tuple[str, str]]:
    """(typ, text) fuer ein Einsatz-Paar, None wenn keine Regel greift."""
    if frueher.auftrag_id == spaeter.auftrag_id or frueher.slot == spaeter.slot:
        return None
    luecke = _luecke_minuten(frueher, spaeter)
    if luecke < 0:
        return ("doppelbelegung", (
            "Zeiten überschneiden sich mit einem anderen Einsatz "
            "(verschiedener Slot)"
        ))
    erforderlich = _erforderliche_luecke(frueher, spaeter, standorte)
    if luecke >= erforderlich:
        return None
    if erforderlich == STANDARD_MINDESTPUFFER_MIN:
        return ("wegezeit", (
            f"Wegezeit: nur {luecke} min Lücke zwischen zwei Aufträgen "
            f"(Puffer {erforderlich} min)"
        ))
    return ("wegezeit", (
        f"Wegezeit: nur {luecke} min Lücke zwischen zwei Aufträgen "
        f"(Fahrt ca. {erforderlich} min)"
    ))


def pruefe_zeitkonflikte(
    einsaetze: Sequence, standorte: Optional[Standorte] = None,
) -> List[Tuple[object, str, str]]:
    """Konflikte einer Ressource (Board): je Paarung wird der spaetere
    Einsatz mit (typ, text) gemeldet — wegezeit weich, Ueberlappung hart."""
    aktiv = sorted(
        (e for e in einsaetze if _ist_aktiv(e)),
        key=lambda e: (e.datum, _start_minuten(e)),
    )
    konflikte: List[Tuple[object, str, str]] = []
    gemeldet = set()
    for i, frueher in enumerate(aktiv):
        for spaeter in aktiv[i + 1:]:
            paar = _paar_konflikt(frueher, spaeter, standorte)
            if paar is None:
                continue
            schluessel = (id(spaeter), paar[0])
            if schluessel not in gemeldet:
                gemeldet.add(schluessel)
                konflikte.append((spaeter, paar[0], paar[1]))
    return konflikte


RUHEZEIT_MINUTEN = 11 * 60


def ruhezeit_verletzt(datum, slot: str, vortag_einsaetze: Sequence, start_zeit=None) -> bool:
    """Ruhezeit < 11 h zwischen einem Einsatz am Vortag derselben
    Ressource und dem Slot. Ende ist die echte end_zeit, sonst das
    Slot-Standardende — beide Male gezaehlt vom Vortag, der Slot-Start
    vom Zieltag, deshalb liegt ein Tag dazwischen. Mit start_zeit zaehlt
    der echte Start des Einsatzes — ein frueher Beginn verkuerzt die Ruhezeit."""
    vortag = datum - timedelta(days=1)
    beginn = start_zeit or SLOT_ZEITEN.get(slot, SLOT_ZEITEN["tag"])[0]
    ziel_start = beginn.hour * 60 + beginn.minute
    for einsatz in vortag_einsaetze:
        if (
            einsatz.datum != vortag or einsatz.status == "abgesagt"
            or getattr(einsatz, "is_storniert", False) is True
        ):
            continue
        if ziel_start + 24 * 60 - _ende_minuten(einsatz) < RUHEZEIT_MINUTEN:
            return True
    return False


def pruefe_zeitkonflikt_fuer(
    kandidat, andere: Sequence, standorte: Optional[Standorte] = None,
) -> Optional[Tuple[str, str]]:
    """(typ, text) fuer EINEN Kandidat-Einsatz gegen beliebige andere
    Einsaetze derselben Ressource (Batch-Zuweisung); None = kein Konflikt."""
    if not _ist_aktiv(kandidat):
        return None
    for anderer in andere:
        if not _ist_aktiv(anderer):
            continue
        if (kandidat.datum, _start_minuten(kandidat)) <= (anderer.datum, _start_minuten(anderer)):
            paar = _paar_konflikt(kandidat, anderer, standorte)
        else:
            paar = _paar_konflikt(anderer, kandidat, standorte)
        if paar is not None:
            return paar
    return None
