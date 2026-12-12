"""
TimeStamps Backend - Planungstafel Monitor Router (MS 10 DSGVO-Zweitmonitor)

Abkoppelbarer Leitstands-Monitor (/planer/monitor im Frontend). Der
Payload ist eine WHITELIST ohne Krankheitsgrund/AU, ohne Lohn-/
Stundensatz-Felder (Schema planungstafel_schemas.Monitor*). Auth:
X-Monitor-Token (revokierbares Geraet) ODER JWT — kein dritter Weg.
PIN-Verifikation rate-limited wie Login (Brute-Force-Schutz).
"""
from datetime import date
from typing import Optional
import uuid

from fastapi import (
    APIRouter, Depends, HTTPException, Query, Request, status,
)
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import (
    AuthService, TokenPayload, get_current_tenant_id, require_tenant_admin,
)
from app.core.identity import resolve_mitarbeiter
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.planungstafel_schemas import (
    MonitorBoardResponse, MonitorPinRequest, MonitorTokenResponse,
)
from app.repositories.audit_repo import AuditRepo
from app.services.planungstafel_service import (
    PlanungstafelFehler, PlanungstafelService,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/planungstafel", tags=["Planungstafel"])

_bearer_optional = HTTPBearer(auto_error=False)


async def monitor_tenant_id(
    request: Request,
    db: AsyncSession = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_optional),
) -> uuid.UUID:
    """Auth des Zweitmonitors: X-Monitor-Token (Geraet) ODER JWT.
    Kein dritter Weg — ohne gueltigen Nachweis 401. Geraete-Token wird
    beim Erfolg fuer die Last-Seen-Statistik markiert (touch)."""
    monitor_token = request.headers.get("X-Monitor-Token")
    if monitor_token:
        service = PlanungstafelService(db)
        try:
            tenant_id, geraet = await service.resolve_monitor_token(monitor_token)
        except PlanungstafelFehler as exc:
            raise HTTPException(exc.status_code, detail=exc.text)
        await service.repo.touch_monitor_geraet(geraet)
        await db.commit()
        return tenant_id
    if credentials is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Auth fehlt",
        )
    payload = AuthService.decode_token(credentials.credentials)
    mitarbeiter = await resolve_mitarbeiter(
        db, payload.auth_user_id, claim_tenant_id=payload.tenant_id,
    )
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Ungueltige Authentifizierung",
        )
    return mitarbeiter.tenant_id


# =============================================================================
# MONITOR (DSGVO-Zweitmonitor)
# =============================================================================


@router.get("/monitor/board", response_model=MonitorBoardResponse)
@limiter.limit(RATE_LIMITS["history"])
async def monitor_board(
    request: Request,
    von: date = Query(..., description="Start-Datum (ISO)"),
    bis: date = Query(..., description="End-Datum (ISO)"),
    tenant_id: uuid.UUID = Depends(monitor_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """DSGVO-maskierter Payload: Whitelist-Schema ohne Krankheitsgrund,
    ohne AU-Details, ohne Lohn-/Stundensatz-Felder. Abwesenheiten immer
    nur als 'Abwesend'."""
    service = PlanungstafelService(db)
    try:
        return await service.monitor_board(tenant_id=tenant_id, von=von, bis=bis)
    except PlanungstafelFehler as exc:
        raise HTTPException(exc.status_code, detail=exc.text)


@router.get("/monitor/geraete")
@limiter.limit(RATE_LIMITS["history"])
async def list_monitor_geraete(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    geraete = await service.repo.list_monitor_geraete(tenant_id=tenant_id)
    return [
        {
            "id": str(g.id), "name": g.name,
            "pruefpraefix": g.token_pruefpraefix,
            "is_active": g.is_active,
            "expires_at": g.expires_at.isoformat() if g.expires_at else None,
            "letzter_zugriff": (
                g.letzter_zugriff.isoformat() if g.letzter_zugriff else None
            ),
        }
        for g in geraete
    ]


@router.post("/monitor/token", response_model=MonitorTokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def issue_monitor_token(
    request: Request,
    name: str = Query(..., min_length=1, max_length=200),
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Geraete-Token erzeugen. Der Klartext geht genau einmal heraus —
    nur der SHA-256-Hash bleibt in der DB. Revokierbar."""
    service = PlanungstafelService(db)
    try:
        token, geraet = await service.issue_monitor_token(
            tenant_id=tenant_id, name=name,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="issue_monitor_token",
            entitaet_typ="monitor_geraet",
            entitaet_id=geraet.id,
            neuer_wert={"name": name, "pruefpraefix": geraet.token_pruefpraefix},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return MonitorTokenResponse(
            token=token, geraet_id=geraet.id, expires_at=geraet.expires_at,
        )
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.post("/monitor/geraete/{geraet_id}/revoke")
@limiter.limit(RATE_LIMITS["delete"])
async def revoke_monitor_geraet(
    request: Request,
    geraet_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    geraet = await service.repo.get_monitor_geraet_by_id(
        tenant_id=tenant_id, geraet_id=geraet_id,
    )
    if geraet is None or not geraet.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Geraet nicht gefunden")
    await service.repo.revoke_monitor_geraet(geraet)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="revoke_monitor_geraet",
        entitaet_typ="monitor_geraet",
        entitaet_id=geraet.id,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return {"status": "revoked", "id": str(geraet.id)}


@router.put("/monitor/pin")
@limiter.limit(RATE_LIMITS["update"])
async def set_monitor_pin(
    request: Request,
    data: MonitorPinRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        await service.set_monitor_pin(tenant_id=tenant_id, pin=data.pin)
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="set_monitor_pin",
            entitaet_typ="tenant_settings",
            entitaet_id=tenant_id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return {"status": "pin gesetzt"}
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.post("/monitor/pin/verify")
@limiter.limit(RATE_LIMITS["login"])  # Brute-Force-Schutz wie Login
async def verify_monitor_pin(
    request: Request,
    data: MonitorPinRequest,
    tenant_id: uuid.UUID = Depends(monitor_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        ok = await service.verify_monitor_pin(tenant_id=tenant_id, pin=data.pin)
    except PlanungstafelFehler as exc:
        raise HTTPException(exc.status_code, detail=exc.text)
    if not ok:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="PIN falsch",
        )
    return {"status": "ok"}
