"""TimeStamps Backend - BMF-Auslandspauschalen (Wave 10B): Aktualitaet, Sync, Bestaetigung.

Lesen darf jede Rolle: Die Warnung vor Auswertung und Export betrifft jeden.
Import, Abruf und Jahres-Bestaetigung sind Sache des Mandanten-Admins und
landen mit Audit-Eintrag in einer Transaktion. Die Tabelle selbst liefert
GET /aussendienst/vma-pauschalen.
"""
from datetime import date
from typing import Any, Awaitable, Dict, Optional, TypeVar
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import TokenPayload, get_current_tenant_id, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.schemas.bmf import BmfBestaetigenRequest, BmfSyncRequest
from app.services import bmf_sync
from app.services.bmf_registry import BmfVersion
from app.services.bmf_sync import BmfSyncError

logger = structlog.get_logger()

router = APIRouter(prefix="/vma", tags=["BMF-Pauschalen"])

T = TypeVar("T")
# gleiche Grenze wie die Auswertungs-Portfolio-Berichte; ohne sie liessen sich
# mit einem Aufruf Jahrtausende an Abschnitten erzeugen
_MAX_ZEITRAUM_TAGE = 366


async def _speichern(db: AsyncSession, tenant_id: uuid.UUID, operation: Awaitable[T]) -> T:
    """Schreiboperation + Commit; sonst Rollback und der HTTP-Status aus dem Service."""
    try:
        ergebnis = await operation
        await db.commit()
        return ergebnis
    except BmfSyncError as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.detail) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409, "Der Tabellenstand wurde gleichzeitig geändert. Bitte erneut laden."
        ) from exc
    except Exception:
        await db.rollback()
        logger.error("bmf_registry_write_failed", tenant_id=str(tenant_id))
        raise


def _sync_antwort(version: BmfVersion, ersetzt: bool) -> Dict[str, Any]:
    return {
        "kennung": version.kennung,
        "gueltig_ab": version.gueltig_ab.isoformat(),
        "stand_datum": version.stand_datum.isoformat(),
        "pruefsumme": version.pruefsumme,
        "anzahl": len(version.pauschalen),
        "ersetzt": ersetzt,
    }


@router.get("/aktualitaet")
@limiter.limit(RATE_LIMITS["history"])
async def vma_aktualitaet(
    request: Request,
    von_datum: Optional[date] = Query(None, description="Beginn des Auswertungszeitraums"),
    bis_datum: Optional[date] = Query(None, description="Ende des Auswertungszeitraums; Default heute"),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Zustand der BMF-Pauschalen fuer einen Zeitraum (schlimmster Tag vor Auswertung und Export)."""
    # "heute" in Berliner Zeit wie im Service: ein UTC-Server haette sonst am Morgen den heutigen Tag abgelehnt
    stichtag = bis_datum or bmf_sync.heute()
    if von_datum is not None:
        if stichtag < von_datum:
            raise HTTPException(422, "bis_datum darf nicht vor von_datum liegen.")
        if (stichtag - von_datum).days > _MAX_ZEITRAUM_TAGE:
            raise HTTPException(422, "Maximaler Auswertungszeitraum beträgt 366 Tage.")
    return await bmf_sync.aktualitaet_pruefen(db, tenant_id, von=von_datum, bis=bis_datum)


@router.post("/sync")
@limiter.limit(RATE_LIMITS["update"])
async def vma_sync(
    request: Request,
    data: BmfSyncRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Laedt einen Tabellenstand (Upsert ueber die Kennung): aus der konfigurierten Quelle oder als JSON."""
    if data.quelle == "url":
        version, ersetzt = await _speichern(
            db, tenant_id, bmf_sync.importiere_aus_quelle(db, tenant_id, current_user.user_id)
        )
    else:
        version, ersetzt = await _speichern(
            db,
            tenant_id,
            bmf_sync.importiere(
                db, tenant_id, current_user.user_id, data.dokument, quelle_typ="upload"
            ),
        )
    return _sync_antwort(version, ersetzt)


@router.post("/aktualitaet/bestaetigen")
@limiter.limit(RATE_LIMITS["update"])
async def vma_aktualitaet_bestaetigen(
    request: Request,
    data: BmfBestaetigenRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Haelt fest, dass der Admin den Tabellenstand fuer das Jahr geprueft hat."""
    return await _speichern(
        db,
        tenant_id,
        bmf_sync.bestaetige(
            db, tenant_id, current_user.user_id, jahr=data.jahr, kennung=data.kennung
        ),
    )
