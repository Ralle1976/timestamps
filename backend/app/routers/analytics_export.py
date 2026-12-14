"""
TimeStamps Backend - Analytics-Exporte (CSV, DATEV, PDF)

Alle Exporte respektieren denselben RBAC-/Tenant-Scope wie die Uebersicht,
werden auditiert (GoBD) und als Download mit injektionsfreiem
Content-Disposition ausgeliefert. CSV/DATEV schuetzen Textfelder vor
Formula-Injection; negative Zahlen bleiben Zahlen.
"""
from datetime import date, datetime, timezone
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user, require_tenant_admin
from app.core.berechtigungen import has_override, resolve_berechtigungen
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.analytics_common import lade_bericht, protokolliere_export
from app.services.analytics_service import AnalyticsBericht, AnalyticsService
from app.services.datev_export import datev_lohnarten_csv
from app.services.report_csv import monatsbericht_csv
from app.services.report_pdf import monatsbericht_pdf
from app.utils.download_headers import content_disposition

router = APIRouter(prefix="/analytics/export", tags=["Analytics"])


def get_analytics_service(db: AsyncSession = Depends(get_db)) -> AnalyticsService:
    return AnalyticsService(db)


def _basisname(bericht: AnalyticsBericht) -> str:
    art = "Wochenbericht" if bericht.zeitraum_typ == "woche" else "Monatsbericht"
    return f"TimeStamps_{art}_{bericht.von.isoformat()}_{bericht.bis.isoformat()}"


def _download(inhalt: bytes, media_type: str, dateiname: str) -> Response:
    return Response(
        content=inhalt,
        media_type=media_type,
        headers={
            "Content-Disposition": content_disposition(dateiname),
            "X-Content-Type-Options": "nosniff",
            # Personendaten: nicht in Browser-/Proxy-Caches halten (DSGVO)
            "Cache-Control": "no-store, private",
        },
    )


async def _require_auswertung_export(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = getattr(current_user, "mitarbeiter", None)
    if actor is None or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    rolle = getattr(actor, "rolle", None)
    if rolle == "pruefer_readonly":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Read-only role: writes are not permitted")
    perms = resolve_berechtigungen(actor)
    if has_override(actor, "auswertung_export"):
        if perms.auswertung_export:
            return current_user
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Export-Berechtigung verweigert")
    if rolle == "admin":
        return current_user
    return await require_tenant_admin(current_user=current_user)


@router.get("/csv")
@limiter.limit(RATE_LIMITS["export"])
async def export_csv(
    request: Request,
    zeitraum: Literal["woche", "monat"] = Query("monat"),
    stichtag: Optional[date] = Query(None),
    user_id: Optional[UUID] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    current_user: TokenPayload = Depends(_require_auswertung_export),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: AnalyticsService = Depends(get_analytics_service),
    db: AsyncSession = Depends(get_db),
):
    """CSV-Monatsbericht (Semikolon, UTF-8-BOM, Dezimalkomma)."""
    bericht = await lade_bericht(
        service,
        tenant_id=tenant_id,
        current_user=current_user,
        zeitraum_typ=zeitraum,
        stichtag=stichtag,
        user_id=user_id,
        kolonne_id=kolonne_id,
    )
    inhalt = monatsbericht_csv(bericht.kennzahlen, bericht.zeitraum_label)
    await protokolliere_export(
        db=db, request=request, current_user=current_user, tenant_id=tenant_id,
        format="csv", bericht=bericht,
    )
    return _download(inhalt, "text/csv; charset=utf-8", _basisname(bericht) + ".csv")


@router.get("/datev")
@limiter.limit(RATE_LIMITS["export"])
async def export_datev(
    request: Request,
    zeitraum: Literal["woche", "monat"] = Query("monat"),
    stichtag: Optional[date] = Query(None),
    user_id: Optional[UUID] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    encoding: Literal["utf-8-sig", "cp1252"] = Query(
        "utf-8-sig", description="DATEV-Kodierung (CP1252 oder UTF-8 mit BOM)"
    ),
    current_user: TokenPayload = Depends(_require_auswertung_export),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: AnalyticsService = Depends(get_analytics_service),
    db: AsyncSession = Depends(get_db),
):
    """DATEV-Lohnartenexport (Normal-/Ueber-/Zuschlagsstunden)."""
    bericht = await lade_bericht(
        service,
        tenant_id=tenant_id,
        current_user=current_user,
        zeitraum_typ=zeitraum,
        stichtag=stichtag,
        user_id=user_id,
        kolonne_id=kolonne_id,
    )
    inhalt = datev_lohnarten_csv(
        bericht.kennzahlen, bericht.zeitraum_label, encoding=encoding
    )
    await protokolliere_export(
        db=db, request=request, current_user=current_user, tenant_id=tenant_id,
        format=f"datev:{encoding}", bericht=bericht,
    )
    charset = "windows-1252" if encoding == "cp1252" else "utf-8"
    dateiname = (
        f"TimeStamps_DATEV_Lohnarten_{bericht.von.isoformat()}_"
        f"{bericht.bis.isoformat()}.csv"
    )
    return _download(inhalt, f"text/csv; charset={charset}", dateiname)


@router.get("/pdf")
@limiter.limit(RATE_LIMITS["export"])
async def export_pdf(
    request: Request,
    zeitraum: Literal["woche", "monat"] = Query("monat"),
    stichtag: Optional[date] = Query(None),
    user_id: Optional[UUID] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    current_user: TokenPayload = Depends(_require_auswertung_export),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: AnalyticsService = Depends(get_analytics_service),
    db: AsyncSession = Depends(get_db),
):
    """PDF-Monatsbericht (offline mit reportlab erzeugt)."""
    bericht = await lade_bericht(
        service,
        tenant_id=tenant_id,
        current_user=current_user,
        zeitraum_typ=zeitraum,
        stichtag=stichtag,
        user_id=user_id,
        kolonne_id=kolonne_id,
    )
    mandant = await service.lade_tenant_name(tenant_id)
    titel = "TimeStamps Wochenbericht" if bericht.zeitraum_typ == "woche" else "TimeStamps Monatsbericht"
    inhalt = monatsbericht_pdf(
        titel=titel,
        zeitraum_label=bericht.zeitraum_label,
        von=bericht.von,
        bis=bericht.bis,
        mandant=mandant,
        kennzahlen=bericht.kennzahlen,
        summe=bericht.summe,
        erstellt_am=datetime.now(timezone.utc),
    )
    await protokolliere_export(
        db=db, request=request, current_user=current_user, tenant_id=tenant_id,
        format="pdf", bericht=bericht,
    )
    return _download(inhalt, "application/pdf", _basisname(bericht) + ".pdf")
