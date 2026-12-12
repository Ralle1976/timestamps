"""
TimeStamps Backend - Planungs-Regeln (MS 9, ohne DB)

Status chain and visibility horizon of a planned entry. The services load,
these functions decide.
"""
from datetime import datetime, timedelta

# entwurf -> vorgemerkt -> freigegeben -> bestaetigt -> abgeschlossen; entfallen
# can be reached from every open status. abgeschlossen and entfallen are final.
UEBERGAENGE = {
    "entwurf": frozenset({"vorgemerkt", "freigegeben", "entfallen"}),
    "vorgemerkt": frozenset({"entwurf", "freigegeben", "entfallen"}),
    "freigegeben": frozenset({"vorgemerkt", "entwurf", "bestaetigt", "entfallen"}),
    "bestaetigt": frozenset({"abgeschlossen", "entfallen"}),
    "abgeschlossen": frozenset(),
    "entfallen": frozenset(),
}

# what employees may see once the horizon is reached
SICHTBAR_STATUS = frozenset({"freigegeben", "bestaetigt", "abgeschlossen"})

# transitions that publish an entry - only these are guarded by the conflict check
VEROEFFENTLICHEND = frozenset({"vorgemerkt", "freigegeben"})


def uebergang_erlaubt(von: str, nach: str) -> bool:
    return nach in UEBERGAENGE.get(von, frozenset())


def zaehlt_als_geplant(status: str) -> bool:
    """Whether an entry blocks the resource and counts as planned hours."""
    return status != "entfallen"


def sichtbar_bis(horizont_tage: int, jetzt: datetime) -> datetime:
    """Upper edge of the horizon: employees see released entries up to here."""
    return jetzt + timedelta(days=horizont_tage)


def ist_sichtbar(status: str, start: datetime, grenze: datetime) -> bool:
    return status in SICHTBAR_STATUS and start <= grenze
