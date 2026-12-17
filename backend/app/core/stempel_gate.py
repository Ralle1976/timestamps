"""TimeStamps v2: Einheitliches Selbst-Stempel-Gate (D-R1 / D-R3).

Ein Login, eine Person: jede aktive Person mit erfasst_eigene_zeit=True darf
ihre eigene Arbeitszeit direkt im Workspace stempeln — unabhaengig davon, ob
sie Admin, Projektleitung, Sachbearbeitung Lohn, Kolonnenfuehrer oder
Mitarbeiter ist. Ausgeschlossen sind nur reine Lese-Rollen (pruefer_readonly)
und inaktive Konten.

darf_stempeln() aus app.models.rollen ist die einzige Wahrheitsquelle; der
DB-CHECK check_admin_readonly_kein_stempel (Migration p1a2b3c4d5e6) sichert die
Read-Only-Grenze zusaetzlich auf Datenbank-Ebene ab.

require_stempeluhr_modul ist die einzige Stelle, an der ein Branchen-Preset
serverseitig wirkt: Die Presets steuern sonst nur die Oberflaeche, aber ein
Mandant ohne Modul „Stempeluhr" bekommt auch per Direktaufruf keinen
Live-Stempel (GitHub #43). Sie haengt nur an POST /zeiterfassung/clockin -
Stundenzettel, Kiosk und Kolonnen-Sammelstempeln pruefen sie nicht.
"""
from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import TokenPayload, get_current_user, get_current_tenant_id
from app.db.database import get_db
from app.models.rollen import darf_stempeln
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.services.branchen_presets import einstellungen_view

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


async def require_stempeluhr_modul(
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Prueft, ob das Modul „Stempeluhr" des Mandanten aktiv ist (Preset plus Ueberschreibungen)."""
    zeile = await TenantSettingsRepo(db).get(tenant_id=tenant_id)
    if einstellungen_view(zeile).flags.stempeluhr:
        return

    logger.warning("clockin_blocked_modul", user_id=str(current_user.user_id), tenant_id=str(tenant_id))
    raise HTTPException(
        status.HTTP_403_FORBIDDEN,
        detail={
            "fehler_code": "MODUL_STEMPELUHR_AUS",
            "message": "Die Stempeluhr ist für Ihren Betrieb abgeschaltet. Stempelungen werden nicht angenommen.",
            "hinweis": "Ihre Verwaltung kann das Modul „Stempeluhr“ unter „Branche & Module“ wieder einschalten.",
        },
    )
