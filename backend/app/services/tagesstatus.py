"""Tagesbewertung fuer die Team-/Kolonnen-Matrix (MS3).

Reine Rechenlogik ohne DB: der Router laedt Eintraege/Antraege/Feiertage,
diese Funktion macht daraus einen Zellstatus. Farbe/Icon sind Sache der
UI — der Server liefert den Status, die Fehlbuchungen, die Hinweise und
die Export-Sperre als Text, damit die Matrix nicht nur ueber Farbe
verstaendlich ist (Barrierefreiheit, Farbsehschwaeche).

Status-Prioritaet (hart, damit zwei Betrachter dieselbe Zelle gleich lesen):
  zukunft > frei > abwesend > fehlt > offen > unvollstaendig > arbzg > vollstaendig
Begruendung: ein fehlender Arbeitstag ist gravierender als eine offene
Schicht; ein ArbZG-Verstoss ist gravierender als ein vollstaendiger Tag.
"""
from datetime import date, datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from app.utils.schichtpaarung import (
    LOKALE_ZEITZONE,
    lokales_datum,
    merge_intervalle,
    netto_je_schicht,
    paare_pausen,
    paare_schichten,
    pausen_in_fenster,
)

MAX_TAGESARBEITSZEIT_REGULAER_SEK = 8 * 3600
MAX_TAGESARBEITSZEIT_AUSNAHME_SEK = 10 * 3600

STATUS_LEGENDE: Dict[str, Dict[str, str]] = {
    "vollstaendig": {
        "label": "Vollständig",
        "ton": "gruen",
        "beschreibung": "Arbeitszeit und Pausen sind gebucht",
    },
    "offen": {
        "label": "Offene Schicht",
        "ton": "blau",
        "beschreibung": "Kommen ohne Gehen",
    },
    "unvollstaendig": {
        "label": "Unvollständig",
        "ton": "orange",
        "beschreibung": "Stempel ohne Gegenstück (z. B. Gehen ohne Kommen)",
    },
    "arbzg": {
        "label": "ArbZG-Verstoß",
        "ton": "rot",
        "beschreibung": "Tageshöchstzeit oder Pausenpflicht verletzt",
    },
    "fehlt": {
        "label": "Fehlbuchung",
        "ton": "rot",
        "beschreibung": "Arbeitstag ohne Stempel und ohne Abwesenheit",
    },
    "abwesend": {
        "label": "Abwesend",
        "ton": "violett",
        "beschreibung": "Urlaub, Krankmeldung oder sonstige Abwesenheit",
    },
    "frei": {
        "label": "Frei",
        "ton": "grau",
        "beschreibung": "Wochenende oder Feiertag",
    },
    "zukunft": {
        "label": "Zukunft",
        "ton": "grau",
        "beschreibung": "Tag liegt nach heute",
    },
}

_ANOMALIE_TEXT = {
    "kommen_ohne_gehen": "Kommen ohne Gehen",
    "gehen_ohne_kommen": "Gehen ohne Kommen",
}


def _pflicht_pause_sek(netto_sek: int) -> int:
    if netto_sek > 9 * 3600:
        return 45 * 60
    if netto_sek > 6 * 3600:
        return 30 * 60
    return 0


def _anomalie_text(anomalie: str) -> str:
    code, _, iso = anomalie.partition(":")
    label = _ANOMALIE_TEXT.get(code, code)
    if not iso:
        return label
    try:
        ts = datetime.fromisoformat(iso)
        return f"{label} um {ts.astimezone(LOKALE_ZEITZONE):%H:%M}"
    except ValueError:
        return label


