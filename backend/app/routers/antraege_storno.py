"""Storno / Aufhebung einer bereits erteilten Genehmigung (§115 GoBD) unter /api/v1/antraege."""
from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.schemas import (
    AntragResponse,
    AntragStatus,
    AntragStornoRequest,
    AntragTyp,
)
from app.repositories.antrag_repo import AntragRepo
from app.repositories.audit_repo import AuditRepo
from app.services.antrag_service import antrag_audit_dict, antrag_response, ist_admin_user
from app.services.audit_history_helper import actor_role_for, record_change_history

logger = structlog.get_logger()

router = APIRouter(prefix="/antraege", tags=["Anträge"])


@router.patch("/{antrag_id}/stornieren", response_model=AntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def storniere_antrag(
    request: Request,
    antrag_id: uuid.UUID,
    data: AntragStornoRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Cancel an approved leave request (owner or admin, reason required, GoBD audit)."""
    antrag_repo = AntragRepo(db)
    antrag = await antrag_repo.get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")

    if antrag.user_id != current_user.user_id and not ist_admin_user(current_user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")

    if antrag.typ in (AntragTyp.KRANK.value, AntragTyp.KRANK_OHNE_LFZ.value):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Krankmeldungen sind Anzeigen (§5 EFZG) und können nicht storniert werden",
        )

    if antrag.status == AntragStatus.STORNIERT.value:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Antrag wurde bereits storniert",
        )

    if antrag.status != AntragStatus.GENEHMIGT.value:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Nur genehmigte Anträge können storniert werden",
        )

    old_status = antrag.status
    before_dict = antrag_audit_dict(antrag)
    storniert_am = datetime.now(timezone.utc)

    try:
        updated = await antrag_repo.stornieren(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            storniert_von=current_user.user_id,
            storniert_am=storniert_am,
            storno_grund=data.grund,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="storniere_antrag",
            entitaet_typ="antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": old_status},
            neuer_wert={
                "status": AntragStatus.STORNIERT.value,
                "storno_grund": data.grund,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="antrag",
            entity_id=antrag_id,
            action="STORNO",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=updated.von_datum,
            reason=data.grund,
            before_dict=before_dict,
            after_dict=antrag_audit_dict(updated),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("storniere_antrag_persist_failed", tenant_id=str(tenant_id), antrag_id=str(antrag_id))
        raise

    return antrag_response(updated)
