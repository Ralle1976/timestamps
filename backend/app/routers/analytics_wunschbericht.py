"""Wunschbericht: Katalog, JSON-Auswertung und Export (CSV/XLSX/PDF).

Nur Admins und Pruefer. Die Spezifikation ist vollstaendig typisiert und wird
gegen den festen Spaltenkatalog geprueft; Freitext-SQL gibt es nicht.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_admin_oder_pruefer
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.analytics_export import _download
from app.schemas.wunschbericht import (
    WunschberichtAntwort,
    WunschberichtExport,
    WunschberichtKatalog,
    WunschberichtSpec,
)
from app.services.wunschbericht_export import export_wunschbericht
from app.services.wunschbericht_filter import WunschberichtFehler
from app.services.wunschbericht_service import katalog, wunschbericht

router = APIRouter(prefix="/analytics/wunschbericht", tags=["Analytics"])


@router.get("/spalten", response_model=WunschberichtKatalog)
@limiter.limit(RATE_LIMITS["history"])
async def get_wunschbericht_katalog(
    request: Request,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
) -> WunschberichtKatalog:
    return katalog()


@router.post("", response_model=WunschberichtAntwort)
@limiter.limit(RATE_LIMITS["report_generate"])
async def post_wunschbericht(
    request: Request,
    spec: WunschberichtSpec,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> WunschberichtAntwort:
    try:
        return await wunschbericht(db, tenant_id=tenant_id, spec=spec)
    except WunschberichtFehler as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/export")
@limiter.limit(RATE_LIMITS["export"])
async def post_wunschbericht_export(
    request: Request,
    spec: WunschberichtExport,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> Response:
    try:
        inhalt, dateiname, media_type = await export_wunschbericht(
            db, request=request, current_user=current_user, tenant_id=tenant_id, spec=spec
        )
    except WunschberichtFehler as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _download(inhalt, media_type, dateiname)
