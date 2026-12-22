"""
TimeStamps Backend - Urlaubskonten Router (MS 12): Kontenverwaltung

Jahres-Urlaubskonten: Admins pflegen Anspruch/Übertrag/Beschäftigungsfenster
und lesen die Liste eines Jahres. Jede Route verlangt require_admin. Die
Abfragen für alle Angemeldeten liegen in urlaubskonten_abfragen.py, das
Bewegungs-Ledger (+/- Tage, Storno) in urlaubskonten_bewegungen.py, beide auf
demselben Prefix.
"""
import uuid
from typing import List

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_admin
from app.core.identity import assert_mitarbeiter_im_mandanten
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.routers.urlaubskonten_common import (
    _konto_mit_stand,
    _mitarbeiter_namen_map,
    _stamm_angaben,
)
from app.schemas.urlaubskonto import (
    KontoMitStandResponse,
    UrlaubskontoCreateRequest,
    UrlaubskontoUpdateRequest,
)
from app.services.urlaubskonto_batch_service import konten_staende_batch
from app.services.urlaubskonto_fenster_service import audit_werte, fenster_fuer_anlage, stamm_fenster
from app.services.urlaubskonto_service import (
    is_duplicate_konto_integrity_error,
    konto_aktualisieren,
    konto_erstellen,
    konto_stand,
    konten_fuer_jahr_seite,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/urlaubskonten", tags=["Urlaubskonten"])


def _konto_error_status(e: ValueError) -> int:
    """Doppel-Konto → 409, sonst Plausibilität (z.B. Vertreter=selbst) → 400."""
    return 409 if "bereits" in str(e) else 400


# =============================================================================
# ADMIN: KONTEN VERWALTEN
# =============================================================================


@router.get("", response_model=List[KontoMitStandResponse])
@limiter.limit(RATE_LIMITS["history"])  # Max 300 requests/minute
async def get_konten(
    request: Request,
    response: Response,
    jahr: int = Query(..., ge=2000, le=2100),
    q: str | None = Query(None, max_length=120, description="Suche nach Name oder Personalnummer"),
    limit: int | None = Query(None, ge=1, le=500, description="Maximale Anzahl Konten je Seite"),
    offset: int = Query(0, ge=0, description="Start-Offset fuer Paging"),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Alle Urlaubskonten eines Jahres mit Live-Stand im O(1)-Batch (Admin)"""
    logger.info(
        "get_urlaubskonten",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        jahr=jahr,
    )
    rows, total = await konten_fuer_jahr_seite(
        db,
        tenant_id,
        jahr,
        q=q,
        limit=limit,
        offset=offset,
    )
    staende = await konten_staende_batch(
        db,
        tenant_id,
        [konto for konto, _, _, _ in rows],
        jahr=jahr,
    )
    # Der Vertreter kommt aus dem Stammsatz im Mandanten, nicht aus der Auswahl der
    # aktiven Mitarbeiter: Ein ausgeschiedener Vertreter fehlt dort (#222).
    vertreter = await _mitarbeiter_namen_map(
        db, tenant_id, [konto.vertreter_id for konto, _, _, _ in rows]
    )
    result = []
    for konto, name, pnr, aktiv in rows:
        v_name, _, v_aktiv = vertreter.get(konto.vertreter_id, (None, None, None))
        result.append(
            _konto_mit_stand(
                konto,
                staende[konto.user_id],
                mitarbeiter_name=name,
                personalnummer=pnr,
                mitarbeiter_aktiv=aktiv,
                vertreter_name=v_name,
                vertreter_aktiv=v_aktiv,
            )
        )
    response.headers["X-Total-Count"] = str(total)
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
    Vertreter = Person selbst → 400, Mitarbeiter oder Vertreter außerhalb
    des Mandanten → 404"""
    logger.info(
        "create_urlaubskonto",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        target=str(data.user_id),
        jahr=data.jahr,
    )

    await assert_mitarbeiter_im_mandanten(
        db, tenant_id, {"Mitarbeiter": data.user_id, "Vertreter": data.vertreter_id}
    )

    # Blank dates take the employment window of the employee master (#117).
    eintritt, austritt = fenster_fuer_anlage(
        (data.eintrittsdatum, data.austrittsdatum),
        await stamm_fenster(db, tenant_id, data.user_id),
    )

    try:
        konto = await konto_erstellen(
            db, tenant_id,
            user_id=data.user_id,
            jahr=data.jahr,
            jahresanspruch_tage=data.jahresanspruch_tage,
            uebertrag_tage=data.uebertrag_tage,
            vertreter_id=data.vertreter_id,
            eintrittsdatum=eintritt,
            austrittsdatum=austritt,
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
    except IntegrityError as e:
        await db.rollback()
        if is_duplicate_konto_integrity_error(e):
            raise HTTPException(status.HTTP_409_CONFLICT, f"Es existiert bereits ein Urlaubskonto für {data.jahr}")
        logger.error("create_urlaubskonto_persist_failed", tenant_id=str(tenant_id), user_id=str(current_user.user_id))
        raise
    except Exception:
        await db.rollback()
        logger.error("create_urlaubskonto_persist_failed", tenant_id=str(tenant_id), user_id=str(current_user.user_id))
        raise

    stand = await konto_stand(db, tenant_id, konto)
    angaben = await _stamm_angaben(db, tenant_id, konto)
    logger.info("audit_urlaubskonto_create", tenant_id=str(tenant_id), id=str(konto.id))
    return _konto_mit_stand(konto, stand, **angaben)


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
    Vertreter = Person selbst → 400, Vertreter außerhalb des Mandanten → 404,
    Austritt vor Eintritt → 422 (im Body) bzw. 400 (ein Datum im Patch gegen
    den Speicherstand; ein Patch ohne Datum lässt ein Alt-Fenster gelten)"""
    logger.info(
        "update_urlaubskonto",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        id=str(konto_id),
    )

    felder = data.model_dump(exclude_unset=True)
    await assert_mitarbeiter_im_mandanten(
        db, tenant_id, {"Vertreter": felder.get("vertreter_id")}
    )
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
            neuer_wert=audit_werte(felder),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except HTTPException:
        raise
    except ValueError as e:
        await db.rollback()
        raise HTTPException(_konto_error_status(e), str(e))
    except IntegrityError as e:
        await db.rollback()
        if is_duplicate_konto_integrity_error(e):
            raise HTTPException(status.HTTP_409_CONFLICT, f"Es existiert bereits ein Urlaubskonto für {data.jahr}")
        logger.error("update_urlaubskonto_persist_failed", tenant_id=str(tenant_id), user_id=str(current_user.user_id))
        raise
    except Exception:
        await db.rollback()
        logger.error(
            "update_urlaubskonto_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    stand = await konto_stand(db, tenant_id, konto)
    angaben = await _stamm_angaben(db, tenant_id, konto)
    logger.info("audit_urlaubskonto_update", tenant_id=str(tenant_id), id=str(konto.id))
    return _konto_mit_stand(konto, stand, **angaben)
