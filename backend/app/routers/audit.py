"""
TimeStamps Backend - Audit Log API
Immutable Audit-Log mit Hash-Chain (Blockchain-Prinzip)
"""
import uuid
from typing import List, Literal, Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.core.auth import require_admin, require_audit_leser, TokenPayload
from app.services.gobd_verfahrensdoku_service import (
    erstelle_verfahrensdokumentation,
    rendere_markdown,
)
from app.utils.download_headers import content_disposition
from app.utils.zeitfenster import normalize_audit_json_utc


router = APIRouter(prefix="/audit", tags=["Audit Log"])


# =============================================================================
# SCHEMAS
# =============================================================================

class AuditLogEntry(BaseModel):
    """Single Audit Log Entry"""
    id: uuid.UUID
    tenant_id: uuid.UUID
    sequence_number: int
    aktion: str
    entitaet_typ: str
    entitaet_id: uuid.UUID
    user_id: Optional[uuid.UUID]
    user_name: Optional[str]
    timestamp: datetime
    previous_hash: str
    current_hash: str
    block_type: str
    neuer_wert: Optional[dict]

    class Config:
        from_attributes = True


class IntegrityCheckResult(BaseModel):
    """Result of integrity verification for one entry"""
    entry_id: uuid.UUID
    sequence_number: int
    is_valid: bool
    error_message: Optional[str]
    timestamp: datetime


class IntegrityReport(BaseModel):
    """Complete integrity report"""
    tenant_id: uuid.UUID
    total_entries: int
    valid_entries: int
    invalid_entries: int
    integrity_percentage: float
    first_tampered_entry: Optional[uuid.UUID]
    check_timestamp: datetime
    entries: List[IntegrityCheckResult]


class HealthCheckResult(BaseModel):
    """Health check summary"""
    total_entries: int
    valid_entries: int
    invalid_entries: int
    integrity_percentage: float


# =============================================================================
# ENDPOINTS
# =============================================================================

@router.get("/verify-integrity", response_model=IntegrityReport)
@limiter.limit(RATE_LIMITS["audit_heavy"])
async def verify_audit_integrity(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_audit_leser)
):
    """
    Verify integrity of the audit log hash-chain

    Admin-only endpoint that checks:
    1. Hash validity for each entry
    2. Chain integrity (previous_hash matches)
    3. Detects tampering/manipulation

    Returns complete integrity report with detailed results
    """
    tenant_id = current_user.tenant_id

    # Run integrity verification
    result = await db.execute(
        text("""
            SELECT
                entry_id,
                sequence_num as sequence_number,
                is_valid,
                error_message,
                timestamp
            FROM verify_audit_log_integrity(:tenant_id)
            ORDER BY sequence_num ASC
        """),
        {"tenant_id": tenant_id},
    )
    integrity_results = result.mappings().all()

    # Get health check summary
    result = await db.execute(
        text("""
            SELECT
                total_entries,
                valid_entries,
                invalid_entries,
                integrity_percentage
            FROM audit_log_health_check(:tenant_id)
        """),
        {"tenant_id": tenant_id},
    )
    health = result.mappings().first()

    # Find first tampered entry (if any)
    result = await db.execute(
        text("SELECT find_first_tampered_entry(:tenant_id)"),
        {"tenant_id": tenant_id},
    )
    first_tampered = result.scalar_one_or_none()

    # Convert results to Pydantic models
    entries = [
        IntegrityCheckResult(
            entry_id=row['entry_id'],
            sequence_number=row['sequence_number'],
            is_valid=row['is_valid'],
            error_message=row['error_message'],
            timestamp=row['timestamp']
        )
        for row in integrity_results
    ]

    return IntegrityReport(
        tenant_id=tenant_id,
        total_entries=health['total_entries'],
        valid_entries=health['valid_entries'],
        invalid_entries=health['invalid_entries'],
        integrity_percentage=float(health['integrity_percentage']),
        first_tampered_entry=first_tampered,
        check_timestamp=datetime.now(timezone.utc),
        entries=entries
    )


@router.get("/health", response_model=HealthCheckResult)
@limiter.limit(RATE_LIMITS["audit"])
async def audit_log_health(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_audit_leser)
):
    """
    Quick health check of audit log integrity

    Returns summary statistics without detailed entry-by-entry analysis
    Faster than full integrity check
    """
    tenant_id = current_user.tenant_id

    result = await db.execute(
        text("""
            SELECT
                total_entries,
                valid_entries,
                invalid_entries,
                integrity_percentage
            FROM audit_log_health_check(:tenant_id)
        """),
        {"tenant_id": tenant_id},
    )
    health = result.mappings().first()

    return HealthCheckResult(
        total_entries=health['total_entries'],
        valid_entries=health['valid_entries'],
        invalid_entries=health['invalid_entries'],
        integrity_percentage=float(health['integrity_percentage'])
    )