def bewerte_tag(
    *,
    tag: date,
    heute: date,
    eintraege_des_tages: List[Any],
    eintraege_fuer_pairing: List[Any],
    ist_feiertag: bool = False,
    abwesenheit: Optional[str] = None,
    offene_korrekturen: int = 0,
    jetzt: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Zellstatus fuer einen Mitarbeiter an einem Tag.

    `eintraege_fuer_pairing` enthaelt auch den Vortag (Nachtschicht-Paarung),
    `eintraege_des_tages` nur die Stempel des Tages (Anomalien je Tag).
    """
    jetzt = jetzt or datetime.now(timezone.utc)
    ist_zukunft = tag > heute
    ist_wochenende = tag.weekday() >= 5

    schichten, anomalien = paare_schichten(eintraege_fuer_pairing)
    pausen = paare_pausen(eintraege_fuer_pairing)
    pausen_offen = [ps for ps, pe in pausen if pe is None]

    netto_sekunden = 0.0
    pausen_sekunden = 0.0
    offene_schicht = any(
        ende is None and lokales_datum(start) == tag for start, ende in schichten
    )
    for start, ende, netto_sek in netto_je_schicht(
        schichten, pausen, offenes_ende=jetzt
    ):
        if lokales_datum(start) != tag:
            continue
        netto_sekunden += netto_sek
        fenster = merge_intervalle(pausen_in_fenster(pausen, start, ende or jetzt))
        pausen_sekunden += sum((pe - ps).total_seconds() for ps, pe in fenster)

    fehlbuchungen: List[str] = []
    for anomalie in anomalien:
        _, _, iso = anomalie.partition(":")
        if not iso:
            continue
        try:
            ts = datetime.fromisoformat(iso)
        except ValueError:
            continue
        if lokales_datum(ts) == tag:
            fehlbuchungen.append(_anomalie_text(anomalie))

    hinweise: List[str] = []
    if offene_schicht and not ist_zukunft:
        fehlbuchungen.append("Offene Schicht (Kommen ohne Gehen)")
    if any(lokales_datum(ps) == tag for ps in pausen_offen):
        fehlbuchungen.append("Laufende Pause (Pause-Start ohne Pause-Ende)")

    if netto_sekunden > MAX_TAGESARBEITSZEIT_AUSNAHME_SEK:
        arbzg_verstoss = True
        hinweise.append(
            f"{netto_sekunden / 3600:.1f}h netto überschreiten die 10-Stunden-Grenze (ArbZG §3)"
        )
    elif netto_sekunden > MAX_TAGESARBEITSZEIT_REGULAER_SEK:
        arbzg_verstoss = False
        hinweise.append(
            f"{netto_sekunden / 3600:.1f}h netto über 8h (Ausgleichspflicht, ArbZG §3)"
        )
    else:
        arbzg_verstoss = False

    pflicht = _pflicht_pause_sek(int(netto_sekunden))
    if pflicht > 0 and pausen_sekunden < pflicht:
        arbzg_verstoss = True
        hinweise.append(
            f"Pause {int(pausen_sekunden // 60)} Min, vorgeschrieben "
            f"{pflicht // 60} Min (ArbZG §4)"
        )

    # --- Status bestimmen (Prioritaet siehe Modul-Docstring) ---
    if ist_zukunft:
        status = "zukunft"
    elif not eintraege_des_tages and abwesenheit:
        status = "abwesend"
    elif not eintraege_des_tages and (ist_wochenende or ist_feiertag):
        status = "frei"
    elif not eintraege_des_tages:
        status = "fehlt"
    elif offene_schicht:
        status = "offen"
    elif fehlbuchungen:
        status = "unvollstaendig"
    elif arbzg_verstoss:
        status = "arbzg"
    else:
        status = "vollstaendig"

    if status == "fehlt":
        fehlbuchungen.append("Arbeitstag ohne Stempel und ohne Abwesenheit")
    if status == "abwesend" and abwesenheit:
        hinweise.append(f"Abwesenheit: {abwesenheit}")
    if ist_feiertag:
        hinweise.append("Feiertag")

    export_gesperrt = offene_korrekturen > 0
    return {
        "status": status,
        "netto_sekunden": int(netto_sekunden),
        "pausen_sekunden": int(pausen_sekunden),
        "fehlbuchungen": fehlbuchungen,
        "hinweise": hinweise,
        "export_gesperrt": export_gesperrt,
        "export_sperre_grund": (
            "Offener Korrekturantrag zu einem Eintrag des Tages"
            if export_gesperrt
            else None
        ),
        "korrektur_offen": offene_korrekturen,
    }


def abwesenheit_fuer_tag(antraege: Iterable[Any], tag: date) -> Optional[str]:
    """Urlaub/Krank/Gleitzeit, das den Tag abdeckt (genehmigt oder Anzeige)."""
    for antrag in antraege:
        status = getattr(antrag, "status", None)
        if status not in ("genehmigt", "angezeigt"):
            continue
        von = getattr(antrag, "von_datum", None)
        bis = getattr(antrag, "bis_datum", None)
        if von is None or bis is None:
            continue
        if von <= tag <= bis:
            return str(getattr(antrag, "typ", "abwesend"))
    return None
