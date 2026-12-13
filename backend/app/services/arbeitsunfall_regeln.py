"""TimeStamps Backend - Arbeitsunfall-Regeln (MS 15).

Serverseitige Rechts-Logik nach SGB VII §193:
- Meldepflicht: Tod (immer, unverzueglich) oder Arbeitsunfaehigkeit ueber
  3 Kalendertagen (§193 Abs. 1); unbekannte Ausfalltage (None) gelten
  als nicht (noch) meldepflichtig - der Status korrigiert sich beim
  Bearbeiten der Ausfalltage.
- Meldefrist: Kenntnisnahme + 3 Tage (§193 Abs. 5 "unverzueglich,
  spaetestens binnen 3 Tagen"); §193 zaehlt Kalendertage, WE-Schoenung
  entfaellt.
"""
from datetime import date, timedelta

# §193 Abs. 5: Meldung spätestens binnen 3 Tagen nach Kenntnisnahme.
MELDEFRIST_TAGE = 3
# §193 Abs. 1: Arbeitsunfaehigkeit mehr als 3 Kalendertage = meldepflichtig.
AUSFALLSCHWELLE = 3


def ist_meldepflichtig(unfall) -> bool:
    """Serverseitige Meldepflicht-Entscheidung aus den dokumentierten
    Fakten (nie client-gefuehrt)."""
    if getattr(unfall, "toedlich", False):
        return True
    tage = getattr(unfall, "arbeitsunfaehig_tage", None)
    return tage is not None and tage > AUSFALLSCHWELLE


def meldefrist_berechnen(kenntnisnahme_am: date) -> date:
    """Frist-Ende = Kenntnisnahme + 3 Kalendertage (§193 Abs. 5)."""
    return kenntnisnahme_am + timedelta(days=MELDEFRIST_TAGE)


def frist_status(unfall, heute: date) -> str:
    """Frist-Optik: gemeldet / verspaetet / heute / offen /
    nicht_meldepflichtig. 'gemeldet' hat Vorrang: die Frist-Optik ist
    dann nur noch Historie."""
    if unfall.status in ("gemeldet", "abgeschlossen", "storniert"):
        return "gemeldet"
    if not ist_meldepflichtig(unfall):
        return "nicht_meldepflichtig"
    if heute > unfall.meldefrist_bis:
        return "verspaetet"
    if heute == unfall.meldefrist_bis:
        return "heute"
    return "offen"