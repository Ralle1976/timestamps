"""
TimeStamps Backend - Soll-Ist-Nachkalkulation (MS 4) - /api/v1/nachkalkulation

Controlling-Sicht: historische Saetze zum Buchungsdatum, Zuschlaege und
Verrechnung je Auftrag/Kolonne. CSV/PDF-Export offline erzeugt.
Nur Mandanten-Admins: Deckungsbeitraege sind sensible Wirtschaftszahlen.
"""
import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, require_tenant_admin, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.nachkalkulation import (
    NachkalkulationAnfrage,
    NachkalkulationExportAnfrage,
    NachkalkulationResponse,
)
from app.services import controlling_export, nachkalkulation_service
from app.utils.download_headers import content_disposition

router = APIRouter(prefix="/nachkalkulation", tags=["Nachkalkulation"])


@router.post("/berechnen", response_model=NachkalkulationResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def berechnen(
    request: Request,
    data: NachkalkulationAnfrage,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await nachkalkulation_service.nachkalkulieren(db, tenant_id, data)


@router.post("/export")
@limiter.limit(RATE_LIMITS["export"])
async def exportieren(
    request: Request,
    data: NachkalkulationExportAnfrage,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    antwort = await nachkalkulation_service.nachkalkulieren(db, tenant_id, data)
    dateiname = f"nachkalkulation_{data.zeitraum_von}_{data.zeitraum_bis}"
    if data.format == "pdf":
        inhalt = controlling_export.nachkalkulation_pdf(antwort)
        return Response(
            content=inhalt,
            media_type="application/pdf",
            headers={
                "Content-Disposition": content_disposition(f"{dateiname}.pdf"),
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store, private",
            },
        )
    inhalt = controlling_export.nachkalkulation_csv(antwort)
    return Response(
        content=inhalt,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": content_disposition(f"{dateiname}.csv"),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
        },
    )