@router.get("/chain", response_model=List[AuditLogEntry])
@limiter.limit(RATE_LIMITS["audit"])
async def get_audit_chain(
    request: Request,
    # bounds matter: a negative limit/offset reaches the SQL string and
    # fails inside PostgreSQL as a 500 instead of a validation error
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_audit_leser)
):
    """
    Get audit log entries with hash-chain information

    Shows the blockchain-like structure with:
    - Sequence numbers
    - Previous/Current hashes
    - Genesis block indication

    Paginated results (default: 100 entries)
    """
    tenant_id = current_user.tenant_id

    result = await db.execute(
        text("""
            SELECT
                id,
                tenant_id,
                sequence_number,
                aktion,
                entitaet_typ,
                entitaet_id,
                user_id,
                user_name,
                timestamp,
                previous_hash,
                current_hash,
                block_type,
                neuer_wert
            FROM audit_log_chain_view
            WHERE tenant_id = :tenant_id
            ORDER BY sequence_number DESC
            LIMIT :limit OFFSET :offset
        """),
        {"tenant_id": tenant_id, "limit": limit, "offset": offset},
    )
    entries = result.mappings().all()

    return [
        AuditLogEntry(
            id=row['id'],
            tenant_id=row['tenant_id'],
            sequence_number=row['sequence_number'],
            aktion=row['aktion'],
            entitaet_typ=row['entitaet_typ'],
            entitaet_id=row['entitaet_id'],
            user_id=row['user_id'],
            user_name=row['user_name'],
            timestamp=row['timestamp'],
            previous_hash=row['previous_hash'],
            current_hash=row['current_hash'],
            block_type=row['block_type'],
            neuer_wert=normalize_audit_json_utc(row['neuer_wert'])
        )
        for row in entries
    ]


@router.get("/entry/{entry_id}", response_model=AuditLogEntry)
@limiter.limit(RATE_LIMITS["audit"])
async def get_audit_entry(
    request: Request,
    entry_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_audit_leser)
):
    """
    Get detailed information for a specific audit log entry

    Includes full hash-chain context
    """
    tenant_id = current_user.tenant_id

    result = await db.execute(
        text("""
            SELECT
                id,
                tenant_id,
                sequence_number,
                aktion,
                entitaet_typ,
                entitaet_id,
                user_id,
                user_name,
                timestamp,
                previous_hash,
                current_hash,
                block_type,
                neuer_wert
            FROM audit_log_chain_view
            WHERE id = :entry_id AND tenant_id = :tenant_id
        """),
        {"entry_id": entry_id, "tenant_id": tenant_id},
    )
    entry = result.mappings().first()

    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit log entry not found"
        )

    return AuditLogEntry(
        id=entry['id'],
        tenant_id=entry['tenant_id'],
        sequence_number=entry['sequence_number'],
        aktion=entry['aktion'],
        entitaet_typ=entry['entitaet_typ'],
        entitaet_id=entry['entitaet_id'],
        user_id=entry['user_id'],
        user_name=entry['user_name'],
        timestamp=entry['timestamp'],
        previous_hash=entry['previous_hash'],
        current_hash=entry['current_hash'],
        block_type=entry['block_type'],
        neuer_wert=normalize_audit_json_utc(entry['neuer_wert'])
    )


@router.post("/manual-check")
@limiter.limit(RATE_LIMITS["audit_heavy"])
async def trigger_manual_integrity_check(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_admin)
):
    """
    Manually trigger integrity check and log results

    Useful for on-demand forensic analysis
    Returns summary and alerts if tampering detected
    """
    tenant_id = current_user.tenant_id

    # Run full integrity check
    result = await db.execute(
        text("""
            SELECT
                total_entries,
                valid_entries,
                invalid_entries,
                integrity_percentage
            FROM audit_log_health_check(:tenant_id)
        """),
        {"tenant_id": tenant_id},
    )
    health = result.mappings().first()

    # Check if tampering detected
    tampering_detected = health['invalid_entries'] > 0

    if tampering_detected:
        # Find first tampered entry
        result = await db.execute(
            text("SELECT find_first_tampered_entry(:tenant_id)"),
            {"tenant_id": tenant_id},
        )
        first_tampered = result.scalar_one_or_none()

        # TODO: Send alert (Email, SMS, Security Team)
        # await send_tampering_alert(tenant_id, first_tampered)

        return {
            "status": "CRITICAL",
            "message": "TAMPERING DETECTED! Audit log has been manipulated.",
            "total_entries": health['total_entries'],
            "invalid_entries": health['invalid_entries'],
            "first_tampered_entry": str(first_tampered),
            "action_required": "Immediate investigation required. Contact security team."
        }
    else:
        return {
            "status": "OK",
            "message": "Audit log integrity verified. No tampering detected.",
            "total_entries": health['total_entries'],
            "integrity_percentage": float(health['integrity_percentage'])
        }


@router.get("/verfahrensdokumentation")
@limiter.limit(RATE_LIMITS["audit"])
async def get_verfahrensdokumentation(
    request: Request,
    format: Literal["json", "markdown"] = Query(
        "json", description="Ausgabeformat: json oder markdown (.md Download)"
    ),
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_audit_leser),
):
    """Generiert aus den Live-Mandantendaten eine transparente GoBD-/BetrVG-Verfahrensdokumentation."""
    doku = await erstelle_verfahrensdokumentation(db, current_user.tenant_id)
    if format == "markdown":
        slug = str(doku["mandant"]["slug"] or "mandant")
        md_text = rendere_markdown(doku)
        return Response(
            content=md_text.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": content_disposition(
                    f"GoBD_Verfahrensdokumentation_{slug}.md"
                ),
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store, private",
            },
        )
    return doku
