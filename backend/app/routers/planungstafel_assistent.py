"""
TimeStamps Backend - Planungstafel Assistent Router (Planer 2.0, Slice 2)

Endpunkte (Planer-Sicht, admin/kolonnenfuehrer):
- POST /planungstafel/woche-kopieren     Woche auf Woche kopieren (Vorschau oder Echtlauf)
- GET  /planungstafel/ersatzvorschlag    freie Mitarbeiter fuer einen Einsatz mit Konflikt
- GET  /planungstafel/hinweise           Bedienpflicht- und Horizont-Hinweise der Tafel

Muster planungstafel.py: Repo/Service flushen, AuditLog atomar, Commit am
Ende des Write-Paths. Die Vorschau (dry_run) schreibt nichts und wird
nicht geloggt.
"""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_planer
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.planungstafel_assistent_schemas import (
    ErsatzVorschlagResponse,
    HinweiseResponse,
    WocheKopierenRequest,
    WocheKopierenResponse,
)
from app.repositories.audit_repo import AuditRepo
from app.repositories.planungstafel_assistent_repo import PlanungstafelAssistentRepo
from app.repositories.planungstafel_repo import PlanungstafelRepo
from app.services.planungstafel_ersatz import ersatzvorschlag
from app.services.planungstafel_hinweise import hinweise_laden
from app.services.planungstafel_klon import woche_kopieren
from app.services.planungstafel_service import PlanungstafelFehler

router = APIRouter(prefix="/planungstafel", tags=["Planungstafel"])


# =============================================================================
# WOCHE KOPIEREN
# =============================================================================


@router.post("/woche-kopieren", response_model=WocheKopierenResponse)
@limiter.limit(RATE_LIMITS["create"])
async def create_woche_kopieren(
    request: Request,
    data: WocheKopierenRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        antwort = await woche_kopieren(
            db, PlanungstafelRepo(db), PlanungstafelAssistentRepo(db),
            tenant_id=tenant_id, data=data,
        )
        if not data.dry_run and antwort.uebernommen:
            await AuditRepo(db).log(
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                aktion="woche_kopiert",
                entitaet_typ="einsatz",
                # erster Einsatz der Kopie — alle IDs stehen im neuen Wert
                entitaet_id=antwort.uebernommen[0].einsatz_id,
                neuer_wert={
                    "quell_von": antwort.quell_von.isoformat(),
                    "ziel_von": antwort.ziel_von.isoformat(),
                    "einsatz_ids": [str(e.einsatz_id) for e in antwort.uebernommen],
                    "uebersprungen": [
                        {"name": u.name, "datum": u.datum.isoformat(), "typ": u.typ}
                        for u in antwort.uebersprungen
                    ],
                },
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
            )
            await db.commit()
        return antwort
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


# =============================================================================
# ERSATZ-VORSCHLAG + HINWEISE (nur lesen)
# =============================================================================


@router.get("/ersatzvorschlag", response_model=ErsatzVorschlagResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_ersatzvorschlag(
    request: Request,
    einsatz_id: uuid.UUID = Query(..., description="Einsatz mit Konflikt"),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await ersatzvorschlag(
            PlanungstafelRepo(db), PlanungstafelAssistentRepo(db),
            tenant_id=tenant_id, einsatz_id=einsatz_id,
        )
    except PlanungstafelFehler as exc:
        raise HTTPException(exc.status_code, detail=exc.text)


@router.get("/hinweise", response_model=HinweiseResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_hinweise(
    request: Request,
    von: date = Query(..., description="Start-Datum (ISO)"),
    bis: date = Query(..., description="End-Datum (ISO)"),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await hinweise_laden(
            PlanungstafelRepo(db), PlanungstafelAssistentRepo(db),
            tenant_id=tenant_id, von=von, bis=bis,
        )
    except PlanungstafelFehler as exc:
        raise HTTPException(exc.status_code, detail=exc.text)
