"""TimeStamps Backend - GPS & OpenStreetMap Router.

Umfasst:
- Mandanten-GPS-Einstellungen (/settings/gps, admin only + AuditLog)
- Leichtgewichtige Mitarbeiter-Policy (/gps/policy)
- Schicht-Wegpunkt- & Routen-Auswertung (/gps/schicht-auswertung, Department-RBAC + Redaction)
- OpenStreetMap-Adresssuche (/auftraege/geocode)
- Mehrfach-Standorte pro Auftrag (/auftraege/{auftrag_id}/standorte CRUD + AuditLog)
"""
from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.abteilung_rbac import load_allowed_kolonne_ids, resolve_department_scope
from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.auftrag import Auftrag
from app.models.auftrag_standort import AuftragStandort
from app.repositories.audit_repo import AuditRepo
from app.repositories.auftrag_repo import AuftragRepo
from app.repositories.auftrag_standort_repo import AuftragStandortRepo
from app.schemas.gps import (
    AuftragStandortCreateRequest,
    AuftragStandortResponse,
    AuftragStandortUpdateRequest,
    GeocodeSearchResponse,
    GpsPolicyResponse,
    GpsSchichtAuswertungResponse,
    GpsSettingsPutRequest,
    GpsSettingsResponse,
)
from app.services.geocoding_service import GeocodingService, GeocodingUnavailableError
from app.services.gps_service import GpsService
from app.services.gps_settings_service import GpsSettingsService
from app.services.ist_abgleich_tag import tageszeitraum
from app.utils.schichtpaarung import LOKALE_ZEITZONE

logger = structlog.get_logger()

router = APIRouter(tags=["GPS & OpenStreetMap"])

STANDORT_WRITE_ROLES = frozenset({"admin", "disponent", "projektleiter"})


def _audit_kontext(request: Request) -> dict:
    return {
        "ip_adresse": request.client.host if request.client else None,
        "user_agent": request.headers.get("User-Agent"),
    }


def _standort_response(row: AuftragStandort) -> AuftragStandortResponse:
    return AuftragStandortResponse(
        id=row.id,
        tenant_id=row.tenant_id,
        auftrag_id=row.auftrag_id,
        name=row.name,
        adresse=row.adresse,
        lat=float(row.lat),
        lng=float(row.lng),
        radius_green_m=row.radius_green_m,
        radius_yellow_m=row.radius_yellow_m,
        is_primary=bool(row.is_primary),
        is_active=bool(row.is_active),
        created_at=row.created_at,
    )


async def _assert_auftrag_access(
    db: AsyncSession,
    *,
    current_user: TokenPayload,
    tenant_id: uuid.UUID,
    auftrag_id: uuid.UUID,
    for_write: bool,
) -> Auftrag:
    auftrag = await AuftragRepo(db).get(tenant_id=tenant_id, auftrag_id=auftrag_id)
    if auftrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Auftrag not found")

    mitarbeiter = getattr(current_user, "mitarbeiter", None)
    rolle = (getattr(mitarbeiter, "rolle", None) or "admin") if mitarbeiter else "admin"

    if for_write and rolle not in STANDORT_WRITE_ROLES:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Standorte duerfen nur von Verwaltung/Disposition gepflegt werden",
        )

    if mitarbeiter is not None and auftrag.kolonne_id is not None:
        scope = await resolve_department_scope(db, current_user)
        allowed_kols = await load_allowed_kolonne_ids(
            db, scope, getattr(mitarbeiter, "kolonne_id", None)
        )
        if allowed_kols is not None and auftrag.kolonne_id not in allowed_kols:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Zugriff ausserhalb der eigenen Abteilung oder Kolonne nicht erlaubt",
            )
    return auftrag


# =============================================================================
# ADMIN SETTINGS (/settings/gps)
# =============================================================================


