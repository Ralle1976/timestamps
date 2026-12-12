"""
TimeStamps Backend - Urlaubskonten Router (MS 12)

Jahres-Urlaubskonten: Admin pflegt Anspruch/Übertrag/Beschäftigungs-
fenster, Mitarbeiter sehen ihren eigenen Stand und prüfen Team-
Kollisionen vor dem Urlaub beantragen.
"""
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.schemas.urlaubskonto import (
    AbwesenheitsMatrixResponse,
    KontoMitStandResponse,
    KollisionResponse,
    UrlaubskontoCreateRequest,
    UrlaubskontoResponse,
    UrlaubskontoUpdateRequest,
)
from app.services.urlaubskonto_matrix_service import lade_abwesenheits_matrix
from app.services.urlaubskonto_service import (
    konto_aktualisieren,
    konto_erstellen,
    konto_holen,
    konto_stand,
    kollisionen_pruefen,
    konten_fuer_jahr,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/urlaubskonten", tags=["Urlaubskonten"])


def _konto_response(
    konto,
    *,
    mitarbeiter_name: Optional[str] = None,
    personalnummer: Optional[str] = None,
) -> UrlaubskontoResponse:
    """Map an account row to its API response schema."""
    now = datetime.now(timezone.utc)
    return UrlaubskontoResponse(
        id=konto.id,
        tenant_id=konto.tenant_id,
        user_id=konto.user_id,
        mitarbeiter_name=mitarbeiter_name,
        personalnummer=personalnummer,
        vertreter_id=konto.vertreter_id,
        jahr=konto.jahr,
        jahresanspruch_tage=float(konto.jahresanspruch_tage),
        uebertrag_tage=float(konto.uebertrag_tage),
        eintrittsdatum=konto.eintrittsdatum,
        austrittsdatum=konto.austrittsdatum,
        verfallen_am=konto.verfallen_am,
        verreichte_tage_snapshot=(
            float(konto.verreichte_tage_snapshot)
            if konto.verreichte_tage_snapshot is not None
            else None
        ),
        notiz=konto.notiz,
        created_at=konto.created_at or now,
        updated_at=konto.updated_at or now,
    )


def _konto_mit_stand(
    konto,
    stand: dict,
    *,
    mitarbeiter_name: Optional[str] = None,
    personalnummer: Optional[str] = None,
) -> KontoMitStandResponse:
    """Konto-Rohdaten + Live-Stand kombinieren."""
    return KontoMitStandResponse(
        konto=_konto_response(
            konto,
            mitarbeiter_name=mitarbeiter_name,
            personalnummer=personalnummer,
        ),
        stand=stand,
    )


async def _mitarbeiter_namen_map(
    db: AsyncSession, tenant_id: uuid.UUID, user_ids: List[uuid.UUID]
) -> Dict[uuid.UUID, Tuple[str, Optional[str]]]:
    if not user_ids:
        return {}
    rows = (
        await db.execute(
            select(Mitarbeiter.id, Mitarbeiter.name, Mitarbeiter.personalnummer).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id.in_(user_ids),
            )
        )
    ).all()
    return {uid: (name, pnr) for uid, name, pnr in rows}


def _konto_error_status(e: ValueError) -> int:
    """Doppel-Konto → 409, sonst Plausibilität (z.B. Vertreter=selbst) → 400."""
    return 409 if "bereits" in str(e) else 400


# =============================================================================
# EIGENER STAND + TEAM-KOLLISIONEN (self)
# =============================================================================


