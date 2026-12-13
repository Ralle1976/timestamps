"""
TimeStamps Backend - Abwesenheiten Router (MS 12)

Mandant-pflegbarer DACH-Abwesenheitskatalog (Antragstypen mit Rechts-
hinweisen, genehmigung_noetig steuert Antrag vs. Anzeige) und
mandantweite Betriebsferien. Der Standardkatalog (12 Arten) wird beim
ersten Lesezugriff lazily eingesät (abwesenheitskatalog_service).
"""
import uuid
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.abwesenheit import Abwesenheitsart
from app.repositories.audit_repo import AuditRepo
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.schemas.abwesenheit import (
    AbwesenheitsartCreateRequest,
    AbwesenheitsartResponse,
    AbwesenheitsartUpdateRequest,
    BetriebsferienCreateRequest,
    BetriebsferienResponse,
    JahresKatalogResponse,
)
from app.services.abwesenheitskatalog_service import (
    betriebsferien_erstellen,
    betriebsferien_lesen,
    betriebsferien_loeschen,
    eintrag_aktualisieren,
    eintrag_erstellen,
    katalog_lesen,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/abwesenheiten", tags=["Abwesenheiten"])


def _art_response(art) -> AbwesenheitsartResponse:
    """Map a catalog entry to its API response schema."""
    return AbwesenheitsartResponse(
        id=art.id,
        tenant_id=art.tenant_id,
        code=art.code,
        bezeichnung=art.bezeichnung,
        kategorie=art.kategorie,
        genehmigung_noetig=art.genehmigung_noetig,
        aktiv=art.aktiv,
        max_tage_jahr=art.max_tage_jahr,
        bezahlt=art.bezahlt,
        farbe=art.farbe,
        hinweis=art.hinweis,
        created_at=art.created_at,
        updated_at=art.updated_at,
    )


def _ferien_response(ferien) -> BetriebsferienResponse:
    """Map a closure period to its API response schema."""
    return BetriebsferienResponse(
        id=ferien.id,
        tenant_id=ferien.tenant_id,
        von_datum=ferien.von_datum,
        bis_datum=ferien.bis_datum,
        bezeichnung=ferien.bezeichnung,
        jahr=ferien.jahr,
        created_at=ferien.created_at,
    )


def _value_error_status(e: ValueError) -> int:
    """Doppel-Code/Overlap sind Konflikte (409), Format-/Plausibilität 400."""
    return 409 if "bereits belegt" in str(e) or "Überlappt" in str(e) else 400


def _art_audit(art) -> Optional[dict]:
    if art is None or not isinstance(getattr(art, "code", None), str):
        return None
    return {
        "code": art.code,
        "bezeichnung": art.bezeichnung,
        "kategorie": art.kategorie,
        "genehmigung_noetig": art.genehmigung_noetig,
        "aktiv": art.aktiv,
        "max_tage_jahr": art.max_tage_jahr,
        "bezahlt": art.bezahlt,
        "farbe": art.farbe,
        "hinweis": art.hinweis,
    }


def _ferien_audit(ferien) -> Optional[dict]:
    if ferien is None:
        return None
    return {
        "von_datum": ferien.von_datum,
        "bis_datum": ferien.bis_datum,
        "bezeichnung": ferien.bezeichnung,
        "jahr": ferien.jahr,
    }


# =============================================================================
# KATALOG (READ mit Auto-Seed, WRITE admin)
# =============================================================================


@router.get("", response_model=JahresKatalogResponse)
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_katalog(
    request: Request,
    nur_aktiv: bool = True,
    jahr: Optional[int] = Query(None, ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Abwesenheitskatalog + Betriebsferien lesen (Auth, Tenant-Isolation).
    Erster Zugriff säät den 12-Arten-Standardkatalog automatisch."""
    logger.info(
        "get_abwesenheitskatalog",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        nur_aktiv=nur_aktiv,
        jahr=jahr,
    )

    eintraege = await katalog_lesen(db, tenant_id, nur_aktiv=nur_aktiv)
    ferien = await betriebsferien_lesen(db, tenant_id, jahr)
    await db.commit()  # persistiert den Seed des Erstzugriffs

    return JahresKatalogResponse(
        katalog=[_art_response(a) for a in eintraege],
        betriebsferien=[_ferien_response(f) for f in ferien],
    )


@router.post("", response_model=AbwesenheitsartResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])  # Max 30 requests/minute
async def create_art(
    request: Request,
    data: AbwesenheitsartCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Katalog-Eintrag anlegen (Admin); doppelter Code → 409"""
    logger.info(
        "create_abwesenheitsart",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        code=data.code,
    )

    try:
        art = await eintrag_erstellen(
            db, tenant_id,
            code=data.code,
            bezeichnung=data.bezeichnung,
            kategorie=data.kategorie,
            genehmigung_noetig=data.genehmigung_noetig,
            bezahlt=data.bezahlt,
            max_tage_jahr=data.max_tage_jahr,
            farbe=data.farbe,
            hinweis=data.hinweis,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="abwesenheitsart_create",
            entitaet_typ="abwesenheitsart",
            entitaet_id=art.id,
            alt_wert=None,
            neuer_wert={"code": art.code, "bezeichnung": art.bezeichnung},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="abwesenheitsart",
            entity_id=art.id,
            action="CREATE",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            before_dict=None,
            after_dict=_art_audit(art),
        )
        await db.commit()
    except ValueError as e:
        await db.rollback()
        raise HTTPException(_value_error_status(e), str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "create_abwesenheitsart_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_abwesenheitsart_create", tenant_id=str(tenant_id), code=art.code)
    return _art_response(art)


@router.patch("/katalog/{code}", response_model=AbwesenheitsartResponse)
@limiter.limit(RATE_LIMITS["update"])  # Max 60 requests/minute
async def update_art(
    request: Request,
    code: str,
    data: AbwesenheitsartUpdateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Katalog-Eintrag ändern (Admin); unbekannter Code → 404.
    `aktiv=False` deaktiviert, der Code selbst bleibt stabil."""
    logger.info(
        "update_abwesenheitsart",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        code=code,
    )

    felder = data.model_dump(exclude_unset=True)
    try:
        existing = await db.scalar(
            select(Abwesenheitsart).where(
                Abwesenheitsart.tenant_id == tenant_id,
                Abwesenheitsart.code == code,
            )
        )
        before_dict = _art_audit(existing)
        art = await eintrag_aktualisieren(db, tenant_id, code, **felder)
        if art is None:
            await db.rollback()
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Abwesenheitsart nicht gefunden")

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="abwesenheitsart_update",
            entitaet_typ="abwesenheitsart",
            entitaet_id=art.id,
            alt_wert=None,
            neuer_wert=felder,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        after_dict = _art_audit(art)
        action = (
            "DEACTIVATE"
            if before_dict and before_dict.get("aktiv") and after_dict and not after_dict.get("aktiv")
            else "UPDATE"
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="abwesenheitsart",
            entity_id=art.id,
            action=action,
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            before_dict=before_dict,
            after_dict=after_dict,
        )
        await db.commit()
    except HTTPException:
        raise
    except ValueError as e:
        await db.rollback()
        raise HTTPException(_value_error_status(e), str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "update_abwesenheitsart_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_abwesenheitsart_update", tenant_id=str(tenant_id), code=art.code)
    return _art_response(art)


# =============================================================================
# BETRIEBSFERIEN (READ, WRITE admin)
# =============================================================================


@router.get("/betriebsferien", response_model=List[BetriebsferienResponse])
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_betriebsferien(
    request: Request,
    jahr: Optional[int] = Query(None, ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Betriebsferien lesen, optional auf ein Jahr gefiltert"""
    logger.info(
        "get_betriebsferien",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        jahr=jahr,
    )
    ferien = await betriebsferien_lesen(db, tenant_id, jahr)
    return [_ferien_response(f) for f in ferien]


@router.post("/betriebsferien", response_model=BetriebsferienResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])  # Max 30 requests/minute
async def create_betriebsferien(
    request: Request,
    data: BetriebsferienCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Betriebsferien anlegen (Admin); Überlappung → 409, falscher Zeitraum → 400"""
    logger.info(
        "create_betriebsferien",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        von=str(data.von_datum),
        bis=str(data.bis_datum),
    )

    try:
        ferien = await betriebsferien_erstellen(
            db, tenant_id,
            von_datum=data.von_datum,
            bis_datum=data.bis_datum,
            bezeichnung=data.bezeichnung,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="betriebsferien_create",
            entitaet_typ="betriebsferien",
            entitaet_id=ferien.id,
            alt_wert=None,
            neuer_wert={
                "von_datum": ferien.von_datum.isoformat(),
                "bis_datum": ferien.bis_datum.isoformat(),
                "bezeichnung": ferien.bezeichnung,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="betriebsferien",
            entity_id=ferien.id,
            action="CREATE",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=ferien.von_datum,
            before_dict=None,
            after_dict=_ferien_audit(ferien),
        )
        await db.commit()
    except ValueError as e:
        await db.rollback()
        raise HTTPException(_value_error_status(e), str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "create_betriebsferien_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_betriebsferien_create", tenant_id=str(tenant_id), id=str(ferien.id))
    return _ferien_response(ferien)


@router.delete("/betriebsferien/{ferien_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])  # Max 10 requests/minute
async def delete_betriebsferien(
    request: Request,
    ferien_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Betriebsferien löschen (Admin); unbekannt → 404"""
    logger.info(
        "delete_betriebsferien",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        id=str(ferien_id),
    )

    try:
        ferien = await betriebsferien_loeschen(db, tenant_id, ferien_id)
        if ferien is None:
            await db.rollback()
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Betriebsferien nicht gefunden")

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="betriebsferien_delete",
            entitaet_typ="betriebsferien",
            entitaet_id=ferien.id,
            alt_wert={
                "von_datum": ferien.von_datum.isoformat(),
                "bis_datum": ferien.bis_datum.isoformat(),
                "bezeichnung": ferien.bezeichnung,
            },
            neuer_wert=None,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="betriebsferien",
            entity_id=ferien.id,
            action="DELETE",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=ferien.von_datum,
            before_dict=_ferien_audit(ferien),
            after_dict=None,
        )
        await db.commit()
    except HTTPException:
        raise
    except Exception:
        await db.rollback()
        logger.error(
            "delete_betriebsferien_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_betriebsferien_delete", tenant_id=str(tenant_id), id=str(ferien_id))