@router.get("/settings/gps", response_model=GpsSettingsResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def gps_settings_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktuelle mandantenbezogene GPS- & OSM-Konfiguration."""
    return await GpsSettingsService(db).view(tenant_id)


@router.put("/settings/gps", response_model=GpsSettingsResponse)
@limiter.limit(RATE_LIMITS["update"])
async def gps_settings_speichern(
    request: Request,
    data: GpsSettingsPutRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """GPS-Add-on, Radien, Genauigkeitsschwelle & Sichtbarkeits-Matrix speichern (mit AuditLog)."""
    try:
        resp = await GpsSettingsService(db).save(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            **_audit_kontext(request),
        )
        await db.commit()
        return resp
    except Exception:
        await db.rollback()
        logger.error("gps_settings_persist_failed", tenant_id=str(tenant_id))
        raise


# =============================================================================
# EMPLOYEE POLICY & ROUTE EVALUATION (/gps/*)
# =============================================================================


@router.get("/gps/policy", response_model=GpsPolicyResponse)
@limiter.limit(RATE_LIMITS["history"])
async def gps_policy_lesen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktive GPS-Stempel-Policy fuer den angemeldeten Benutzer."""
    return await GpsService(db).get_policy(tenant_id=tenant_id, current_user=current_user)


@router.get("/gps/schicht-auswertung", response_model=GpsSchichtAuswertungResponse)
@limiter.limit(RATE_LIMITS["history"])
async def gps_schicht_auswertung(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(None, description="Ziel-Mitarbeiter (Default: selbst)"),
    von_datum: Optional[date] = Query(None, description="Startdatum (Europe/Berlin)"),
    bis_datum: Optional[date] = Query(None, description="Enddatum (Europe/Berlin)"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Chronologische Schicht-Wegpunkte & Zonen-Auswertung unter Department-RBAC."""
    heute = datetime.now(LOKALE_ZEITZONE).date()
    von_d = von_datum or heute
    bis_d = bis_datum or von_d
    if bis_d < von_d:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="bis_datum darf nicht vor von_datum liegen")
    if (bis_d - von_d).days > 31:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Maximal 31 Tage je Kartenabruf")

    von_dt, bis_dt = tageszeitraum(von_d, bis_d)
    target_uid = user_id or current_user.user_id
    return await GpsService(db).build_schicht_auswertung(
        current_user=current_user,
        tenant_id=tenant_id,
        target_user_id=target_uid,
        von_dt=von_dt,
        bis_dt=bis_dt,
    )


# =============================================================================
# GEOCODING & MULTI-STANDORTE JE AUFTRAG (/auftraege/geocode, /auftraege/{id}/standorte)
# =============================================================================


@router.get("/auftraege/geocode", response_model=GeocodeSearchResponse)
@limiter.limit(RATE_LIMITS["history"])
async def geocode_adresse(
    request: Request,
    q: str = Query(..., min_length=3, max_length=200),
    limit: int = Query(5, ge=1, le=8),
    current_user: TokenPayload = Depends(get_current_user),
):
    """OpenStreetMap Nominatim Adresssuche fuer Auftragspins (Verwaltung/Disposition)."""
    mitarbeiter = getattr(current_user, "mitarbeiter", None)
    rolle = (getattr(mitarbeiter, "rolle", None) or "admin") if mitarbeiter else "admin"
    if rolle not in STANDORT_WRITE_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Adresssuche nur fuer Verwaltung/Disposition")
    try:
        items = await GeocodingService().search(q, limit=limit)
        return GeocodeSearchResponse(results=items, service_reachable=True)
    except GeocodingUnavailableError as exc:
        return GeocodeSearchResponse(results=[], service_reachable=False, message=str(exc))


@router.get("/auftraege/{auftrag_id}/standorte", response_model=List[AuftragStandortResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_auftrag_standorte(
    request: Request,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Alle aktiven Standort-Pins eines Auftrags."""
    await _assert_auftrag_access(
        db, current_user=current_user, tenant_id=tenant_id, auftrag_id=auftrag_id, for_write=False
    )
    rows = await AuftragStandortRepo(db).list_for_auftrag(
        tenant_id=tenant_id, auftrag_id=auftrag_id, nur_aktive=True
    )
    return [_standort_response(r) for r in rows]


@router.post(
    "/auftraege/{auftrag_id}/standorte",
    response_model=AuftragStandortResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def create_auftrag_standort(
    request: Request,
    auftrag_id: uuid.UUID,
    data: AuftragStandortCreateRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Neuen Standort-Pin am Auftrag anlegen (mit AuditLog)."""
    await _assert_auftrag_access(
        db, current_user=current_user, tenant_id=tenant_id, auftrag_id=auftrag_id, for_write=True
    )
    try:
        row = await AuftragStandortRepo(db).create(
            tenant_id=tenant_id,
            auftrag_id=auftrag_id,
            name=data.name,
            adresse=data.adresse,
            lat=data.lat,
            lng=data.lng,
            radius_green_m=data.radius_green_m,
            radius_yellow_m=data.radius_yellow_m,
            is_primary=data.is_primary,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="auftrag_standort_create",
            entitaet_typ="auftrag_standort",
            entitaet_id=row.id,
            neuer_wert={
                "auftrag_id": str(auftrag_id),
                "name": row.name,
                "lat": float(row.lat),
                "lng": float(row.lng),
                "radius_green_m": row.radius_green_m,
                "radius_yellow_m": row.radius_yellow_m,
                "is_primary": row.is_primary,
            },
            **_audit_kontext(request),
        )
        await db.commit()
        return _standort_response(row)
    except Exception:
        await db.rollback()
        logger.error("create_auftrag_standort_failed", auftrag_id=str(auftrag_id))
        raise


@router.patch(
    "/auftraege/{auftrag_id}/standorte/{standort_id}",
    response_model=AuftragStandortResponse,
)
@limiter.limit(RATE_LIMITS["update"])
async def update_auftrag_standort(
    request: Request,
    auftrag_id: uuid.UUID,
    standort_id: uuid.UUID,
    data: AuftragStandortUpdateRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Auftrags-Standort (Position, Name, Radien, Primaer-Pin) anpassen."""
    await _assert_auftrag_access(
        db, current_user=current_user, tenant_id=tenant_id, auftrag_id=auftrag_id, for_write=True
    )
    repo = AuftragStandortRepo(db)
    existing = await repo.get(tenant_id=tenant_id, auftrag_id=auftrag_id, standort_id=standort_id)
    if existing is None or not existing.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Standort not found")

    alt_wert = {
        "name": existing.name,
        "lat": float(existing.lat),
        "lng": float(existing.lng),
        "radius_green_m": existing.radius_green_m,
        "radius_yellow_m": existing.radius_yellow_m,
        "is_primary": existing.is_primary,
    }
    try:
        updated = await repo.update(
            existing,
            name=data.name,
            adresse=data.adresse,
            lat=data.lat,
            lng=data.lng,
            radius_green_m=data.radius_green_m,
            radius_yellow_m=data.radius_yellow_m,
            clear_radii=data.clear_radii,
            is_primary=data.is_primary,
        )
        if updated.radius_green_m is not None and updated.radius_yellow_m is not None:
            if updated.radius_yellow_m <= updated.radius_green_m:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="radius_yellow_m muss groesser als radius_green_m sein",
                )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="auftrag_standort_update",
            entitaet_typ="auftrag_standort",
            entitaet_id=updated.id,
            alt_wert=alt_wert,
            neuer_wert={
                "name": updated.name,
                "lat": float(updated.lat),
                "lng": float(updated.lng),
                "radius_green_m": updated.radius_green_m,
                "radius_yellow_m": updated.radius_yellow_m,
                "is_primary": updated.is_primary,
            },
            **_audit_kontext(request),
        )
        await db.commit()
        return _standort_response(updated)
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.error("update_auftrag_standort_failed", standort_id=str(standort_id))
        raise


@router.delete(
    "/auftraege/{auftrag_id}/standorte/{standort_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit(RATE_LIMITS["delete"])
async def delete_auftrag_standort(
    request: Request,
    auftrag_id: uuid.UUID,
    standort_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Standort-Pin deaktivieren (Soft Delete + AuditLog fuer historische Wegpunkte)."""
    await _assert_auftrag_access(
        db, current_user=current_user, tenant_id=tenant_id, auftrag_id=auftrag_id, for_write=True
    )
    repo = AuftragStandortRepo(db)
    existing = await repo.get(tenant_id=tenant_id, auftrag_id=auftrag_id, standort_id=standort_id)
    if existing is None or not existing.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Standort not found")
    try:
        await repo.soft_delete(existing)
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="auftrag_standort_delete",
            entitaet_typ="auftrag_standort",
            entitaet_id=existing.id,
            alt_wert={"name": existing.name, "is_active": True},
            neuer_wert={"is_active": False},
            **_audit_kontext(request),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("delete_auftrag_standort_failed", standort_id=str(standort_id))
        raise
