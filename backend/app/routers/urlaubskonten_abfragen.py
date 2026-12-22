"""
TimeStamps Backend - Urlaubskonten: Abfragen für alle Angemeldeten

Eigener Kontostand, Team-Kollisionen und Abwesenheitsmatrix unter
/urlaubskonten. Jede Route verlangt nur ein Token (get_current_user); was der
Aufrufer sieht, entscheidet der jeweilige Service per Abteilung. Die
Kontenverwaltung (Admin) liegt in urlaubskonten.py, das Bewegungs-Ledger in
urlaubskonten_bewegungen.py, beide auf demselben Prefix.
"""
import uuid
from datetime import date, timedelta
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.routers.urlaubskonten_common import _konto_mit_stand, _stamm_angaben
from app.schemas.urlaubskonto import (
    AbwesenheitsMatrixResponse,
    KontoMitStandResponse,
    KollisionResponse,
)
from app.services.urlaubskonto_matrix_service import lade_abwesenheits_matrix
from app.services.urlaubskonto_service import konto_holen, konto_stand, kollisionen_pruefen

logger = structlog.get_logger()

router = APIRouter(prefix="/urlaubskonten", tags=["Urlaubskonten"])


# =============================================================================
# EIGENER STAND + TEAM-KOLLISIONEN (self)
# =============================================================================


@router.get("/me", response_model=KontoMitStandResponse)
@limiter.limit(RATE_LIMITS["history"])  # Max 300 requests/minute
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
    angaben = await _stamm_angaben(db, tenant_id, konto)
    await db.commit()
    return _konto_mit_stand(konto, stand, **angaben)


@router.get("/kollisionen", response_model=List[KollisionResponse])
@limiter.limit(RATE_LIMITS["history"])  # Max 300 requests/minute
async def get_kollisionen(
    request: Request,
    von: date = Query(...),
    bis: date = Query(...),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Team-Kollisionen für einen Zeitraum (genehmigte Abwesenheiten von
    Kollegen inkl. eingetragenem Vertreter), Vertreter zuerst;
    bis vor von → 400 wie bei /matrix."""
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
@limiter.limit(RATE_LIMITS["history"])  # Max 300 requests/minute
async def get_abwesenheits_matrix(
    request: Request,
    von: Optional[date] = Query(None, description="Startdatum (Default: Wochenanfang)"),
    bis: Optional[date] = Query(None, description="Enddatum (Default: von + 13 Tage)"),
    kolonne_id: Optional[uuid.UUID] = Query(None, description="Optionaler Kolonnen-Filter"),
    q: str | None = Query(None, max_length=120, description="Suche nach Name oder Personalnummer"),
    limit: int | None = Query(None, ge=1, le=500, description="Maximale Anzahl Zeilen"),
    offset: int = Query(0, ge=0, description="Start-Offset fuer Paging"),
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
            q=q,
            limit=limit,
            offset=offset,
        )
    except PermissionError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    await db.commit()
    return AbwesenheitsMatrixResponse.model_validate(daten)
