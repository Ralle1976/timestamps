"""
TimeStamps Backend - MiLoG Router (BP-014/015)

GET /milog/status: §2-Unterschreitungs-Prüfung + §17-Aufzeichnungs-
Vollständigkeit je Mitarbeiter/Zeitraum. Ohne user_id die eigenen Daten
(get_current_user löst JWT-sub zentral auf — current_user.user_id IST
bereits mitarbeiter.id); fremde user_id nur als Admin desselben Mandanten.
"""
import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    ADMIN_ROLES,
    get_current_user,
    get_current_tenant_id,
    TokenPayload,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.milog import MiLoGStatusResponse
from app.services.milog_service import (
    MiLoGService,
    lade_mindestlohn,
    pruefe_mindestlohn_aktualitaet,
)

router = APIRouter(prefix="/milog", tags=["MiLoG"])


def _ziel_user_id(
    current_user: TokenPayload, angeforderter_user_id: Optional[uuid.UUID]
) -> uuid.UUID:
    """Eigene Daten ohne user_id; fremde nur als Admin (wie arbeitszeitkonto)."""
    if angeforderter_user_id is None or angeforderter_user_id == current_user.user_id:
        return current_user.user_id
    mitarbeiter = current_user.mitarbeiter
    if not (mitarbeiter and mitarbeiter.is_active and mitarbeiter.rolle in ADMIN_ROLES):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Fremde Benutzerdaten erfordern Admin-Rechte",
        )
    return angeforderter_user_id


@router.get("/status", response_model=MiLoGStatusResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_milog_status(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(
        None, description="mitarbeiter.id; Default: eigener User"
    ),
    von: date = Query(...),
    bis: date = Query(...),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """MiLoG-Status (§2 Unterschreitung, §17 Aufzeichnung) für einen
    Zeitraum. Tenant-scoped: ein Mitarbeiter eines fremden Mandanten ist
    unsichtbar (404 wie unbekannt)."""
    if von > bis:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "von muss vor oder gleich bis sein"
        )
    ziel = _ziel_user_id(current_user, user_id)

    status_dto = await MiLoGService(db).berechne_milog_status(
        tenant_id=tenant_id, user_id=ziel, von=von, bis=bis
    )
    if status_dto is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Mitarbeiter existiert nicht im Mandanten",
        )
    return MiLoGStatusResponse(
        user_id=status_dto.user_id,
        von=status_dto.von,
        bis=status_dto.bis,
        stundenlohn=status_dto.stundenlohn,
        mindestlohn=status_dto.mindestlohn,
        unterschritten=status_dto.unterschritten,
        aufzeichnung_vollstaendig=status_dto.aufzeichnung_vollstaendig,
        hinweise=status_dto.hinweise,
    )


@router.get("/aktualitaet")
@limiter.limit(RATE_LIMITS["history"])
async def get_milog_aktualitaet(
    request: Request,
    bezugsdatum: Optional[date] = Query(None, description="Stichtag fuer Staffelpruefung (2026/2027)"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Prueft die Mandanten-Pruefschwelle gegen die bekannte DE-Mindestlohn-Staffel (2026: 13,90 / 2027: 14,60)."""
    schwelle = await lade_mindestlohn(db, tenant_id)
    return pruefe_mindestlohn_aktualitaet(schwelle, bezugsdatum)
