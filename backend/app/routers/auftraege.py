"""
TimeStamps Backend - Aufträge (Projects/Jobs) Router
CRUD for projects/job sites incl. kolonne_id assignment (AUF-023).

Persistenz (D3): Repo-Pattern wie antraege.py — AuditLog atomar in
derselben Transaktion. Status-Werte folgen dem DB-Constraint
check_status_values ('aktiv', 'pausiert', 'abgeschlossen', 'archiviert')
— nicht den historisch dokumentierten, aber nie in der DB existierenden
Werten (offen/in_bearbeitung/abgebrochen).
"""
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from app.core.limiter import limiter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from app.models.auftrag import Auftrag
from app.models.schemas import (
    AuftragCreateRequest,
    AuftragResponse,
)
from app.schemas.gps import AuftragStandortResponse
from app.core.auth import get_current_user, get_current_tenant_id, require_tenant_admin, TokenPayload
from app.core.abteilung_rbac import load_allowed_kolonne_ids, resolve_department_scope
from app.db.database import get_db
from app.repositories.auftrag_repo import AuftragRepo, AUFTRAG_STATUSES
from app.repositories.auftrag_standort_repo import AuftragStandortRepo
from app.repositories.audit_repo import AuditRepo
from app.core.rate_limits import RATE_LIMITS
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/auftraege", tags=["Aufträge"])


def _standort_to_schema(s) -> AuftragStandortResponse:
    return AuftragStandortResponse(
        id=s.id,
        tenant_id=s.tenant_id,
        auftrag_id=s.auftrag_id,
        name=s.name,
        adresse=s.adresse,
        lat=float(s.lat),
        lng=float(s.lng),
        radius_green_m=s.radius_green_m,
        radius_yellow_m=s.radius_yellow_m,
        is_primary=bool(s.is_primary),
        is_active=bool(s.is_active),
        created_at=s.created_at,
    )


def _auftrag_response(auftrag: Auftrag, standorte: Optional[list] = None) -> AuftragResponse:
    """Map an ORM Auftrag to its API response schema."""
    sites = standorte if standorte is not None else (getattr(auftrag, "standorte", None) or [])
    return AuftragResponse(
        id=auftrag.id,
        name=auftrag.name,
        nummer=auftrag.nummer,
        beschreibung=auftrag.beschreibung,
        kunde=auftrag.kunde,
        adresse=auftrag.adresse,
        start_datum=auftrag.start_datum,
        ende_datum=auftrag.ende_datum,
        status=auftrag.status,
        budget_stunden=(
            float(auftrag.budget_stunden)
            if auftrag.budget_stunden is not None
            else None
        ),
        is_active=auftrag.is_active,
        created_at=auftrag.created_at,
        kolonne_id=auftrag.kolonne_id,
        typ=auftrag.typ,
        standorte=[_standort_to_schema(s) for s in sites if getattr(s, "is_active", True)],
    )


async def _validate_kolonne(repo: AuftragRepo, tenant_id: uuid.UUID, kolonne_id: uuid.UUID):
    """Zugewiesene Kolonne muss im eigenen Mandanten existieren."""
    kolonne = await repo.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if kolonne is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="kolonne_id references no kolonne in this tenant",
        )


async def _resolve_allowed_kolonnen(
    db: AsyncSession,
    current_user: TokenPayload,
) -> Optional[set[uuid.UUID]]:
    """Return allowed kolonne IDs for non-tenant-wide roles, or None if tenant-wide."""
    if not (
        isinstance(current_user, TokenPayload)
        or getattr(current_user, "mitarbeiter", None) is not None
    ):
        return None
    scope = await resolve_department_scope(db, current_user)
    primary_kol = getattr(getattr(current_user, "mitarbeiter", None), "kolonne_id", None)
    return await load_allowed_kolonne_ids(db, scope, primary_kol)


# =============================================================================
# LIST AUFTRÄGE
# =============================================================================


