"""
TimeStamps Backend - Audit-Forensik
Ereignisse vieler Quellen auf einer gemeinsamen Zeitachse, nur Lesen.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_admin_oder_pruefer
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.forensik import ForensikAntwort
from app.services.forensik_regeln import lokal
from app.services.forensik_service import lade_forensik

router = APIRouter(prefix="/audit", tags=["Audit Log"])

# Voreinstellung: die letzten 30 Kalendertage
_STANDARD_TAGE = 30


def _typen_aus(typen: Optional[str]) -> tuple:
    """Komma-getrennte Typen; leer bedeutet alle."""
    if not typen:
        return ()
    return tuple(teil.strip() for teil in typen.split(",") if teil.strip())


@router.get("/forensik", response_model=ForensikAntwort)
@limiter.limit(RATE_LIMITS["report_generate"])
async def get_forensik_zeitachse(
    request: Request,
    von: Optional[date] = Query(None, description="Erster Kalendertag (Ortszeit)"),
    bis: Optional[date] = Query(None, description="Letzter Kalendertag (Ortszeit), Standard heute"),
    mitarbeiter_id: Optional[UUID] = Query(None, description="Nur Ereignisse dieser Person"),
    typen: Optional[str] = Query(
        None, description="Komma-getrennte Ereignistypen, leer = alle"
    ),
    nur_anomalien: bool = Query(False, description="Nur Ereignisse mit Anomalie-Hinweis"),
    limit: int = Query(200, ge=1, le=1000, description="Maximale Ereignisanzahl je Antwort"),
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> ForensikAntwort:
    bis = bis or lokal(datetime.now(timezone.utc)).date()
    von = von or bis - timedelta(days=_STANDARD_TAGE - 1)
    try:
        return await lade_forensik(
            db,
            tenant_id=tenant_id,
            von=von,
            bis=bis,
            mitarbeiter_id=mitarbeiter_id,
            typen=_typen_aus(typen),
            nur_anomalien=nur_anomalien,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
