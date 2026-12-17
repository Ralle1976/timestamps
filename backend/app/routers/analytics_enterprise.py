"""TimeStamps Backend - Enterprise-Auswertungs-Router (Feldzeit, DSGVO, Betriebsstatistik)."""
from datetime import date
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin_oder_pruefer,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.routers.analytics_common import (
    check_analytics_permission,
    portfolio_export_response,
)
from app.services.auswertung_portfolio_service import (
    export_betriebsstatistik,
    export_dsgvo_konformitaet,
    export_feldzeitstatistik,
    lade_betriebsstatistik,
    lade_dsgvo_konformitaet,
    lade_feldzeitstatistik,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/feldzeit")
@limiter.limit(RATE_LIMITS["history"])
async def get_feldzeit(
    request: Request,
    von_datum: Optional[date] = Query(None),
    bis_datum: Optional[date] = Query(None),
    user_id: Optional[UUID] = Query(None),
    auftrag_id: Optional[UUID] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    format: Literal["json", "csv", "xlsx", "pdf"] = Query("json"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Feldzeit-Statistik: Baustelle vs. Fahrtzeit (bezahlt/unbezahlt), km, VMA, 3-Monats-Frist & GPS-Quote."""
    check_analytics_permission(current_user, need_export=(format != "json"))
    try:
        daten = await lade_feldzeitstatistik(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            von_datum=von_datum,
            bis_datum=bis_datum,
            user_id=user_id,
            auftrag_id=auftrag_id,
            kolonne_id=kolonne_id,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if format == "json":
        return daten
    inhalt = export_feldzeitstatistik(daten, format)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="feldzeit_export",
        entitaet_typ="analytics",
        entitaet_id=user_id or current_user.user_id,
        neuer_wert={"format": format, **daten["zeitraum"]},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return portfolio_export_response(
        inhalt, format, "TimeStamps_Feldzeit", daten["zeitraum"]["von"], daten["zeitraum"]["bis"]
    )


@router.get("/dsgvo-konformitaet")
@limiter.limit(RATE_LIMITS["history"])
async def get_dsgvo_konformitaet(
    request: Request,
    stichtag: Optional[date] = Query(None),
    format: Literal["json", "csv", "pdf"] = Query("json"),
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """DSGVO-Konformitaetsauswertung (Art. 7 GPS, Art. 17, Art. 33/34, Fotos, PIN, Aufbewahrung)."""
    check_analytics_permission(current_user, need_export=(format != "json"))
    try:
        daten = await lade_dsgvo_konformitaet(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            stichtag=stichtag,
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if format == "json":
        return daten
    inhalt = export_dsgvo_konformitaet(daten, format)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="dsgvo_konformitaet_export",
        entitaet_typ="analytics",
        entitaet_id=current_user.user_id,
        neuer_wert={"format": format, "stichtag": daten["stichtag"], "ampel": daten["ampel"]},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return portfolio_export_response(
        inhalt, format, "TimeStamps_DSGVO_Konformitaet", daten["stichtag"], daten["stichtag"]
    )


@router.get("/betriebsstatistik")
@limiter.limit(RATE_LIMITS["history"])
async def get_betriebsstatistik(
    request: Request,
    von_datum: Optional[date] = Query(None),
    bis_datum: Optional[date] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    user_id: Optional[UUID] = Query(None),
    format: Literal["json", "csv", "xlsx", "pdf"] = Query("json"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Betriebsstatistik: Produktivitaet, Plan-SOLL vs. Stempel-IST, Rueckstellungen, Kolonnen & Monate."""
    check_analytics_permission(current_user, need_export=(format != "json"))
    try:
        daten = await lade_betriebsstatistik(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            von_datum=von_datum,
            bis_datum=bis_datum,
            kolonne_id=kolonne_id,
            user_id=user_id,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if format == "json":
        return daten
    inhalt = export_betriebsstatistik(daten, format)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="betriebsstatistik_export",
        entitaet_typ="analytics",
        entitaet_id=user_id or current_user.user_id,
        neuer_wert={"format": format, **daten["zeitraum"]},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return portfolio_export_response(
        inhalt, format, "TimeStamps_Betriebsstatistik", daten["zeitraum"]["von"], daten["zeitraum"]["bis"]
    )
