"""
TimeStamps Backend - Planungstafel Router (MS 10 Leitstand)

Endpunkte (Planer-Sicht, admin/kolonnenfuehrer):
- GET  /planungstafel/board             Tafel + freie Filter
- POST/PUT /planungstafel/einsaetze     Einsatz pflegen (Storno statt Delete)
- POST /planungstafel/ressourcen        Fahrzeug/Maschine-Ressource schnell anlegen
- CRUD /planungstafel/maschinen         Maschinen (soft-delete)
- CRUD /planungstafel/ansichten         gespeicherte Filter-Ansichten (pro Nutzer)

Der abkoppelbare DSGVO-Zweitmonitor liegt in planungstafel_monitor.py
(eigene Auth-Dependency, Whitelist-Payload).

Muster schichtplan.py/kolonnen.py: Repo/Service flushen, AuditLog atomar,
Commit am Ende des Write-Paths.
"""
from datetime import date
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import TokenPayload, get_current_tenant_id, require_planer
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.planungstafel_schemas import (
    AnsichtRequest, BoardResponse, EinsatzRequest, EinsaetzeBestaetigenRequest,
    EinsaetzeBestaetigenResponse, MaschineRequest,
    PlanerRessourceOut, PlanerRessourceRequest, ZuweisungRequest,
    ZuweisungResponse,
)
from app.repositories.audit_repo import AuditRepo
from app.repositories.planungstafel_repo import PlanungstafelRepo
from app.services.planungstafel_service import (
    BoardFilter, PlanungstafelFehler, PlanungstafelService,
)
from app.services.planungstafel_zuweisung import einsaetze_bestaetigen, zuweisung_anlegen

logger = structlog.get_logger()

router = APIRouter(prefix="/planungstafel", tags=["Planungstafel"])


# =============================================================================
# BOARD (Planer-Sicht)
# =============================================================================


