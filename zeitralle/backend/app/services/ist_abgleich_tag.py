"""
TimeStamps Backend - Ist-Abgleich: reine Tag-/Paarungslogik (D1)

Kommen/gehen-Paarung (FIFO), Pausen-Union mit Clip auf die Schichtfenster
und die Tagesbewertung — alles ohne DB-Zugriff, direkt testbar.

Regeln:
- Nachtschichten gehören dem lokalen Start-Tag der Schicht (Europe/Berlin).
- Anomalien (kommen ohne gehen, gehen ohne kommen) werden als Strings
  zurückgegeben, blockieren die Berechnung nicht.
- Die Netto-Dauer wird je Schicht EINMALIG dauer-basiert gerundet
  (berechne_arbeitsdauer aus app.utils.rundung — D2-Konsument).
- Offene Schichten (kommen ohne gehen am Datenende) zählen mit Dauer 0.
"""
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from app.utils.schichtpaarung import (  # noqa: F401 — Vertrag des Moduls
    LOKALE_ZEITZONE,
    aware,
    lokales_datum,
    lokales_datum_in_tz,
    merge_intervalle,
    paare_pausen,
    paare_schichten,
    pausen_in_fenster,
    resolve_zeitzone,
    schichten_nach_tag,
    split_schicht_nach_tag,
)
from app.utils.rundung import RundungsTyp, rundung_service
from app.utils.zeitfenster import (  # noqa: F401 — Vertrag des Moduls
    lokale_mitternacht,
    tageszeitraum,
)


def berechne_tag(
    *,
    schichten: List[Tuple[datetime, Optional[datetime]]],
    pausen: List[Tuple[datetime, Optional[datetime]]],
    rundung: RundungsTyp,
) -> Dict[str, Any]:
    """Tag-Werte für arbeitstag aus den Schichten/Pausen eines Tags.

    Nur abgeschlossene Schichten zählen in die Dauern; die erste Schicht
    (auch offen) wird als schicht_start/schicht_ende geführt, der Rest in
    weitere_schichten. Netto wird je Schicht einmalig gerundet, dann summiert.
    """
    geschlossen = [(s, e) for s, e in schichten if e is not None]
    brutto_sek = int(sum((e - s).total_seconds() for s, e in geschlossen))

    pausen_fenster: List[Tuple[datetime, datetime]] = []
    netto_gerundet_sek = 0
    for s, e in geschlossen:
        fenster = merge_intervalle(pausen_in_fenster(pausen, s, e))
        pausen_fenster.extend(fenster)
        netto_gerundet_sek += int(
            rundung_service.berechne_arbeitsdauer(s, e, fenster, rundung).total_seconds()
        )
    pausen_sek = int(sum((e - s).total_seconds() for s, e in pausen_fenster))
    netto_sek = max(brutto_sek - pausen_sek, 0)

    def _iso(ts: Optional[datetime]) -> Optional[str]:
        return aware(ts).isoformat() if ts is not None else None

    return {
        # Timestamp-Spalten brauchen datetime-Objekte (asyncpg), keine ISO-Strings
        "schicht_start": aware(schichten[0][0]) if schichten else None,
        "schicht_ende": aware(schichten[0][1]) if schichten and schichten[0][1] is not None else None,
        "weitere_schichten": [
            {"start": _iso(s), "ende": _iso(e)} for s, e in schichten[1:]
        ] or None,
        "pausen": [{"start": _iso(s), "ende": _iso(e)} for s, e in pausen_fenster] or None,
        "brutto_sek": brutto_sek,
        "pausen_sek": pausen_sek,
        "netto_sek": netto_sek,
        "netto_gerundet_sek": netto_gerundet_sek,
    }


def berechne_tages_anteile_nach_tz(
    *,
    schichten: List[Tuple[datetime, Optional[datetime]]],
    pausen: List[Tuple[datetime, Optional[datetime]]],
    event_timezone: Optional[str] = None,
) -> Dict[date, Dict[str, int]]:
    """Teilt geschlossene Schichten & Pausen DST-sicher an Mitternacht in event_timezone."""
    anteile: Dict[date, Dict[str, int]] = {}
    for start, ende in schichten:
        if ende is None or aware(ende) <= aware(start):
            continue
        for tag, seg_s, seg_e in split_schicht_nach_tag(start, ende, event_timezone):
            brutto = int((seg_e - seg_s).total_seconds())
            seg_pausen = merge_intervalle(pausen_in_fenster(pausen, seg_s, seg_e))
            pausen_sek = int(sum((pe - ps).total_seconds() for ps, pe in seg_pausen))
            netto = max(brutto - pausen_sek, 0)
            bucket = anteile.setdefault(tag, {"brutto_sek": 0, "pausen_sek": 0, "netto_sek": 0})
            bucket["brutto_sek"] += brutto
            bucket["pausen_sek"] += pausen_sek
            bucket["netto_sek"] += netto
    return anteile