@router.get("/me", response_model=KontoMitStandResponse)
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_mein_konto(
    request: Request,
    jahr: Optional[int] = Query(None, ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Eigener Urlaubskonto-Stand (Jahresanspruch, anteilig, Übertrag,
    Verfall, verbraucht, verbleibend); ohne Konto → 404"""
    jahr_eff = jahr or date.today().year
    logger.info(
        "get_urlaubskonto_me",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        jahr=jahr_eff,
    )
    konto = await konto_holen(db, tenant_id, current_user.user_id, jahr_eff)
    if konto is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Kein Urlaubskonto für dieses Jahr vorhanden",
        )
    stand = await konto_stand(db, tenant_id, konto)
    namen = await _mitarbeiter_namen_map(db, tenant_id, [konto.user_id])
    name, pnr = namen.get(konto.user_id, (None, None))
    await db.commit()
    return _konto_mit_stand(konto, stand, mitarbeiter_name=name, personalnummer=pnr)


@router.get("/kollisionen", response_model=List[KollisionResponse])
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_kollisionen(
    request: Request,
    von: date = Query(...),
    bis: date = Query(...),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Team-Kollisionen für einen Zeitraum (genehmigte Abwesenheiten von
    Kollegen inkl. eingetragenem Vertreter), Vertreter zuerst."""
    logger.info(
        "get_urlaubskonto_kollisionen",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        von=str(von),
        bis=str(bis),
    )
    try:
        kollisionen = await kollisionen_pruefen(db, tenant_id, current_user.user_id, von, bis)
    except PermissionError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    await db.commit()
    return [
        KollisionResponse(
            user_id=k["user_id"],
            name=k["name"],
            typ=k["typ"],
            von_datum=k["von_datum"],
            bis_datum=k["bis_datum"],
            ist_vertreter=k["ist_vertreter"],
        )
        for k in kollisionen
    ]


@router.get("/matrix", response_model=AbwesenheitsMatrixResponse)
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_abwesenheits_matrix(
    request: Request,
    von: Optional[date] = Query(None, description="Startdatum (Default: Wochenanfang)"),
    bis: Optional[date] = Query(None, description="Enddatum (Default: von + 13 Tage)"),
    kolonne_id: Optional[uuid.UUID] = Query(None, description="Optionaler Kolonnen-Filter"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Mitarbeiter-Zeitachsen-Matrix (1W / 2W / 4W / Monat) inkl. Kollisionen
    und Lohn-Wertung aller 5 Fehlzeitgruppen (U, K, K0, ÜA, SF)."""
    heute = date.today()
    eff_von = von or (heute - timedelta(days=heute.weekday()))
    eff_bis = bis or (eff_von + timedelta(days=13))
    try:
        daten = await lade_abwesenheits_matrix(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            von=eff_von,
            bis=eff_bis,
            kolonne_id=kolonne_id,
        )
    except PermissionError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    await db.commit()
    return AbwesenheitsMatrixResponse.model_validate(daten)


# =============================================================================
# ADMIN: KONTEN VERWALTEN
# =============================================================================


@router.get("", response_model=List[KontoMitStandResponse])
@limiter.limit(RATE_LIMITS["history"])  # Max 60 requests/minute
async def get_konten(
    request: Request,
    jahr: int = Query(..., ge=2000, le=2100),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Alle Urlaubskonten eines Jahres mit Live-Stand (Admin)"""
    logger.info(
        "get_urlaubskonten",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        jahr=jahr,
    )
    konten = await konten_fuer_jahr(db, tenant_id, jahr)
    namen = await _mitarbeiter_namen_map(db, tenant_id, [k.user_id for k in konten])
    result = []
    for konto in konten:
        stand = await konto_stand(db, tenant_id, konto)
        name, pnr = namen.get(konto.user_id, (None, None))
        result.append(
            _konto_mit_stand(konto, stand, mitarbeiter_name=name, personalnummer=pnr)
        )
    result.sort(key=lambda r: (r.konto.mitarbeiter_name or "", str(r.konto.user_id)))
    await db.commit()
    return result


@router.post("", response_model=KontoMitStandResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])  # Max 30 requests/minute
async def create_konto(
    request: Request,
    data: UrlaubskontoCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Urlaubskonto anlegen (Admin); doppeltes Konto → 409,
    Vertreter = Person selbst → 400"""
    logger.info(
        "create_urlaubskonto",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        target=str(data.user_id),
        jahr=data.jahr,
    )

    try:
        konto = await konto_erstellen(
            db, tenant_id,
            user_id=data.user_id,
            jahr=data.jahr,
            jahresanspruch_tage=data.jahresanspruch_tage,
            uebertrag_tage=data.uebertrag_tage,
            vertreter_id=data.vertreter_id,
            eintrittsdatum=data.eintrittsdatum,
            austrittsdatum=data.austrittsdatum,
            verfallen_am=data.verfallen_am,
            notiz=data.notiz,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="urlaubskonto_create",
            entitaet_typ="urlaubskonto",
            entitaet_id=konto.id,
            alt_wert=None,
            neuer_wert={
                "user_id": str(konto.user_id),
                "jahr": konto.jahr,
                "jahresanspruch_tage": float(konto.jahresanspruch_tage),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except ValueError as e:
        await db.rollback()
        raise HTTPException(_konto_error_status(e), str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "create_urlaubskonto_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    stand = await konto_stand(db, tenant_id, konto)
    namen = await _mitarbeiter_namen_map(db, tenant_id, [konto.user_id])
    name, pnr = namen.get(konto.user_id, (None, None))
    logger.info("audit_urlaubskonto_create", tenant_id=str(tenant_id), id=str(konto.id))
    return _konto_mit_stand(konto, stand, mitarbeiter_name=name, personalnummer=pnr)


@router.patch("/{konto_id}", response_model=KontoMitStandResponse)
@limiter.limit(RATE_LIMITS["update"])  # Max 60 requests/minute
async def update_konto(
    request: Request,
    konto_id: uuid.UUID,
    data: UrlaubskontoUpdateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Urlaubskonto ändern (Admin); unbekannt → 404,
    Vertreter = Person selbst → 400"""
    logger.info(
        "update_urlaubskonto",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        id=str(konto_id),
    )

    felder = data.model_dump(exclude_unset=True)
    try:
        konto = await konto_aktualisieren(db, tenant_id, konto_id, **felder)
        if konto is None:
            await db.rollback()
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Urlaubskonto nicht gefunden")

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="urlaubskonto_update",
            entitaet_typ="urlaubskonto",
            entitaet_id=konto.id,
            alt_wert=None,
            neuer_wert={k: str(v) for k, v in felder.items()},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except HTTPException:
        raise
    except ValueError as e:
        await db.rollback()
        raise HTTPException(_konto_error_status(e), str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "update_urlaubskonto_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    stand = await konto_stand(db, tenant_id, konto)
    namen = await _mitarbeiter_namen_map(db, tenant_id, [konto.user_id])
    name, pnr = namen.get(konto.user_id, (None, None))
    logger.info("audit_urlaubskonto_update", tenant_id=str(tenant_id), id=str(konto.id))
    return _konto_mit_stand(konto, stand, mitarbeiter_name=name, personalnummer=pnr)
