"""
TimeStamps Backend - Leistungen (Auftrags-Leistungskatalog) Router (MS 2)
CRUD for Leistungen je Auftrag (Schicht B: Nachkalkulation/Faktura).

Persistenz (D3): Repo-Pattern wie auftraege.py — AuditLog atomar in
derselben Transaktion. Writes sind admin-only, Lesen fuer alle
Mandanten-User (Buchungs-UI braucht den Katalog).
Der interne Sammelauftrag darf Leistungen haben (Werkstattzeit etc.).
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from app.core.limiter import limiter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import uuid

from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragsLeistung
from app.models.buchung_schemas import (
    LeistungCreateRequest,
    LeistungResponse,
    LeistungUpdateRequest,
    compute_kategorie,
)
from app.core.auth import get_current_user, get_current_tenant_id, require_admin, TokenPayload
from app.db.database import get_db
from app.repositories.auftrag_repo import AuftragRepo
from app.repositories.auftrag_leistung_repo import AuftragsLeistungRepo
from app.repositories.audit_repo import AuditRepo
from app.routers.auftraege_helfer import assert_auftrag_sichtbar
from app.core.rate_limits import RATE_LIMITS
import structlog

logger = structlog.get_logger()

router = APIRouter(tags=["Leistungen"])


def _leistung_response(leistung: AuftragsLeistung) -> LeistungResponse:
    """Map an ORM AuftragsLeistung to its API response schema."""
    ist_prod = bool(getattr(leistung, "ist_produktiv", True))
    ist_bez = bool(getattr(leistung, "ist_bezahlt", True))
    return LeistungResponse(
        id=leistung.id,
        auftrag_id=leistung.auftrag_id,
        tenant_id=leistung.tenant_id,
        name=leistung.name or leistung.kurztext or leistung.pos_nummer or "Leistung",
        code=leistung.code,
        beschreibung=leistung.beschreibung,
        einheit=leistung.einheit or "h",
        stundensatz=(
            float(leistung.stundensatz)
            if leistung.stundensatz is not None
            else None
        ),
        ist_produktiv=ist_prod,
        ist_bezahlt=ist_bez,
        kategorie=compute_kategorie(ist_prod, ist_bez),
        ist_standard=leistung.ist_standard,
        is_active=leistung.is_active,
        created_at=leistung.created_at,
    )


async def _get_tenant_auftrag(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload,
) -> Auftrag:
    auftrag = await AuftragRepo(db).get(tenant_id=tenant_id, auftrag_id=auftrag_id)
    if auftrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag not found")
    return await assert_auftrag_sichtbar(
        db, current_user=current_user, tenant_id=tenant_id, auftrag=auftrag
    )


# =============================================================================
# LIST LEISTUNGEN JE AUFTRAG
# =============================================================================


@router.get(
    "/auftraege/{auftrag_id}/leistungen",
    response_model=List[LeistungResponse],
)
@limiter.limit(RATE_LIMITS["history"])
async def list_leistungen(
    request: Request,
    auftrag_id: uuid.UUID,
    nur_aktive: bool = Query(True),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """List Leistungen des Auftrags (Standard-Leistungen zuerst)."""
    await _get_tenant_auftrag(db, tenant_id, auftrag_id, current_user)
    leistungen = await AuftragsLeistungRepo(db).list(
        tenant_id=tenant_id, auftrag_id=auftrag_id, nur_aktive=nur_aktive
    )
    return [_leistung_response(leistung) for leistung in leistungen]


# =============================================================================
# CREATE LEISTUNG (ADMIN ONLY)
# =============================================================================


@router.post(
    "/auftraege/{auftrag_id}/leistungen",
    response_model=LeistungResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def create_leistung(
    request: Request,
    auftrag_id: uuid.UUID,
    data: LeistungCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Create a Leistung on an auftrag — admin only."""
    await _get_tenant_auftrag(db, tenant_id, auftrag_id, current_user)

    repo = AuftragsLeistungRepo(db)
    try:
        if data.ist_standard:
            # nur eine Standard-Leistung je Auftrag
            await repo.loese_standard_auf(
                tenant_id=tenant_id, auftrag_id=auftrag_id
            )
        leistung = await repo.create(
            tenant_id=tenant_id,
            auftrag_id=auftrag_id,
            name=data.name,
            code=data.code,
            beschreibung=data.beschreibung,
            einheit=data.einheit,
            stundensatz=data.stundensatz,
            ist_produktiv=data.ist_produktiv,
            ist_bezahlt=data.ist_bezahlt,
            ist_standard=data.ist_standard,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_leistung",
            entitaet_typ="auftrag_leistung",
            entitaet_id=leistung.id,
            neuer_wert={
                "auftrag_id": str(auftrag_id),
                "name": data.name,
                "einheit": data.einheit,
                "ist_produktiv": data.ist_produktiv,
                "ist_bezahlt": data.ist_bezahlt,
                "ist_standard": data.ist_standard,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Leistung with this name already exists on this auftrag",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "create_leistung_persist_failed",
            tenant_id=str(tenant_id),
            auftrag_id=str(auftrag_id),
        )
        raise

    return _leistung_response(leistung)


# =============================================================================
# UPDATE LEISTUNG (ADMIN ONLY)
# =============================================================================


@router.patch("/leistungen/{leistung_id}", response_model=LeistungResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_leistung(
    request: Request,
    leistung_id: uuid.UUID,
    data: LeistungUpdateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Update a Leistung — admin only. stundensatz=null entfernt den
    Satz; ist_standard=true hebt den bisherigen Standard des Auftrags auf."""
    repo = AuftragsLeistungRepo(db)
    existing = await repo.get(tenant_id=tenant_id, leistung_id=leistung_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leistung not found")

    try:
        if data.ist_standard:
            await repo.loese_standard_auf(
                tenant_id=tenant_id, auftrag_id=existing.auftrag_id
            )
        updated = await repo.update(
            tenant_id=tenant_id,
            leistung_id=leistung_id,
            name=data.name,
            code=data.code,
            beschreibung=data.beschreibung,
            einheit=data.einheit,
            stundensatz=data.stundensatz,
            stundensatz_entfernen=("stundensatz" in data.model_fields_set and data.stundensatz is None),
            ist_produktiv=data.ist_produktiv,
            ist_bezahlt=data.ist_bezahlt,
            ist_standard=data.ist_standard,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="update_leistung",
            entitaet_typ="auftrag_leistung",
            entitaet_id=leistung_id,
            alt_wert={"name": existing.name, "einheit": existing.einheit},
            neuer_wert={
                "name": data.name,
                "einheit": data.einheit,
                "ist_produktiv": data.ist_produktiv,
                "ist_bezahlt": data.ist_bezahlt,
                "ist_standard": data.ist_standard,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Leistung with this name already exists on this auftrag",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "update_leistung_persist_failed",
            tenant_id=str(tenant_id),
            leistung_id=str(leistung_id),
        )
        raise

    return _leistung_response(updated)


# =============================================================================
# DEACTIVATE LEISTUNG (ADMIN ONLY, SOFT DELETE)
# =============================================================================


@router.delete("/leistungen/{leistung_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def deactivate_leistung(
    request: Request,
    leistung_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Soft delete (is_active=False) — bestehende Buchungen behalten
    ihren Referenzwert (auftrag_leistung_id ON DELETE SET NULL greift
    nicht, Historie bleibt konsistent)."""
    repo = AuftragsLeistungRepo(db)
    existing = await repo.get(tenant_id=tenant_id, leistung_id=leistung_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leistung not found")

    try:
        await repo.soft_delete(tenant_id=tenant_id, leistung_id=leistung_id)

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="deactivate_leistung",
            entitaet_typ="auftrag_leistung",
            entitaet_id=leistung_id,
            alt_wert={"is_active": True},
            neuer_wert={"is_active": False},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "deactivate_leistung_persist_failed",
            tenant_id=str(tenant_id),
            leistung_id=str(leistung_id),
        )
        raise

    return None