@router.get("/board", response_model=BoardResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_board(
    request: Request,
    von: date = Query(..., description="Start-Datum (ISO)"),
    bis: date = Query(..., description="End-Datum (ISO)"),
    abteilung: Optional[str] = Query(None),
    kolonne_id: Optional[uuid.UUID] = Query(None),
    qualifikation_id: Optional[uuid.UUID] = Query(None),
    maschine_id: Optional[uuid.UUID] = Query(None),
    auftrag_id: Optional[uuid.UUID] = Query(None),
    fstatus: Optional[str] = Query(
        None, alias="status",
        pattern="^(geplant|bestaetigt|abgesagt)$",
    ),
    nur_konflikte: bool = Query(False),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    filter = BoardFilter(
        abteilung=abteilung, kolonne_id=kolonne_id,
        qualifikation_id=qualifikation_id, maschine_id=maschine_id,
        auftrag_id=auftrag_id, status=fstatus, nur_konflikte=nur_konflikte,
    )
    try:
        return await PlanungstafelService(db).board(
            tenant_id=tenant_id, von=von, bis=bis, filter=filter,
        )
    except PlanungstafelFehler as exc:
        raise HTTPException(exc.status_code, detail=exc.text)


# =============================================================================
# EINSATZ-CRUD (Storno statt Delete, GoBD)
# =============================================================================


@router.post("/einsaetze", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_einsatz(
    request: Request,
    data: EinsatzRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        einsatz = await service.create_einsatz(
            tenant_id=tenant_id, user_id=current_user.user_id, data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_einsatz",
            entitaet_typ="einsatz",
            entitaet_id=einsatz.id,
            neuer_wert=data.model_dump(mode="json"),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return einsatz
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.put("/einsaetze/{einsatz_id}")
@limiter.limit(RATE_LIMITS["update"])
async def update_einsatz(
    request: Request,
    einsatz_id: uuid.UUID,
    data: EinsatzRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        einsatz = await service.update_einsatz(
            tenant_id=tenant_id, einsatz_id=einsatz_id, data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="update_einsatz",
            entitaet_typ="einsatz",
            entitaet_id=einsatz.id,
            neuer_wert=data.model_dump(mode="json"),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return einsatz
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.post("/einsaetze/{einsatz_id}/storno")
@limiter.limit(RATE_LIMITS["delete"])
async def storno_einsatz(
    request: Request,
    einsatz_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        einsatz = await service.storno_einsatz(
            tenant_id=tenant_id, einsatz_id=einsatz_id,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="storno_einsatz",
            entitaet_typ="einsatz",
            entitaet_id=einsatz.id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return einsatz
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


# =============================================================================
# BATCH-ZUWEISUNG (Planer 2.0: Auftrag ueber Zeitraum an Ziele)
# =============================================================================


@router.post("/zuweisung", response_model=ZuweisungResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_zuweisung(
    request: Request,
    data: ZuweisungRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Ein atomarer Batch: validiert alle Ziele vor dem ersten Einsatz;
    AuditLog zuweisung_einsaetze in derselben Transaktion."""
    try:
        antwort = await zuweisung_anlegen(
            db, PlanungstafelRepo(db), tenant_id=tenant_id, data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="zuweisung_einsaetze",
            entitaet_typ="auftrag",
            entitaet_id=data.auftrag_id,
            neuer_wert={
                **data.model_dump(mode="json"),
                "erstellt": antwort.erstellt,
                "uebersprungen": [
                    u.model_dump(mode="json") for u in antwort.uebersprungen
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


@router.post("/einsaetze/bestaetigen", response_model=EinsaetzeBestaetigenResponse)
@limiter.limit(RATE_LIMITS["update"])
async def create_einsaetze_bestaetigen(
    request: Request,
    data: EinsaetzeBestaetigenRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Entwuerfe der Tafel in einem Schritt: geplant -> bestaetigt."""
    try:
        bestaetigt = await einsaetze_bestaetigen(
            db, PlanungstafelRepo(db), tenant_id=tenant_id, ids=data.ids,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="einsaetze_bestaetigt",
            entitaet_typ="einsatz",
            entitaet_id=data.ids[0],  # erster Einsatz des Batches — alle IDs stehen im neuen Wert
            neuer_wert={"ids": [str(i) for i in data.ids], "bestaetigt": bestaetigt},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return EinsaetzeBestaetigenResponse(bestaetigt=bestaetigt)
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


# =============================================================================
# RESSOURCEN-SCHNELLANLAGE (Fahrzeug/Maschine aus der Tafel)
# =============================================================================


@router.post("/ressourcen", response_model=PlanerRessourceOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_ressource(
    request: Request,
    data: PlanerRessourceRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Fahrzeug-/Maschinen-Ressource fuer Planer ohne Admin-Rechte; das
    AuditLog schreibt der Stammdaten-Service in derselben Transaktion."""
    service = PlanungstafelService(db)
    try:
        ressource = await service.create_ressource(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return PlanerRessourceOut(
            id=ressource.id,
            typ=ressource.typ,
            name=ressource.anzeigename,
            kennzeichen=ressource.kennzeichen,
            kategorie=ressource.kategorie,
        )
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


# =============================================================================
# MASCHINEN-CRUD
# =============================================================================


@router.get("/maschinen")
@limiter.limit(RATE_LIMITS["history"])
async def list_maschinen(
    request: Request,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    maschinen = await service.repo.list_maschinen(tenant_id=tenant_id)
    return [
        {
            "id": str(m.id), "name": m.name, "nummer": m.nummer,
            "standort": m.standort,
        }
        for m in maschinen
    ]


@router.post("/maschinen", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_maschine(
    request: Request,
    data: MaschineRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        maschine = await service.create_maschine(tenant_id=tenant_id, data=data)
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_maschine",
            entitaet_typ="maschine",
            entitaet_id=maschine.id,
            neuer_wert=data.model_dump(mode="json"),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return maschine
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.put("/maschinen/{maschine_id}")
@limiter.limit(RATE_LIMITS["update"])
async def update_maschine(
    request: Request,
    maschine_id: uuid.UUID,
    data: MaschineRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        maschine = await service.update_maschine(
            tenant_id=tenant_id, maschine_id=maschine_id, data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="update_maschine",
            entitaet_typ="maschine",
            entitaet_id=maschine.id,
            neuer_wert=data.model_dump(mode="json"),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return maschine
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.delete("/maschinen/{maschine_id}")
@limiter.limit(RATE_LIMITS["delete"])
async def deaktiviere_maschine(
    request: Request,
    maschine_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        maschine = await service.deaktiviere_maschine(
            tenant_id=tenant_id, maschine_id=maschine_id,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="deaktiviere_maschine",
            entitaet_typ="maschine",
            entitaet_id=maschine.id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return maschine
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


# =============================================================================
# ANSICHTEN (gespeicherte Filter, pro Nutzer)
# =============================================================================


@router.get("/ansichten")
@limiter.limit(RATE_LIMITS["history"])
async def list_ansichten(
    request: Request,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    ansichten = await service.list_ansichten(
        tenant_id=tenant_id, user_id=current_user.user_id,
    )
    return [
        {"id": str(a.id), "name": a.name, "konfig": a.konfig}
        for a in ansichten
    ]


@router.post("/ansichten", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_ansicht(
    request: Request,
    data: AnsichtRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        ansicht = await service.create_ansicht(
            tenant_id=tenant_id, user_id=current_user.user_id, data=data,
        )
        await db.commit()
        return {"id": str(ansicht.id), "name": ansicht.name, "konfig": ansicht.konfig}
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.put("/ansichten/{ansicht_id}")
@limiter.limit(RATE_LIMITS["update"])
async def update_ansicht(
    request: Request,
    ansicht_id: uuid.UUID,
    data: AnsichtRequest,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        ansicht = await service.update_ansicht(
            tenant_id=tenant_id, user_id=current_user.user_id,
            ansicht_id=ansicht_id, data=data,
        )
        await db.commit()
        return {"id": str(ansicht.id), "name": ansicht.name, "konfig": ansicht.konfig}
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)


@router.delete("/ansichten/{ansicht_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def delete_ansicht(
    request: Request,
    ansicht_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    service = PlanungstafelService(db)
    try:
        await service.delete_ansicht(
            tenant_id=tenant_id, user_id=current_user.user_id,
            ansicht_id=ansicht_id,
        )
        await db.commit()
    except PlanungstafelFehler as exc:
        await db.rollback()
        raise HTTPException(exc.status_code, detail=exc.text)
