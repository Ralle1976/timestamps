"""
TimeStamps Backend - Schichtplan-Guards (MS 8)

Rechtliche Pruefungen bei Planung und Tausch. Rein funktional (keine DB):
Der Service reicht die geplanten Schichtfenster der Nachbar-Tage ein.

- ArbZG §5: Ruhezeit mind. 11 h. Unter 10 h = HARD (Block), 10-11 h =
  Warnung "kurzer Wechsel". (Abweichungen per Tarifvertrag §7 Abs. 6
  erlauben 10 h; der Mandant entscheidet per force-Freigabe ueber den
  Block.)
- ArbZG §6: Nachtschicht (im Sinn von §2 Abs. 3: mehr als 2 h der
  Arbeitszeit in der Nachtzeit 23:00-06:00) mit Netto-Arbeitszeit
  > 8 h = Warnung, > 10 h HARD. (§6 Abs. 2: 8h-Grenze gilt fuer
  Nachtarbeitnehmer, Verlaengerung auf 10 h nur mit Ausgleich.)
- TzBfG §12: Zuordnung/Tausch weniger als 4 Tage vor dem Schichtdatum =
  Warnung (Ankuendigungsfrist).

Ergebnis je Guard: GuardErgebnis(ebene, regel, text) mit ebene
'ok' | 'warnung' | 'hard'. HARD fuehrt zu 422 im Router, force=true
(Admin) ueberspringt den Block, aber alle Warnungen/HARD-Ergebnisse
landen im Audit-Eintrag.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional, Sequence, Tuple

MIN_RUHEZEIT_SEK = 11 * 3600
MIN_RUHEZEIT_HART_SEK = 10 * 3600
NACHTSCHICHT_MIN_SEK = 2 * 3600   # ArbZG §2 Abs. 3: > 2 h in der Nachtzeit
NACHT_WARN_SEK = 8 * 3600
NACHT_HART_SEK = 10 * 3600
TZBFG_ANKUENDIGUNG_TAGE = 4


@dataclass(frozen=True)
class GuardErgebnis:
    ebene: str      # ok | warnung | hard
    regel: str      # z. B. "ArbZG §5"
    text: str


def _h(ebene, regel, text):
    return GuardErgebnis(ebene=ebene, regel=regel, text=text)


def _nacht_netto_sek(schicht: Tuple[datetime, datetime], pausen) -> int:
    """ArbZG-Nacht netto 23:00-06:00, Pausen abgezogen
    (zeit_auswertung-Fenster, nicht §3b!)."""
    from app.services.zeit_auswertung import kategorie_anteil_sek, nachtfenster
    return kategorie_anteil_sek(
        [schicht],
        pausen,
        lambda s, e: [nachtfenster(t) for t in _tage(s, e)],
    )


def _tage(start, ende):
    from app.services.zeit_auswertung import _durchlaufe_tage
    return list(_durchlaufe_tage(start, ende))


def _netto_sek(schicht: Tuple[datetime, datetime], pausen) -> int:
    """Netto-Arbeitszeit der Schicht (Brutto minus Pausen-Ueberlappung)."""
    start, ende = schicht
    if ende <= start:
        return 0
    netto = (ende - start).total_seconds()
    for p_start, p_ende in pausen:
        von = max(p_start, start)
        bis = min(p_ende, ende)
        if bis > von:
            netto -= (bis - von).total_seconds()
    return int(netto)


def pruefe_schicht(
    *,
    heute: date,
    datum: date,
    schicht: Tuple[datetime, datetime],
    pausen: Sequence[Tuple[datetime, datetime]] = (),
    vorherige_schicht: Optional[Tuple[datetime, datetime]] = None,
    naechste_schicht: Optional[Tuple[datetime, datetime]] = None,
) -> Tuple[GuardErgebnis, ...]:
    """Alle Planungs-Guards fuer eine neue/geaenderte Schicht."""
    ergebnisse: list = []

    # === TzBfG §12: 4-Tage-Ankuendigung ===
    if (datum - heute).days < TZBFG_ANKUENDIGUNG_TAGE:
        ergebnisse.append(_h(
            "warnung", "TzBfG §12",
            "Zuordnung nur %d Tag(e) vor dem %s geplant — Ankündigungsfrist "
            "von 4 Tagen nicht eingehalten." % ((datum - heute).days, datum.isoformat()),
        ))

    # === ArbZG §5: Ruhezeit VOR der Schicht ===
    if vorherige_schicht is not None:
        ruhe = schicht[0] - vorherige_schicht[1]
        ruhe_sek = int(ruhe.total_seconds())
        if 0 <= ruhe_sek < MIN_RUHEZEIT_HART_SEK:
            ergebnisse.append(_h(
                "hard", "ArbZG §5",
                "Nur %.1f h Ruhezeit vor der Schicht (mind. 10 h, Ziel 11 h) "
                "— kurzer Wechsel blockiert." % (ruhe_sek / 3600),
            ))
        elif ruhe_sek < MIN_RUHEZEIT_SEK:
            ergebnisse.append(_h(
                "warnung", "ArbZG §5",
                "Nur %.1f h Ruhezeit vor der Schicht (mind. 11 h, §5) — "
                "kurzer Wechsel, Ausgleich pruefen." % (ruhe_sek / 3600),
            ))

    # === ArbZG §5: Ruhezeit NACH der Schicht ===
    if naechste_schicht is not None:
        ruhe = naechste_schicht[0] - schicht[1]
        ruhe_sek = int(ruhe.total_seconds())
        if 0 <= ruhe_sek < MIN_RUHEZEIT_HART_SEK:
            ergebnisse.append(_h(
                "hard", "ArbZG §5",
                "Nur %.1f h Ruhezeit nach der Schicht bis %s (mind. 10 h, "
                "Ziel 11 h) — kurzer Wechsel blockiert."
                % (ruhe_sek / 3600, naechste_schicht[0].date().isoformat()),
            ))
        elif ruhe_sek < MIN_RUHEZEIT_SEK:
            ergebnisse.append(_h(
                "warnung", "ArbZG §5",
                "Nur %.1f h Ruhezeit nach der Schicht bis %s (mind. 11 h) — "
                "kurzer Wechsel, Ausgleich pruefen."
                % (ruhe_sek / 3600, naechste_schicht[0].date().isoformat()),
            ))

    # === ArbZG §6: Nachtarbeitnehmer (8h-Ausgleich) ===
    # Nachtschicht = > 2 h der Arbeitszeit in der Nachtzeit (§2 Abs. 3).
    # Die 8h-/10h-Grenze des §6 Abs. 2 gilt fuer die Gesamtnetto-Arbeitszeit
    # dieser Schicht — nicht nur fuer den Nachtanteil.
    nacht = _nacht_netto_sek(schicht, pausen)
    if nacht > NACHTSCHICHT_MIN_SEK:
        netto = _netto_sek(schicht, pausen)
        if netto > NACHT_HART_SEK:
            ergebnisse.append(_h(
                "hard", "ArbZG §6",
                "Nachtschicht mit %.1f h Netto-Arbeitszeit (> 10 h) — §6 "
                "blockiert, laengere Nachtarbeit braucht Ausgleich."
                % (netto / 3600),
            ))
        elif netto > NACHT_WARN_SEK:
            ergebnisse.append(_h(
                "warnung", "ArbZG §6",
                "Nachtschicht mit %.1f h Netto-Arbeitszeit (> 8 h) — "
                "Ausgleich (§6 Abs. 2) planen." % (netto / 3600),
            ))

    return tuple(ergebnisse)
