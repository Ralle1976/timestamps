"""
TimeStamps Backend - Zertifikat Router (MS 13), /api/v1/zertifikate

TUEV/UVV, first aid and training certificates of the employees with their
expiry. Reserved to admin and shift lead (require_admin) - the same boundary
the certificate hint uses for the backoffice. A certificate is deactivated,
never deleted.
"""
import uuid
from datetime import datetime
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    load_allowed_kolonne_ids,
    load_scoped_user_ids,
    resolve_department_scope,
)
from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.hinweise import (
    ZertifikatCreateRequest,
    ZertifikatPatchRequest,
    ZertifikatResponse,
)
from app.services.zertifikat_service import ZertifikatFehler, ZertifikatService
from app.utils.schichtpaarung import LOKALE_ZEITZONE

logger = structlog.get_logger()

router = APIRouter(prefix="/zertifikate", tags=["Zertifikate (MS 13)"])


def _heute():
    return datetime.now(LOKALE_ZEITZONE).date()


def _kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


def _http(exc: ZertifikatFehler) -> HTTPException:
    return HTTPException(exc.status_code, detail={"message": exc.message})


async def _require_zertifikate_zugriff(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if (
        not actor
        or not getattr(actor, "is_active", True)
        or getattr(actor, "rolle", None) not in ("admin", "kolonnenführer")
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Admin- oder Kolonnenführer-Berechtigung erforderlich",
        )
    return current_user


_require_zertifikate_leser = _require_zertifikate_zugriff


async def _kolonnenfuehrer_mitarbeiter_ids(
    db: AsyncSession,
    current_user: TokenPayload,
) -> Optional[set[uuid.UUID]]:
    """Liefert erlaubte Mitarbeiter-IDs fuer Kolonnenfuehrer; None fuer Admin (mandantenweit)."""
    rolle = getattr(current_user.mitarbeiter, "rolle", None)
    if rolle != "kolonnenführer":
        return None
    scope = await resolve_department_scope(db, current_user)
    await load_allowed_kolonne_ids(
        db, scope, getattr(current_user.mitarbeiter, "kolonne_id", None)
    )
    allowed_users = await load_scoped_user_ids(db, scope)
    if allowed_users is None:
        return {current_user.user_id}
    return set(allowed_users) | {current_user.user_id}


@router.get("", response_model=list[ZertifikatResponse])
@limiter.limit(RATE_LIMITS["history"])
async def liste(
    request: Request,
    mitarbeiter_id: Optional[uuid.UUID] = Query(default=None),
    ablaufend_in_tage: Optional[int] = Query(default=None, ge=0, le=3650),
    current_user: TokenPayload = Depends(_require_zertifikate_zugriff),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """All certificates; admin sees tenant-wide, kolonnenfuehrer sees crew-scoped."""
    allowed_users = await _kolonnenfuehrer_mitarbeiter_ids(db, current_user)
    if allowed_users is not None and mitarbeiter_id is not None and mitarbeiter_id not in allowed_users:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Kein Zugriff auf Zertifikate ausserhalb der eigenen Kolonne",
        )

    rows = await ZertifikatService(db).liste(
        tenant_id=tenant_id,
        heute=_heute(),
        mitarbeiter_id=mitarbeiter_id,
        ablaufend_in_tage=ablaufend_in_tage,
    )
    if allowed_users is not None:
        return [r for r in rows if r.mitarbeiter_id in allowed_users]
    return rows


@router.post("", response_model=ZertifikatResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def anlegen(
    request: Request,
    data: ZertifikatCreateRequest,
    current_user: TokenPayload = Depends(_require_zertifikate_zugriff),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    allowed_users = await _kolonnenfuehrer_mitarbeiter_ids(db, current_user)
    if allowed_users is not None and data.mitarbeiter_id not in allowed_users:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Kein Zugriff auf Zertifikate ausserhalb der eigenen Kolonne",
        )
    try:
        zertifikat = await ZertifikatService(db).anlegen(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            heute=_heute(),
            **_kontext(request),
        )
        await db.commit()
    except ZertifikatFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("zertifikat_anlegen_failed", tenant_id=str(tenant_id))
        raise
    return zertifikat


@router.patch("/{zertifikat_id}", response_model=ZertifikatResponse)
@limiter.limit(RATE_LIMITS["update"])
async def aendern(
    request: Request,
    zertifikat_id: uuid.UUID,
    data: ZertifikatPatchRequest,
    current_user: TokenPayload = Depends(_require_zertifikate_zugriff),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Only the fields that are sent change; null clears a date or the note."""
    service = ZertifikatService(db)
    allowed_users = await _kolonnenfuehrer_mitarbeiter_ids(db, current_user)
    if allowed_users is not None:
        if data.mitarbeiter_id is not None and data.mitarbeiter_id not in allowed_users:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Kein Zugriff auf Zertifikate ausserhalb der eigenen Kolonne",
            )
        repo = getattr(service, "repo", None)
        if repo is not None and callable(getattr(repo, "get", None)):
            existing = await repo.get(tenant_id=tenant_id, zertifikat_id=zertifikat_id)
            if existing is not None and existing.mitarbeiter_id not in allowed_users:
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    detail="Kein Zugriff auf Zertifikate ausserhalb der eigenen Kolonne",
                )
    try:
        zertifikat = await service.aendern(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            zertifikat_id=zertifikat_id,
            data=data,
            heute=_heute(),
            **_kontext(request),
        )
        await db.commit()
    except ZertifikatFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("zertifikat_aendern_failed", tenant_id=str(tenant_id))
        raise
    return zertifikat


@router.delete("/{zertifikat_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def deaktivieren(
    request: Request,
    zertifikat_id: uuid.UUID,
    current_user: TokenPayload = Depends(_require_zertifikate_zugriff),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Sets is_active = false; the row stays."""
    service = ZertifikatService(db)
    allowed_users = await _kolonnenfuehrer_mitarbeiter_ids(db, current_user)
    if allowed_users is not None:
        repo = getattr(service, "repo", None)
        if repo is not None and callable(getattr(repo, "get", None)):
            existing = await repo.get(tenant_id=tenant_id, zertifikat_id=zertifikat_id)
            if existing is not None and existing.mitarbeiter_id not in allowed_users:
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    detail="Kein Zugriff auf Zertifikate ausserhalb der eigenen Kolonne",
                )
    try:
        await service.deaktivieren(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            zertifikat_id=zertifikat_id,
            **_kontext(request),
        )
        await db.commit()
    except ZertifikatFehler as exc:
        await db.rollback()
        raise _http(exc)
    except Exception:
        await db.rollback()
        logger.error("zertifikat_deaktivieren_failed", tenant_id=str(tenant_id))
        raise
    return Response(status_code=status.HTTP_204_NO_CONTENT)
