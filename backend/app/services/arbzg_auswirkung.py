"""ArbZG-Auswirkung einer Nachkorrektur (reine Rechenlogik, MS3).

Die Sachbearbeiter-Inbox muss zeigen, was eine Korrektur fuer §3 (Höchst-
arbeitszeit), §4 (Pausen) und §5 (Ruhezeit) bedeutet — VOR der Freigabe.
Deshalb liegt die Bewertung hier als DB-freie Funktion: dieselben Paarungs-
regeln wie im Ist-Abgleich (app.utils.schichtpaarung), damit Korrektur-
Vorschau und Abrechnung nicht auseinanderlaufen.

Grenzen der Aussage (bewusst dokumentiert):
- Nur der betroffene lokale Tag plus das Ende der Vortagsschicht werden
  betrachtet; eine §5-Pruefung ueber mehrere Tage ist nicht Teil der Vorschau.
- „Verstoss" heisst: eine gesetzliche Grenze ist nach der Korrektur
  ueberschritten. „Hinweis": zulaessig, aber dokumentationspflichtig
  (z. B. §3 zwischen 8 und 10 Stunden).
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Iterable, List, Optional, Tuple

from app.utils.schichtpaarung import (
    LOKALE_ZEITZONE,
    lokales_datum,
    merge_intervalle,
    paare_pausen,
    paare_schichten,
    pausen_in_fenster,
)

MAX_TAGESARBEITSZEIT_REGULAER_SEK = 8 * 3600
MAX_TAGESARBEITSZEIT_AUSNAHME_SEK = 10 * 3600
MIN_RUHEZEIT_SEK = 11 * 3600
MIN_PAUSE_AB_6H_SEK = 30 * 60
MIN_PAUSE_AB_9H_SEK = 45 * 60

ARBEITSAUFNAHME_TYPEN = ("kommen", "dienstgang")


@dataclass(frozen=True)
class TagesWert:
    """Netto-Arbeitszeit und Pausen eines lokalen Kalendertags."""

    netto_sekunden: int
    pausen_sekunden: int

    @property
    def netto_stunden(self) -> float:
        return round(self.netto_sekunden / 3600, 2)

    @property
    def pausen_minuten(self) -> int:
        return self.pausen_sekunden // 60


def tagessummen(entries: Iterable[Any], tag: date) -> TagesWert:
    """Netto/Pausen der Schichten, die am lokalen Tag `tag` beginnen.

    Pausen werden - wie im Ist-Abgleich - auf das Schichtfenster geclippt
    und ueberlappende Intervalle vereinigt (kein Doppelabzug).
    """
    eintraege = list(entries)
    schichten, _ = paare_schichten(eintraege)
    pausen = paare_pausen(eintraege)

    netto = 0.0
    pausen_sekunden = 0.0
    for start, ende in schichten:
        if ende is None:
            continue
        if lokales_datum(start) != tag:
            continue
        fenster = merge_intervalle(pausen_in_fenster(pausen, start, ende))
        pause_sek = sum((pe - ps).total_seconds() for ps, pe in fenster)
        pausen_sekunden += pause_sek
        netto += max((ende - start).total_seconds() - pause_sek, 0)
    return TagesWert(int(netto), int(pausen_sekunden))


def _pflicht_pause_sek(netto_sek: int) -> int:
    """ArbZG §4: 30 Min ab mehr als 6h, 45 Min ab mehr als 9h Arbeit."""
    if netto_sek > 9 * 3600:
        return MIN_PAUSE_AB_9H_SEK
    if netto_sek > 6 * 3600:
        return MIN_PAUSE_AB_6H_SEK
    return 0


def _regel_nr(nummer: str) -> str:
    return f"ArbZG_{nummer}"


def _bewerte_tag(
    wert: TagesWert,
    *,
    prefix: str,
) -> Tuple[str, List[str], List[str]]:
    """(schweregrad, regeln, hinweise) fuer einen Tageswert."""
    regeln: List[str] = []
    hinweise: List[str] = []
    schweregrad = "ok"

    if wert.netto_sekunden > MAX_TAGESARBEITSZEIT_AUSNAHME_SEK:
        schweregrad = "verstoss"
        regeln.append(_regel_nr("3_Hoechstarbeitszeit"))
        hinweise.append(
            f"{prefix}: {wert.netto_stunden:.1f}h netto ueberschreiten die "
            "10-Stunden-Grenze des ArbZG §3."
        )
    elif wert.netto_sekunden > MAX_TAGESARBEITSZEIT_REGULAER_SEK:
        schweregrad = "hinweis" if schweregrad == "ok" else schweregrad
        regeln.append(_regel_nr("3_Ausgleichspflicht"))
        hinweise.append(
            f"{prefix}: {wert.netto_stunden:.1f}h netto liegen ueber 8h — "
            "zulaessig nur mit Ausgleich innerhalb von 6 Monaten (ArbZG §3)."
        )

    pflicht = _pflicht_pause_sek(wert.netto_sekunden)
    if pflicht > 0 and wert.pausen_sekunden < pflicht:
        schweregrad = "verstoss"
        regeln.append(_regel_nr("4_Pausenpflicht"))
        fehlend = (pflicht - wert.pausen_sekunden) // 60
        hinweise.append(
            f"{prefix}: Pause {wert.pausen_minuten} Min, vorgeschrieben sind "
            f"{pflicht // 60} Min (ArbZG §4) — es fehlen {fehlend} Min."
        )

    return schweregrad, regeln, hinweise


def _ruhezeit_verstoss(
    *,
    neuer_arbeitsbeginn: Optional[datetime],
    letztes_schichtende_vortag: Optional[datetime],
) -> Optional[str]:
    """§5: mindestens 11h zwischen Schichtende und naechster Arbeitsaufnahme."""
    if neuer_arbeitsbeginn is None or letztes_schichtende_vortag is None:
        return None
    if neuer_arbeitsbeginn.tzinfo is None:
        neuer_arbeitsbeginn = neuer_arbeitsbeginn.replace(tzinfo=LOKALE_ZEITZONE)
    if letztes_schichtende_vortag.tzinfo is None:
        letztes_schichtende_vortag = letztes_schichtende_vortag.replace(
            tzinfo=LOKALE_ZEITZONE
        )
    ruhezeit = (neuer_arbeitsbeginn - letztes_schichtende_vortag).total_seconds()
    if ruhezeit < MIN_RUHEZEIT_SEK:
        frei_ab = letztes_schichtende_vortag + timedelta(seconds=MIN_RUHEZEIT_SEK)
        return (
            "ArbZG §5: Die 11-Stunden-Ruhezeit ist nach der Korrektur "
            f"unterschritten (Arbeitsbeginn {neuer_arbeitsbeginn:%d.%m.%Y %H:%M}, "
            f"Ruhezeit erst ab {frei_ab:%d.%m.%Y %H:%M})."
        )
    return None


def arbzg_auswirkung(
    *,
    tag: date,
    vorher: Iterable[Any],
    nachher: Iterable[Any],
    letztes_schichtende_vortag: Optional[datetime] = None,
    neuer_arbeitsbeginn: Optional[datetime] = None,
) -> dict:
    """Vergleich der Tagesbewertung vor/nach der Korrektur.

    `vorher`/`nachher` sind die Zeiteintraege des betroffenen lokalen Tages
    (jeweils inklusive bzw. exklusive des ersetzten Eintrags).
    """
    vorher_wert = tagessummen(vorher, tag)
    nachher_wert = tagessummen(nachher, tag)

    vorher_schweregrad, regeln, hinweise = _bewerte_tag(vorher_wert, prefix="Vorher")
    nachher_schwere, nachher_regeln, nachher_hinweise = _bewerte_tag(
        nachher_wert, prefix="Nachher"
    )

    # Die Vorschau bewertet den Zustand NACH der Korrektur (das ist die
    # Entscheidungsgrundlage); ob der Antrag einen bestehenden Verstoss
    # behebt oder erst erzeugt, bleibt als vorher_schweregrad sichtbar.
    end_schwere = nachher_schwere
    end_regeln = sorted(set(nachher_regeln))
    end_hinweise = hinweise + [h for h in nachher_hinweise if h not in hinweise]

    ruhezeit = _ruhezeit_verstoss(
        neuer_arbeitsbeginn=neuer_arbeitsbeginn,
        letztes_schichtende_vortag=letztes_schichtende_vortag,
    )
    if ruhezeit:
        end_schwere = "verstoss"
        end_regeln = sorted(set(end_regeln) | {_regel_nr("5_Ruhezeit")})
        end_hinweise.append(ruhezeit)

    return {
        "schweregrad": end_schwere,
        "vorher_schweregrad": vorher_schweregrad,
        "vorher": {
            "netto_stunden": vorher_wert.netto_stunden,
            "pausen_minuten": vorher_wert.pausen_minuten,
            "max_ueberschreitung": vorher_wert.netto_sekunden
            > MAX_TAGESARBEITSZEIT_REGULAER_SEK,
            "pausen_pflicht_minuten": _pflicht_pause_sek(
                vorher_wert.netto_sekunden
            )
            // 60,
            "pausen_fehlbetrag_minuten": max(
                _pflicht_pause_sek(vorher_wert.netto_sekunden)
                - vorher_wert.pausen_sekunden,
                0,
            )
            // 60,
        },
        "nachher": {
            "netto_stunden": nachher_wert.netto_stunden,
            "pausen_minuten": nachher_wert.pausen_minuten,
            "max_ueberschreitung": nachher_wert.netto_sekunden
            > MAX_TAGESARBEITSZEIT_REGULAER_SEK,
            "pausen_pflicht_minuten": _pflicht_pause_sek(
                nachher_wert.netto_sekunden
            )
            // 60,
            "pausen_fehlbetrag_minuten": max(
                _pflicht_pause_sek(nachher_wert.netto_sekunden)
                - nachher_wert.pausen_sekunden,
                0,
            )
            // 60,
        },
        "regeln": end_regeln,
        "hinweise": end_hinweise,
    }
