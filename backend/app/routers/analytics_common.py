"""
TimeStamps Backend - Gemeinsame Analytics-Router-Helfer

Fehler-Mapping des Services auf HTTP (LookupError -> 404, PermissionError
-> 403) und das GoBD-Protokoll fuer Exporte. Bewusst ohne eigenen Router,
damit die Endpunkt-Router schlank bleiben.
"""
from typing import Any, Dict

from fastapi import HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.repositories.audit_repo import AuditRepo
from app.services.analytics_service import AnalyticsBericht, AnalyticsService


async def lade_bericht(service: AnalyticsService, **kwargs: Any) -> AnalyticsBericht:
    """Service-Aufruf mit sauberem HTTP-Fehlerbild."""
    try:
        return await service.bericht(**kwargs)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc


async def protokolliere_export(
    *,
    db: AsyncSession,
    request: Request,
    current_user: TokenPayload,
    tenant_id: Any,
    format: str,
    bericht: AnalyticsBericht,
) -> None:
    """Export von Personendaten wird auditiert (GoBD/DSGVO-Nachweis)."""
    details: Dict[str, Any] = {
        "format": format,
        "zeitraum": bericht.zeitraum_label,
        "von": bericht.von.isoformat(),
        "bis": bericht.bis.isoformat(),
        "mitarbeiter": bericht.gesamt_mitarbeiter,
        "serie_punkte": len(bericht.serie),
    }
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="analytics_export",
        entitaet_typ="analytics",
        entitaet_id=current_user.user_id,
        neuer_wert=details,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
