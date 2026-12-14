"""
TimeStamps Backend - ArbZG-Zeitzone + Clock-Drift-Policy (Wave 6)
Admin-Endpoints fuer /api/v1/settings/arbzg und /api/v1/settings/clock-drift.

Mandanten-Settings, die das ganze Stempel-Verhalten aendern: nur 'admin'
(require_tenant_admin). Aenderungen und ihr Audit-Eintrag teilen sich
eine Transaktion (mfa-Policy-Muster).
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import get_current_tenant_id, require_tenant_admin, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.schemas.settings import (
    ArbzgZeitzonePutRequest,
    ArbzgZeitzoneResponse,
    ClockDriftPolicyPutRequest,
    ClockDriftPolicyResponse,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/settings", tags=["Einstellungen"])

# =============================================================================
# WAVE 6: ARBZG-ZEITZONE + CLOCK-DRIFT-POLICY (tenant_settings)
# =============================================================================


@router.get("/arbzg", response_model=ArbzgZeitzoneResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def arbzg_zeitzone_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Effektive ArbZG-Auswertungszeitzone des Mandanten (Default Europe/Berlin)."""
    erg = await db.execute(
        select(TenantSettings.arbzg_zeitzone).where(
            TenantSettings.tenant_id == tenant_id
        )
    )
    wert = erg.scalar_one_or_none()
    if wert is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "tenant settings missing"
        )
    return ArbzgZeitzoneResponse(arbzg_zeitzone=wert)


@router.put("/arbzg", response_model=ArbzgZeitzoneResponse)
@limiter.limit(RATE_LIMITS["update"])
async def arbzg_zeitzone_speichern(
    request: Request,
    data: ArbzgZeitzonePutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """ArbZG-Zeitzone setzen (IANA-validiert im Schema); Audit-Eintrag in
    derselben Transaktion (mfa-Policy-Muster)."""
    erg = await db.execute(
        select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
    )
    row = erg.scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "tenant settings missing"
        )
    alt = row.arbzg_zeitzone
    row.arbzg_zeitzone = data.arbzg_zeitzone
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="arbzg_zeitzone_aktualisiert",
        entitaet_typ="tenant_settings",
        entitaet_id=tenant_id,
        alt_wert={"arbzg_zeitzone": alt},
        neuer_wert={"arbzg_zeitzone": data.arbzg_zeitzone},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return ArbzgZeitzoneResponse(arbzg_zeitzone=row.arbzg_zeitzone)


@router.get("/clock-drift", response_model=ClockDriftPolicyResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def clock_drift_policy_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Clock-Drift-Schwellen des Mandanten; None = Stufe deaktiviert."""
    erg = await db.execute(
        select(
            TenantSettings.clock_drift_warn_sec,
            TenantSettings.clock_drift_block_sec,
        ).where(TenantSettings.tenant_id == tenant_id)
    )
    row = erg.first()
    if row is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "tenant settings missing"
        )
    return ClockDriftPolicyResponse(
        clock_drift_warn_sec=row[0],
        clock_drift_block_sec=row[1],
    )


@router.put("/clock-drift", response_model=ClockDriftPolicyResponse)
@limiter.limit(RATE_LIMITS["update"])
async def clock_drift_policy_speichern(
    request: Request,
    data: ClockDriftPolicyPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Clock-Drift-Schwellen setzen (warn < block im Schema geprueft;
    None = Stufe aus). Audit-Eintrag in derselben Transaktion."""
    erg = await db.execute(
        select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
    )
    row = erg.scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "tenant settings missing"
        )
    alt = {
        "clock_drift_warn_sec": row.clock_drift_warn_sec,
        "clock_drift_block_sec": row.clock_drift_block_sec,
    }
    row.clock_drift_warn_sec = data.clock_drift_warn_sec
    row.clock_drift_block_sec = data.clock_drift_block_sec
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="clock_drift_policy_aktualisiert",
        entitaet_typ="tenant_settings",
        entitaet_id=tenant_id,
        alt_wert=alt,
        neuer_wert={
            "clock_drift_warn_sec": data.clock_drift_warn_sec,
            "clock_drift_block_sec": data.clock_drift_block_sec,
        },
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return ClockDriftPolicyResponse(
        clock_drift_warn_sec=row.clock_drift_warn_sec,
        clock_drift_block_sec=row.clock_drift_block_sec,
    )

