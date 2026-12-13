"""
TimeStamps Backend - Arbeitszeitkonto Router (Ist-Abgleich, D1)

Lese-Endpunkte für die Tages-/Monatsabgleichsdaten und der admin-only
Recalc-Trigger. Identity: get_current_user löst JWT-sub zentral auf
(app/core/identity) — current_user.user_id IST bereits mitarbeiter.id.
Admins geben fremde mitarbeiter.id explizit an.
"""
import re
import uuid
from datetime import date
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from app.core.limiter import limiter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    ADMIN_ROLES,
    get_current_user,
    get_current_tenant_id,
    require_admin,
    TokenPayload,
)
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.repositories.arbeitstag_repo import ArbeitstagRepo
from app.schemas.arbeitszeitkonto import (
    ArbeitstagResponse,
    MonatsAbgleichResponse,
    RecalcRequest,
    RecalcResponse,
)
from app.services.arbzg_erweitert import ArbZGErweitertService
from app.services.ist_abgleich_service import IstAbgleichService
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/arbeitszeitkonto", tags=["Arbeitszeitkonto"])

_MONAT_PATTERN = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def _ziel_user_id(
    current_user: TokenPayload, angeforderter_user_id: Optional[uuid.UUID]
) -> uuid.UUID:
    """Löst den Ziel-User auf: ohne user_id die eigenen Daten (current_user
    .user_id ist bereits DB-auflöste mitarbeiter.id), fremde nur als Admin."""
    if angeforderter_user_id is None or angeforderter_user_id == current_user.user_id:
        return current_user.user_id
    mitarbeiter = current_user.mitarbeiter
    if not (mitarbeiter and mitarbeiter.is_active and mitarbeiter.rolle in ADMIN_ROLES):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Fremde Benutzerdaten erfordern Admin-Rechte",
        )
    return angeforderter_user_id


def _parse_monat(monat: str) -> date:
    match = _MONAT_PATTERN.match(monat)
    if not match:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "monat muss das Format YYYY-MM haben (z.B. 2026-01)",
        )
    jahr, monat_zahl = int(match.group(1)), int(match.group(2))
    return date(jahr, monat_zahl, 1)


# =============================================================================
# GET /tage — Tagesaggregate eines Zeitraums
# =============================================================================


@router.get("/tage", response_model=List[ArbeitstagResponse])
@limiter.limit(RATE_LIMITS["history"])
async def get_tage(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(
        None, description="mitarbeiter.id; Default: eigener User"
    ),
    von: date = Query(...),
    bis: date = Query(...),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Tagesaggregate des Ist-Abgleichs; ohne user_id die eigenen Tage.
    Fremde user_id nur als Admin desselben Mandanten."""
    if von > bis:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "von muss vor oder gleich bis sein"
        )
    ziel = _ziel_user_id(current_user, user_id)
    repo = ArbeitstagRepo(db)
    tage = await repo.list_tage(tenant_id=tenant_id, user_id=ziel, von=von, bis=bis)
    return tage


# =============================================================================
# GET /monat — Soll/Ist/Saldo
# =============================================================================


@router.get("/monat", response_model=MonatsAbgleichResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_monat(
    request: Request,
    monat: str = Query(..., description="Monat als YYYY-MM"),
    user_id: Optional[uuid.UUID] = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Monatssummen (Soll/Ist/Saldo/Urlaub/Krank) aus den arbeitstag-Zeilen.
    Ohne vorherigen Recalc existieren keine Zeilen => ehrliche 404."""
    monats_beginn = _parse_monat(monat)
    ziel = _ziel_user_id(current_user, user_id)

    agg = await ArbeitstagRepo(db).aggregate_monat(
        tenant_id=tenant_id, user_id=ziel, monat=monats_beginn
    )
    if agg is None or agg["tage"] == 0:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"Kein Ist-Abgleich für {monat} vorhanden — zuerst /recalc ausführen",
        )
    saldo = (agg["ist_stunden"] - agg["soll_stunden"]).quantize(Decimal("0.01"))
    return MonatsAbgleichResponse(
        monat=monats_beginn,
        user_id=ziel,
        soll_stunden=agg["soll_stunden"],
        ist_stunden=agg["ist_stunden"],
        saldo_stunden=saldo,
        urlaub_stunden=agg["urlaub_stunden"],
        krank_stunden=agg["krank_stunden"],
        tage=agg["tage"],
    )


# =============================================================================
# POST /recalc — Ist-Abgleich neu berechnen (Admin)
# =============================================================================


@router.post("/recalc", response_model=RecalcResponse, status_code=status.HTTP_200_OK)
@limiter.limit(RATE_LIMITS["admin_bulk"])
async def recalc(
    request: Request,
    data: RecalcRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Berechnet arbeitstag-Tage + arbeitszeitkonto-Fortschritt neu
    (Admin, grund-Pflichtfeld, AuditLog in derselben Transaktion).
    Idempotent: gleiche Stempel => gleiche Ergebnisse."""
    logger.info(
        "ist_abgleich_recalc_request",
        tenant_id=str(tenant_id),
        target_user=str(data.user_id),
        von=str(data.von),
        bis=str(data.bis),
    )

    # FK-Sicherheit: Ziel-Mitarbeiter muss im eigenen Mandant existieren
    exists = await db.execute(
        select(Mitarbeiter.id).where(
            Mitarbeiter.id == data.user_id,
            Mitarbeiter.tenant_id == tenant_id,
        )
    )
    if exists.scalar_one_or_none() is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Ziel-Mitarbeiter existiert nicht im Mandanten",
        )

    service = IstAbgleichService(db)
    try:
        ergebnis = await service.recalc_bereich(
            tenant_id=tenant_id,
            user_id=data.user_id,
            von=data.von,
            bis=data.bis,
            grund=data.grund,
            ausloeser_user_id=current_user.user_id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        # ArbZG-Erweiterung (§3 Abs. 2 / §6 / §9 / §11) auf Basis der frisch
        # berechneten Tagesaggregate — WARN-Ebene, Audit in derselben Transaktion.
        # Der Bericht ist additiv: ein Fehler darin darf den Recalc (GoBD-
        # relevanter Schreibvorgang) nicht zurückrollen.
        warnungen: List[str] = []
        hinweise: List[str] = []
        try:
            compliance = await ArbZGErweitertService(db).pruefe_zeitraum(
                tenant_id=tenant_id,
                user_id=data.user_id,
                von=data.von,
                bis=data.bis,
                ausloeser_user_id=current_user.user_id,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
            )
            warnungen = compliance["warnungen"]
            hinweise = compliance["hinweise"]
        except Exception:
            logger.error(
                "arbzg_erweitert_check_failed",
                tenant_id=str(tenant_id),
                target_user=str(data.user_id),
            )

        await db.commit()
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "ist_abgleich_recalc_failed",
            tenant_id=str(tenant_id),
            target_user=str(data.user_id),
        )
        raise

    logger.info(
        "ist_abgleich_recalc_done",
        tenant_id=str(tenant_id),
        target_user=str(data.user_id),
        tage=ergebnis["tage"],
        warnungen=len(warnungen),
    )
    return RecalcResponse(
        von=ergebnis["von"], bis=ergebnis["bis"],
        tage=ergebnis["tage"], monate=ergebnis["monate"],
        warnungen=warnungen, hinweise=hinweise,
    )
