"""TimeStamps v2 Rollen-Modell (MS 1)

Einzige Quelle für das Rollen-Enum. Wird in app/models/schemas.py
re-exportiert (Abwärtskompatibilität für bestehende Imports) und von
app/core/auth.py, app/core/identity.py und dem Frontend-Typ gespiegelt.
"""
from enum import Enum
from typing import Optional


class MitarbeiterRolle(str, Enum):
    """Employee roles (TimeStamps v2 MS 1): Feld-Rollen (stempeln je nach
    erfasst_eigene_zeit) und Verwaltungs-Rollen (Backoffice-Cockpit)."""

    ADMIN = "admin"
    KOLONNENFUEHRER = "kolonnenführer"
    MITARBEITER = "mitarbeiter"
    DISPONENT = "disponent"
    PROJEKTLEITER = "projektleiter"
    PROJEKTLITER = "projektleiter"
    SACHBEARBEITER_LOHN = "sachbearbeiter_lohn"
    PRUEFER_READONLY = "pruefer_readonly"


# Verwaltungs-Rollen: starten im Backoffice-Cockpit (ohne Stempel-Zwang).
BACKOFFICE_ROLES = frozenset(
    {
        MitarbeiterRolle.ADMIN,
        MitarbeiterRolle.DISPONENT,
        MitarbeiterRolle.PROJEKTLEITER,
        MitarbeiterRolle.SACHBEARBEITER_LOHN,
        MitarbeiterRolle.PRUEFER_READONLY,
    }
)

# Rollen, für die erfasst_eigene_zeit beim Anlegen default TRUE ist
# (Feld-Rollen stempeln als Hauptfunktion; Migration backfillt Bestand).
STANDARD_STEMPEL_ROLES = frozenset(
    {MitarbeiterRolle.MITARBEITER, MitarbeiterRolle.KOLONNENFUEHRER}
)

# Strikte Rollentrennung (Tango-Vorgabe 2026-12-11):
# - admin verwaltet Mitarbeiter/Auftraege/Exporte und stempelt NICHT im Admin-Konto.
# - pruefer_readonly hat dauerhaft reinen Lesezugriff ohne Stempel-Zugang.
# Durchgesetzt als DB-CHECK check_admin_readonly_kein_stempel.
NICHT_STEMPEL_ROLLEN = frozenset(
    {MitarbeiterRolle.ADMIN, MitarbeiterRolle.PRUEFER_READONLY}
)
NICHT_STEMPEL_ROLLEN_SQL = "'admin', 'pruefer_readonly'"


def ist_backoffice_rolle(rolle: Optional[str]) -> bool:
    """True fuer Verwaltungsrollen — bestimmt Startroute (/cockpit) und Navigation."""
    return rolle in {r.value for r in BACKOFFICE_ROLES}


def darf_stempeln(rolle: Optional[str], erfasst_eigene_zeit: bool) -> bool:
    """Einzige Quelle fuer die Selbst-Stempel-Berechtigung.

    Flag UND weder admin noch pruefer_readonly. Administratoren verwalten den
    Betrieb und stempeln strikt ueber einen eigenstaendigen Mitarbeiter-Account.
    """
    if not erfasst_eigene_zeit:
        return False
    return rolle not in {r.value for r in NICHT_STEMPEL_ROLLEN}
