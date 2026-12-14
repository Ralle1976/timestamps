"""
TimeStamps Backend - Monatsabschluss Router (MS 12)

3-Stufen-Monatsabschluss: Mitarbeiter-Freigabe (self) → Vorgesetzten-
Prüfung mit Blocker-Checkliste (admin) → Lohn-Festschreibung (admin).
Festgeschriebene Monate sind eingefroren.
"""
from datetime import datetime, timezone
import uuid
from typing import List

import structlog
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    assert_target_user_access,
    load_scoped_user_ids,
    resolve_department_scope,
)
from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
    require_lohn_oder_pruefer,
    require_lohn_schreiber,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.schemas.monatsabschluss import (
    BlockerEintrag,
    ChecklisteResponse,
    FestgehaltUpdateRequest,
    FestgehaltUpdateResponse,
    FreigabeRequest,
    MonatsStatusResponse,
    MonatsabschlussResponse,
    PeriodenCockpitResponse,
    PruefungRequest,
    RetroDeltaCreate,
    RetroDeltaOut,
    UebersichtZeile,
)
from app.services.monatsabschluss_service import (
    BlockerVorhandenError,
    blocker_checkliste,
    erstelle_retro_delta,
    liste_retro_deltas,
    lohn_festschreibung,
    mitarbeiter_freigabe,
    perioden_cockpit,
    setze_festgehalt,
    status_fuer_user,
    uebersicht,
    vorgesetzt_pruefung,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/monatsabschluesse", tags=["Monatsabschluss"])

# Route order: static routes before {user_id} paths.


def _abschluss_response(abschluss) -> MonatsabschlussResponse:
    """Map a closure row to its API response schema."""
    now = datetime.now(timezone.utc)
    return MonatsabschlussResponse(
        id=abschluss.id,
        tenant_id=abschluss.tenant_id,
        user_id=abschluss.user_id,
        jahr=abschluss.jahr,
        monat=abschluss.monat,
        stufe=abschluss.stufe,
        freigabe_am=abschluss.freigabe_am,
        freigabe_kommentar=abschluss.freigabe_kommentar,
        geprueft_am=abschluss.geprueft_am,
        geprueft_von=abschluss.geprueft_von,
        blocker_snapshot=abschluss.blocker_snapshot,
        arbzg_verstoesse_bestaetigt=abschluss.arbzg_verstoesse_bestaetigt,
        festgeschrieben_am=abschluss.festgeschrieben_am,
        festgeschrieben_von=abschluss.festgeschrieben_von,
        created_at=abschluss.created_at or now,
        updated_at=abschluss.updated_at or now,
    )


def _checkliste_response(c: dict) -> ChecklisteResponse:
    """Map the blocker checklist dict to its API response schema."""
    return ChecklisteResponse(
        ok=c["ok"],
        blocker=[BlockerEintrag(**b) for b in c["blocker"]],
        arbzg_anzahl=c["arbzg_anzahl"],
    )


# =============================================================================
# PERSOENLICHER STATUS + FREIGABE (self)
# =============================================================================


@router.get("/status", response_model=MonatsStatusResponse)
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_status(
    request: Request,
    jahr: int = Query(..., ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Eigene 12-Monats-Status-Sicht eines Jahres (Stufe je Monat)"""
    logger.info(
        "get_monatsabschluss_status",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        jahr=jahr,
    )
    zeilen = await status_fuer_user(db, tenant_id, current_user.user_id, jahr)
    return MonatsStatusResponse(jahr=jahr, monate=zeilen)


@router.post("/{jahr}/{monat}/freigabe", response_model=MonatsabschlussResponse)
@limiter.limit(RATE_LIMITS["create"])  # Max 30 requests/minute
async def freigabe_monat(
    request: Request,
    data: FreigabeRequest,
    jahr: int = Path(..., ge=2000, le=2100),
    monat: int = Path(..., ge=1, le=12),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Stufe 1: eigene Freigabe des Monats; bereits festgeschrieben → 409"""
    logger.info(
        "post_monatsabschluss_freigabe",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        jahr=jahr,
        monat=monat,
    )

    try:
        abschluss = await mitarbeiter_freigabe(
            db, tenant_id, current_user.user_id, jahr, monat, kommentar=data.kommentar
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="monatsabschluss_freigabe",
            entitaet_typ="monatsabschluss",
            entitaet_id=abschluss.id,
            alt_wert=None,
            neuer_wert={"jahr": jahr, "monat": monat, "stufe": abschluss.stufe},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "monatsabschluss_freigabe_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_monatsabschluss_freigabe", tenant_id=str(tenant_id), id=str(abschluss.id))
    return _abschluss_response(abschluss)


# =============================================================================
# ADMIN: PRUEFUNG, CHECKLISTE, UEBERSICHT, FESTSCHREIBUNG
# =============================================================================


@router.get("/uebersicht", response_model=List[UebersichtZeile])
@limiter.limit(RATE_LIMITS["admin"])  # Max 100 requests/minute
async def get_uebersicht(
    request: Request,
    jahr: int = Query(..., ge=2000, le=2100),
    monat: int = Query(..., ge=1, le=12),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Alle aktiven Mitarbeiter eines Monats mit Stufe/ArbZG-Status (Admin)"""
    logger.info(
        "get_monatsabschluss_uebersicht",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        jahr=jahr,
        monat=monat,
    )
    zeilen = await uebersicht(db, tenant_id, jahr, monat)
    return [UebersichtZeile(**z) for z in zeilen]


@router.get("/{user_id}/{jahr}/{monat}/checkliste", response_model=ChecklisteResponse)
@limiter.limit(RATE_LIMITS["admin"])  # Max 100 requests/minute
async def get_checkliste(
    request: Request,
    user_id: uuid.UUID,
    jahr: int = Path(..., ge=2000, le=2100),
    monat: int = Path(..., ge=1, le=12),
    current_user: TokenPayload = Depends(require_lohn_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Blocker-Checkliste eines Mitarbeiters für einen Monat (Admin,
    Vorschau vor der Prüfung): offene Schichten, fehlende Stempel,
    offene Anträge/Korrekturen, unbestätigte ArbZG-Verstöße"""
    logger.info(
        "get_monatsabschluss_checkliste",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        target=str(user_id),
        jahr=jahr,
        monat=monat,
    )
    checkliste = await blocker_checkliste(
        db, tenant_id, user_id, jahr, monat, include_r8_wave3a=True
    )
    return _checkliste_response(checkliste)


@router.post("/{user_id}/{jahr}/{monat}/pruefung", response_model=MonatsabschlussResponse)
@limiter.limit(RATE_LIMITS["admin"])  # Max 100 requests/minute
async def pruefung_monat(
    request: Request,
    user_id: uuid.UUID,
    data: PruefungRequest,
    jahr: int = Path(..., ge=2000, le=2100),
    monat: int = Path(..., ge=1, le=12),
    current_user: TokenPayload = Depends(require_lohn_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Stufe 2: Vorgesetzten-Prüfung (Admin); Stufe 1 fehlt → 409,
    offene Blocker → 409 mit Checkliste als Detail, festgeschrieben → 409.
    Mit ArbZG-Verstößen nur nach ausdrücklicher Kenntnisnahme."""
    logger.info(
        "post_monatsabschluss_pruefung",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        target=str(user_id),
        jahr=jahr,
        monat=monat,
    )

    try:
        abschluss = await vorgesetzt_pruefung(
            db, tenant_id, user_id, jahr, monat,
            geprueft_von=current_user.user_id,
            arbzg_bestaetigt=data.arbzg_bestaetigt,
            include_r8_wave3a=True,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="monatsabschluss_pruefung",
            entitaet_typ="monatsabschluss",
            entitaet_id=abschluss.id,
            alt_wert=None,
            neuer_wert={
                "jahr": jahr,
                "monat": monat,
                "stufe": abschluss.stufe,
                "arbzg_bestaetigt": data.arbzg_bestaetigt,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except BlockerVorhandenError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=e.checkliste)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "monatsabschluss_pruefung_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_monatsabschluss_pruefung", tenant_id=str(tenant_id), id=str(abschluss.id))
    return _abschluss_response(abschluss)


@router.post("/{user_id}/{jahr}/{monat}/festschreibung", response_model=MonatsabschlussResponse)
@limiter.limit(RATE_LIMITS["admin"])  # Max 100 requests/minute
async def festschreibung_monat(
    request: Request,
    user_id: uuid.UUID,
    jahr: int = Path(..., ge=2000, le=2100),
    monat: int = Path(..., ge=1, le=12),
    current_user: TokenPayload = Depends(require_lohn_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Stufe 3: Lohn-Festschreibung (Admin); Stufe 2 fehlt → 409,
    danach ist der Monat eingefroren"""
    logger.info(
        "post_monatsabschluss_festschreibung",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        target=str(user_id),
        jahr=jahr,
        monat=monat,
    )

    try:
        abschluss = await lohn_festschreibung(
            db, tenant_id, user_id, jahr, monat,
            festgeschrieben_von=current_user.user_id,
            include_r8_wave3a=True,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="monatsabschluss_festschreibung",
            entitaet_typ="monatsabschluss",
            entitaet_id=abschluss.id,
            alt_wert=None,
            neuer_wert={
                "jahr": jahr,
                "monat": monat,
                "stufe": abschluss.stufe,
                "verreichte_tage_snapshot": str(abschluss.verreichte_tage_snapshot)
                if abschluss.verreichte_tage_snapshot is not None
                else None,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except BlockerVorhandenError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=e.checkliste)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "monatsabschluss_festschreibung_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info("audit_monatsabschluss_festschreibung", tenant_id=str(tenant_id), id=str(abschluss.id))
    return _abschluss_response(abschluss)


@router.get("/periode-cockpit", response_model=PeriodenCockpitResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def get_periode_cockpit(
    request: Request,
    jahr: int = Query(..., ge=2000, le=2100),
    monat: int = Query(..., ge=1, le=12),
    current_user: TokenPayload = Depends(require_lohn_oder_pruefer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """D6 Cockpit: OPEN / REVIEW_LOCKED / CLOSED_GOBD, R8-Blocker, Festgehalt-Schutz & Retro-Deltas."""
    scope = await resolve_department_scope(db, current_user)
    allowed_ids = await load_scoped_user_ids(db, scope)
    cockpit = await perioden_cockpit(db, tenant_id, jahr, monat)
    if allowed_ids is not None:
        zeilen = [z for z in cockpit["zeilen"] if uuid.UUID(str(z["user_id"])) in allowed_ids]
        deltas = [d for d in cockpit["retro_deltas"] if uuid.UUID(str(d["user_id"])) in allowed_ids]
        cockpit = {
            **cockpit,
            "zeilen": zeilen,
            "retro_deltas": deltas,
            "festgehalt_schutz_anzahl": sum(1 for z in zeilen if z.get("ist_festgehalt")),
        }
    return cockpit


@router.get("/retro-deltas", response_model=List[RetroDeltaOut])
@limiter.limit(RATE_LIMITS["admin"])
async def get_retro_deltas(
    request: Request,
    jahr: int = Query(..., ge=2000, le=2100),
    monat: int = Query(..., ge=1, le=12),
    current_user: TokenPayload = Depends(require_lohn_oder_pruefer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    scope = await resolve_department_scope(db, current_user)
    allowed_ids = await load_scoped_user_ids(db, scope)
    deltas = await liste_retro_deltas(db, tenant_id, jahr, monat)
    if allowed_ids is not None:
        deltas = [d for d in deltas if uuid.UUID(str(d["user_id"])) in allowed_ids]
    return deltas


@router.post("/retro-deltas", response_model=RetroDeltaOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def post_retro_delta(
    request: Request,
    data: RetroDeltaCreate,
    current_user: TokenPayload = Depends(require_lohn_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Legt ein Nachberechnungs-Delta fuer einen bereits geschlossenen Vormonat an."""
    scope = await resolve_department_scope(db, current_user)
    await assert_target_user_access(
        db, scope, data.user_id, for_write=True, allow_self=False
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "admin"
    try:
        out = await erstelle_retro_delta(
            db,
            tenant_id=tenant_id,
            user_id=data.user_id,
            ursprung_jahr=data.ursprung_jahr,
            ursprung_monat=data.ursprung_monat,
            ziel_jahr=data.ziel_jahr,
            ziel_monat=data.ziel_monat,
            datum_str=data.datum,
            lohnart=data.lohnart,
            stunden_delta=data.stunden_delta,
            grund=data.grund,
            actor_user_id=current_user.user_id,
            actor_role=rolle,
        )
        await db.commit()
        return out
    except LookupError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))


@router.patch("/mitarbeiter/{user_id}/festgehalt", response_model=FestgehaltUpdateResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def patch_festgehalt(
    request: Request,
    user_id: uuid.UUID,
    data: FestgehaltUpdateRequest,
    current_user: TokenPayload = Depends(require_lohn_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktiviert/deaktiviert Festgehalt-Doppelzahlungs-Schutz am Mitarbeiter (§5.3)."""
    scope = await resolve_department_scope(db, current_user)
    await assert_target_user_access(
        db, scope, user_id, for_write=True, allow_self=False
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "admin"
    try:
        ma = await setze_festgehalt(
            db,
            tenant_id=tenant_id,
            user_id=user_id,
            ist_festgehalt=data.ist_festgehalt,
            actor_user_id=current_user.user_id,
            actor_role=rolle,
            grund=data.grund,
        )
        await db.commit()
        return FestgehaltUpdateResponse(user_id=ma.id, ist_festgehalt=bool(ma.ist_festgehalt))
    except LookupError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
