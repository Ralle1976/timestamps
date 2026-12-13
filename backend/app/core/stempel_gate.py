"""TimeStamps v2: Einheitliches Selbst-Stempel-Gate (D-R1 / D-R3).

Ein Login, eine Person: jede aktive Person mit erfasst_eigene_zeit=True darf
ihre eigene Arbeitszeit direkt im Workspace stempeln — unabhaengig davon, ob
sie Admin, Projektleitung, Sachbearbeitung Lohn, Kolonnenfuehrer oder
Mitarbeiter ist. Ausgeschlossen sind nur reine Lese-Rollen (pruefer_readonly)
und inaktive Konten.

darf_stempeln() aus app.models.rollen ist die einzige Wahrheitsquelle; der
DB-CHECK check_readonly_kein_stempel (Migration p1a2b3c4d5e6) sichert die
Read-Only-Grenze zusaetzlich auf Datenbank-Ebene ab.
"""
from fastapi import Depends, HTTPException, status
import structlog

from app.core.auth import TokenPayload, get_current_user
from app.models.rollen import darf_stempeln

logger = structlog.get_logger()


async def require_stempel_berechtigung(
    current_user: TokenPayload = Depends(get_current_user),
) -> None:
    """Prueft, ob das angemeldete Konto seine eigene Arbeitszeit stempeln darf."""
    mitarbeiter = current_user.mitarbeiter
    if mitarbeiter is None:
        logger.warning(
            "clockin_blocked_no_identity",
            user_id=str(current_user.user_id),
        )
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "fehler_code": "SELBST_STEMPELN_NICHT_FREIGEGEBEN",
                "message": "Eigene Zeiterfassung ist fuer diesen Benutzer nicht freigegeben.",
                "hinweis": "Kein aktives Mitarbeiterprofil mit dem Konto verknuepft.",
                "aktion": "/cockpit",
            },
        )

    if hasattr(mitarbeiter, "is_active") and not mitarbeiter.is_active:
        logger.warning(
            "clockin_blocked_inactive",
            user_id=str(current_user.user_id),
            tenant_id=str(mitarbeiter.tenant_id),
            rolle=mitarbeiter.rolle,
        )
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "fehler_code": "STEMPEL_KONTO_INAKTIV",
                "message": "Dieses Konto ist deaktiviert und kann nicht stempeln.",
                "hinweis": "Bitte wenden Sie sich an Ihre Verwaltung.",
            },
        )

    if not darf_stempeln(mitarbeiter.rolle, bool(mitarbeiter.erfasst_eigene_zeit)):
        logger.warning(
            "clockin_blocked",
            user_id=str(current_user.user_id),
            tenant_id=str(mitarbeiter.tenant_id),
            rolle=mitarbeiter.rolle,
            erfasst_eigene_zeit=bool(mitarbeiter.erfasst_eigene_zeit),
        )
        if mitarbeiter.rolle == "admin":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail={
                    "fehler_code": "ADMIN_KEIN_STEMPEL",
                    "message": "Administratoren verwalten Mitarbeiter und stempeln nicht im Admin-Konto.",
                    "hinweis": "Bitte nutzen Sie für eigene Arbeitszeiten ein eigenständiges Mitarbeiter-Konto.",
                    "aktion": "/cockpit",
                },
            )
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "fehler_code": "SELBST_STEMPELN_NICHT_FREIGEGEBEN",
                "message": "Selbst-Stempeln ist fuer dieses Konto nicht aktiviert.",
                "hinweis": "Eigene Zeiterfassung ist für diese Rolle oder dieses Konto nicht freigegeben.",
                "aktion": "/cockpit",
            },
        )