@router.get("", response_model=List[AuftragResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_auftraege(
    request: Request,
    is_active: Optional[bool] = Query(None),
    status_filter: Optional[str] = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """List aufträge of the tenant (optional is_active/status filters)."""
    if status_filter is not None and status_filter not in AUFTRAG_STATUSES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid status. Allowed: {', '.join(AUFTRAG_STATUSES)}",
        )

    repo = AuftragRepo(db)
    auftraege = await repo.list(
        tenant_id=tenant_id, is_active=is_active, status_filter=status_filter
    )
    allowed_kols = await _resolve_allowed_kolonnen(db, current_user)
    if allowed_kols is not None:
        auftraege = [
            a for a in auftraege if a.kolonne_id is None or a.kolonne_id in allowed_kols
        ]
    standorte_fn = getattr(repo, "list_standorte_map", None)
    standorte_map = (
        await standorte_fn(tenant_id=tenant_id, auftrag_ids=[a.id for a in auftraege])
        if callable(standorte_fn) and auftraege
        else {}
    )
    return [_auftrag_response(a, standorte_map.get(a.id, [])) for a in auftraege]


# =============================================================================
# CREATE AUFTRAG (ADMIN ONLY)
# =============================================================================


@router.post("", response_model=AuftragResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_auftrag(
    request: Request,
    data: AuftragCreateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Create an auftrag — admin only. kolonne_id (AUF-023) wird gegen
    den Mandanten validiert."""
    logger.info(
        "create_auftrag",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        name=data.name,
        nummer=data.nummer,
    )

    repo = AuftragRepo(db)

    if data.kolonne_id is not None:
        await _validate_kolonne(repo, tenant_id, data.kolonne_id)

    try:
        auftrag = await repo.create(
            tenant_id=tenant_id,
            name=data.name,
            nummer=data.nummer,
            beschreibung=data.beschreibung,
            kunde=data.kunde,
            adresse=data.adresse,
            start_datum=data.start_datum,
            ende_datum=data.ende_datum,
            budget_stunden=(
                Decimal(str(data.budget_stunden))
                if data.budget_stunden is not None
                else None
            ),
            kolonne_id=data.kolonne_id,
        )

        created_sites = []
        if data.standort is not None:
            site = await AuftragStandortRepo(db).create(
                tenant_id=tenant_id,
                auftrag_id=auftrag.id,
                name=data.standort.name,
                adresse=data.standort.adresse or data.adresse,
                lat=data.standort.lat,
                lng=data.standort.lng,
                radius_green_m=data.standort.radius_green_m,
                radius_yellow_m=data.standort.radius_yellow_m,
                is_primary=True,
            )
            created_sites = [site]

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_auftrag",
            entitaet_typ="auftrag",
            entitaet_id=auftrag.id,
            neuer_wert={
                "name": data.name,
                "nummer": data.nummer,
                "status": "aktiv",
                "kolonne_id": str(data.kolonne_id) if data.kolonne_id else None,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except IntegrityError:
        await db.rollback()
        # unique_tenant_auftrag_nummer
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Auftrag with this nummer already exists in the tenant",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "create_auftrag_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    return _auftrag_response(auftrag, created_sites)


# =============================================================================
# GET SINGLE AUFTRAG
# =============================================================================


@router.get("/{auftrag_id}", response_model=AuftragResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_auftrag(
    request: Request,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Get a single auftrag. Cross-tenant access returns 404."""
    repo = AuftragRepo(db)
    auftrag = await repo.get(tenant_id=tenant_id, auftrag_id=auftrag_id)
    if auftrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag not found")

    if auftrag.kolonne_id is not None:
        allowed_kols = await _resolve_allowed_kolonnen(db, current_user)
        if allowed_kols is not None and auftrag.kolonne_id not in allowed_kols:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Zugriff außerhalb der eigenen Abteilung oder Kolonne nicht erlaubt",
            )

    standorte_fn = getattr(repo, "list_standorte_map", None)
    standorte_map = (
        await standorte_fn(tenant_id=tenant_id, auftrag_ids=[auftrag.id])
        if callable(standorte_fn)
        else {}
    )
    return _auftrag_response(auftrag, standorte_map.get(auftrag.id, []))


# =============================================================================
# UPDATE AUFTRAG (ADMIN ONLY)
# =============================================================================


@router.patch("/{auftrag_id}", response_model=AuftragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_auftrag(
    request: Request,
    auftrag_id: uuid.UUID,
    data: AuftragCreateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Update an auftrag — admin only (inkl. kolonne_id-Zuweisung)."""
    logger.info(
        "update_auftrag",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        auftrag_id=str(auftrag_id),
    )

    repo = AuftragRepo(db)

    if data.kolonne_id is not None:
        await _validate_kolonne(repo, tenant_id, data.kolonne_id)

    existing = await repo.get(tenant_id=tenant_id, auftrag_id=auftrag_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag not found")

    old_values = {
        "name": existing.name,
        "nummer": existing.nummer,
        "kolonne_id": str(existing.kolonne_id) if existing.kolonne_id else None,
    }

    try:
        updated = await repo.update(
            tenant_id=tenant_id,
            auftrag_id=auftrag_id,
            name=data.name,
            nummer=data.nummer,
            beschreibung=data.beschreibung,
            kunde=data.kunde,
            adresse=data.adresse,
            start_datum=data.start_datum,
            ende_datum=data.ende_datum,
            budget_stunden=(
                Decimal(str(data.budget_stunden))
                if data.budget_stunden is not None
                else None
            ),
            kolonne_id=data.kolonne_id,
            kolonne_setzen=data.kolonne_id is not None,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="update_auftrag",
            entitaet_typ="auftrag",
            entitaet_id=auftrag_id,
            alt_wert=old_values,
            neuer_wert={
                "name": data.name,
                "nummer": data.nummer,
                "kolonne_id": str(data.kolonne_id) if data.kolonne_id else None,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Auftrag with this nummer already exists in the tenant",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "update_auftrag_persist_failed",
            tenant_id=str(tenant_id),
            auftrag_id=str(auftrag_id),
        )
        raise

    standorte_fn = getattr(repo, "list_standorte_map", None)
    standorte_map = (
        await standorte_fn(tenant_id=tenant_id, auftrag_ids=[updated.id])
        if callable(standorte_fn)
        else {}
    )
    return _auftrag_response(updated, standorte_map.get(updated.id, []))


# =============================================================================
# UPDATE AUFTRAG STATUS (ADMIN ONLY)
# =============================================================================


@router.patch("/{auftrag_id}/status", response_model=AuftragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_auftrag_status(
    request: Request,
    auftrag_id: uuid.UUID,
    new_status: str,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Update auftrag status — admin only. Erlaubte Werte gemäss
    DB-Constraint check_status_values (siehe Modul-Docstring)."""
    if new_status not in AUFTRAG_STATUSES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid status. Allowed: {', '.join(AUFTRAG_STATUSES)}",
        )

    logger.info(
        "update_auftrag_status",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        auftrag_id=str(auftrag_id),
        new_status=new_status,
    )

    repo = AuftragRepo(db)
    existing = await repo.get(tenant_id=tenant_id, auftrag_id=auftrag_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag not found")

    # MS 2: interner Auftrag bleibt aktiv und buchbar
    if existing.typ == "intern" and new_status != "aktiv":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Interner Sammelauftrag bleibt aktiv und buchbar",
        )

    old_status = existing.status

    try:
        updated = await repo.set_status(
            tenant_id=tenant_id, auftrag_id=auftrag_id, status=new_status
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="update_auftrag_status",
            entitaet_typ="auftrag",
            entitaet_id=auftrag_id,
            alt_wert={"status": old_status},
            neuer_wert={"status": new_status},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "update_auftrag_status_persist_failed",
            tenant_id=str(tenant_id),
            auftrag_id=str(auftrag_id),
        )
        raise

    standorte_fn = getattr(repo, "list_standorte_map", None)
    standorte_map = (
        await standorte_fn(tenant_id=tenant_id, auftrag_ids=[updated.id])
        if callable(standorte_fn)
        else {}
    )
    return _auftrag_response(updated, standorte_map.get(updated.id, []))


# =============================================================================
# DEACTIVATE AUFTRAG (ADMIN ONLY, SOFT DELETE)
# =============================================================================


@router.delete("/{auftrag_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def deactivate_auftrag(
    request: Request,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Soft delete (is_active=False) — preserves historical data integrity
    (Zeiteinträge referenzieren auftrag_id weiter)."""
    repo = AuftragRepo(db)
    existing = await repo.get(tenant_id=tenant_id, auftrag_id=auftrag_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag not found")

    # MS 2: interner Sammelauftrag ist nicht lösch-/deaktivierbar
    if existing.typ == "intern":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Interner Sammelauftrag kann nicht deaktiviert werden",
        )

    try:
        await repo.soft_delete(tenant_id=tenant_id, auftrag_id=auftrag_id)

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="deactivate_auftrag",
            entitaet_typ="auftrag",
            entitaet_id=auftrag_id,
            alt_wert={"is_active": True},
            neuer_wert={"is_active": False},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "deactivate_auftrag_persist_failed",
            tenant_id=str(tenant_id),
            auftrag_id=str(auftrag_id),
        )
        raise

    return None


# =============================================================================
# GET AUFTRAG STATISTICS — ehrliche 501
# =============================================================================


@router.get("/{auftrag_id}/stats", response_model=dict)
@limiter.limit(RATE_LIMITS["history"])
async def get_auftrag_stats(
    request: Request,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Ehrliche 501: Ist-Stunden pro Auftrag erfordern eine auftrag-
    bezogene Schicht-Paarung. `arbeitstag` (D1) aggregiert pro User/Tag
    ohne Auftrag-Bezug, `zeiteintrag` speichert Events ohne Dauer —
    Summieren wäre Fake. Kommt mit dem auftragsbezogenen Ist-Abgleich."""
    raise HTTPException(
        status.HTTP_501_NOT_IMPLEMENTED,
        detail=(
            "Auftrags-Statistiken erfordern auftragsbezogene Ist-Stunden "
            "(arbeitstag ohne auftrag_id-Bezug, Zeiteinträge ohne Dauer) — "
            "bis dahin ehrlich nicht implementiert statt Fake-Nullen."
        ),
    )
