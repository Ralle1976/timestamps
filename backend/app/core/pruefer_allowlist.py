"""Ausnahmen vom Schreibblock fuer pruefer_readonly.

Der Block selbst sitzt in app.core.auth (get_current_user). Die Liste liegt
eigens, damit Ausnahmen ohne Eingriff in die Authentifizierung ergaenzt
werden koennen. Zulässig sind nur Selbst-Dienste und Vorschauen; die beiden
Wunschbericht-Routen sind Auswertungen, bei denen allein der Audit-Eintrag
des Exports schreibt.
"""
from app.core.config import settings

PRUEFER_WRITE_ALLOWLIST = frozenset(
    {
        f"{settings.API_V1_PREFIX}/auth/logout",
        f"{settings.API_V1_PREFIX}/auth/change-password",
        # Stateless calculation preview without DB side effects
        f"{settings.API_V1_PREFIX}/regeln/simulate",
        # Wave 11: a read-only auditor must be able to run the wish report
        f"{settings.API_V1_PREFIX}/analytics/wunschbericht",
        f"{settings.API_V1_PREFIX}/analytics/wunschbericht/export",
    }
)
