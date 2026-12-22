"""
TimeStamps Backend - Schichtplan Router (MS 8 Mehrschicht-Engine)

Endpunkte:
- GET/POST /schichtplan/definitionen   Schichtstammdaten (Lesen: alle,
  Schreiben: Admin)
- GET/POST /schichtplan/zyklen         Run-Length-Zyklen (F/S/N/WE/FREI)
- GET/POST /schichtplan/gruppen        Besatzungsgruppen (A-D, Offset)
- GET      /schichtplan/plan           Plan-Grid + Overrides im Zeitraum
- POST     /schichtplan/zuordnungen    Override mit Guards (ArbZG §5/§6,
  TzBfG §12); HARD-Befund → 422, force=true (Admin) erlaubt trotzdem,
  alle Befunde landen im AuditLog.
- POST     /schichtplan/tausche        Schicht-Tausch (Storno + neue
  tausch-Zuordnung, GoBD)
- GET      /schichtplan/zuschlaege     §3b-EStG-Zuschlagszeilen
  (minutengenauer Mitternachts-Split) als Lohnart-Feed für MS 5/DATEV:
  1040 §3b-Nacht (20-04), 1050 Samstag, 1060 Vorfeiertag, 1070
  Wechselschicht. Steuer-Split ist IMMER minutengenau — unabhaengig vom
  beginntag_prinzip des Arbeitszeitkontos (dort nur Soll/Ist-Zuordnung).

Muster kolonnen.py: Repo flushet, AuditLog atomar, Commit am Ende.
"""
from datetime import date
from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.models.kolonne import Kolonne
from app.models.schichtplan import (
    SchichtDefinition, SchichtZyklus, SchichtGruppe,
)
from app.services.sfn_3b import SfnConfig
from app.core.auth import (
    TokenPayload, get_current_tenant_id, get_current_user, require_admin,
)
from app.core.identity import assert_mitarbeiter_im_mandanten
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.schichtplan_schemas import (
    PlanResponse,
    SchichtDefinitionRequest,
    SchichtDefinitionResponse,
    SchichtGruppeRequest,
    SchichtGruppeResponse,
    SchichtTauschRequest,
    SchichtZuordnungRequest,
    SchichtZuordnungResponse,
    SchichtZyklusRequest,
    SchichtZyklusResponse,
    ZuschlagResponse,
    ZyklusValidierenRequest,
    ZyklusValidierenResponse,
)
from app.repositories.audit_repo import AuditRepo
from app.repositories.schichtplan_repo import SchichtplanRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.services.clockin_service import _assert_tenant_reference
from app.services.schichtplan_service import (
    SchichtGuardBlock, SchichtplanFehler, SchichtplanService,
)
from app.services.schichtzyklus_engine import SchichtZyklusFehler, parse_muster
from app.services.schicht_zuschlaege import ZuschlagService

logger = structlog.get_logger()

router = APIRouter(prefix="/schichtplan", tags=["Schichtplan"])


def _guard_json(guards) -> list:
    return [
        {"ebene": g.ebene, "regel": g.regel, "text": g.text}
        for g in guards
    ]


# Partieller Unique-Index der aktiven Zuordnungen (Migration f2a3b4c5d6e7).
# Meldet ihn die Datenbank, hat eine zweite Anfrage dieselbe Schicht gerade
# erst zugeteilt - der Service konnte die Zeile beim Lesen noch nicht sehen.
EINDEUTIG = "unique_schicht_zuordnung_aktiv_tenant_user_tag_def"
SCHON_ZUGEORDNET = "Diese Schicht ist dem Mitarbeiter an diesem Tag bereits zugeordnet"


# =============================================================================
# SCHICHT-DEFINITIONEN
# =============================================================================


@router.get("/definitionen", response_model=List[SchichtDefinitionResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_definitionen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await SchichtplanRepo(db).list_definitionen(tenant_id=tenant_id)


@router.post("/definitionen", response_model=SchichtDefinitionResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_definition(
    request: Request,
    data: SchichtDefinitionRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    repo = SchichtplanRepo(db)
    try:
        definition = await repo.create_definition(SchichtDefinition(
            tenant_id=tenant_id,
            **data.model_dump(),
        ))
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_schicht_definition",
            entitaet_typ="schicht_definition",
            entitaet_id=definition.id,
            neuer_wert=data.model_dump(mode="json"),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return definition
    except Exception as exc:
        await db.rollback()
        if "unique_schicht_def_tenant_code" in str(exc):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Code bereits vorhanden")
        raise


# =============================================================================
# ZYKLEN
# =============================================================================


@router.get("/zyklen", response_model=List[SchichtZyklusResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_zyklen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await SchichtplanRepo(db).list_zyklen(tenant_id=tenant_id)


@router.post("/zyklen/validieren", response_model=ZyklusValidierenResponse)
@limiter.limit(RATE_LIMITS["history"])
async def validiere_zyklus(
    request: Request,
    data: ZyklusValidierenRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Validiert ein Schichtmuster vor dem Speichern und liefert eine Vorschau (kein DB-Write)."""
    return await SchichtplanService(db).validiere_zyklus_muster(
        tenant_id=tenant_id,
        muster=data.muster,
        zyklus_startdatum=data.zyklus_startdatum,
        gruppen_offset=data.gruppen_offset,
        vorschau_tage=data.vorschau_tage,
    )


@router.post("/zyklen", response_model=SchichtZyklusResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_zyklus(
    request: Request,
    data: SchichtZyklusRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        laenge = len(parse_muster(data.muster))
    except SchichtZyklusFehler as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    repo = SchichtplanRepo(db)
    try:
        zyklus = await repo.create_zyklus(SchichtZyklus(
            tenant_id=tenant_id,
            name=data.name,
            muster=data.muster,
            zyklus_laenge=laenge,
            zyklus_startdatum=data.zyklus_startdatum,
        ))
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_schicht_zyklus",
            entitaet_typ="schicht_zyklus",
            entitaet_id=zyklus.id,
            neuer_wert=data.model_dump(mode="json"),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return zyklus
    except Exception as exc:
        await db.rollback()
        if "unique_schicht_zyklus_tenant_name" in str(exc):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Zyklus-Name bereits vorhanden")
        raise


# =============================================================================
# GRUPPEN
# =============================================================================


@router.get("/gruppen", response_model=List[SchichtGruppeResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_gruppen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await SchichtplanRepo(db).list_gruppen(tenant_id=tenant_id)


@router.post("/gruppen", response_model=SchichtGruppeResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_gruppe(
    request: Request,
    data: SchichtGruppeRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    repo = SchichtplanRepo(db)
    zyklus = await repo.get_zyklus(tenant_id=tenant_id, zyklus_id=data.zyklus_id)
    if zyklus is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Zyklus nicht gefunden")
    # the crew is optional; named, it must belong to the tenant: the foreign
    # key is global, so a foreign id would be stored and an unknown one fail at flush
    await _assert_tenant_reference(db, Kolonne, data.kolonne_id, tenant_id, "Kolonne")

    try:
        gruppe = await repo.create_gruppe(SchichtGruppe(
            tenant_id=tenant_id,
            **data.model_dump(),
        ))
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_schicht_gruppe",
            entitaet_typ="schicht_gruppe",
            entitaet_id=gruppe.id,
            neuer_wert=data.model_dump(mode="json"),
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return gruppe
    except Exception as exc:
        await db.rollback()
        if "unique_schicht_gruppe_tenant_name" in str(exc):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Gruppenname bereits vorhanden")
        raise


# =============================================================================
# PLAN (Grid: Zyklus + Overrides)
# =============================================================================


@router.get("/plan", response_model=PlanResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_plan(
    request: Request,
    von: date = Query(..., description="Startdatum (inklusive)"),
    bis: date = Query(..., description="Enddatum (inklusive, max. 62 Tage)"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    if (bis - von).days > 62:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Zeitraum max. 62 Tage")
    settings = await TenantSettingsRepo(db).get_or_create(tenant_id=tenant_id)
    try:
        plan = await SchichtplanService(db).plan(tenant_id=tenant_id, von=von, bis=bis)
    except (SchichtplanFehler, SchichtZyklusFehler) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return {
        **plan,
        "beginntag_prinzip": settings.beginntag_prinzip,
    }


# =============================================================================
# ZUORDNUNGEN (Overrides mit Guards)
# =============================================================================


@router.post("/zuordnungen", response_model=SchichtZuordnungResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_zuordnung(
    request: Request,
    data: SchichtZuordnungRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await assert_mitarbeiter_im_mandanten(db, tenant_id, {"Mitarbeiter": data.user_id})
    service = SchichtplanService(db)
    try:
        zuordnung, guards, ersetzte_id = await service.zuordnung_speichern(
            tenant_id=tenant_id,
            user_id=data.user_id,
            datum=data.datum,
            schicht_definition_id=data.schicht_definition_id,
            typ=data.typ,
            grund=data.grund,
            created_by=current_user.user_id,
            force=data.force,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_schicht_zuordnung",
            entitaet_typ="schicht_zuordnung",
            entitaet_id=zuordnung.id,
            neuer_wert={
                **data.model_dump(mode="json", exclude={"force"}),
                "guards": _guard_json(guards),
            },
            alt_wert={"zuordnung_id": str(ersetzte_id), "aktion": "storniert_durch_ersetzung"}
            if ersetzte_id else None,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return {
            "id": zuordnung.id,
            "user_id": zuordnung.user_id,
            "datum": zuordnung.datum,
            "schicht_definition_id": zuordnung.schicht_definition_id,
            "typ": zuordnung.typ,
            "grund": zuordnung.grund,
            "tausch_partner": zuordnung.tausch_partner,
            "is_storniert": zuordnung.is_storniert,
            "ersetzt_zuordnung_id": ersetzte_id,
            "guards": _guard_json(guards),
        }
    except IntegrityError as exc:
        await db.rollback()
        if EINDEUTIG in str(exc):
            raise HTTPException(status.HTTP_409_CONFLICT, detail=SCHON_ZUGEORDNET)
        raise
    except SchichtGuardBlock as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"meldung": "Rechtliche Schutz-Pruefung blockiert die Planung",
                    "guards": _guard_json(exc.guards)},
        )
    except SchichtplanFehler as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))


# =============================================================================
# TAUSCH
# =============================================================================


@router.post("/tausche", response_model=SchichtZuordnungResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def tausche_schicht(
    request: Request,
    data: SchichtTauschRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await assert_mitarbeiter_im_mandanten(db, tenant_id, {"Mitarbeiter": data.neuer_user_id})
    service = SchichtplanService(db)
    try:
        zuordnung, guards = await service.tauschen(
            tenant_id=tenant_id,
            zuordnung_id=data.zuordnung_id,
            neuer_user_id=data.neuer_user_id,
            grund=data.grund,
            actor_id=current_user.user_id,
            force=data.force,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="tausch_schicht_zuordnung",
            entitaet_typ="schicht_zuordnung",
            entitaet_id=zuordnung.id,
            neuer_wert={
                **data.model_dump(mode="json", exclude={"force"}),
                "guards": _guard_json(guards),
            },
            alt_wert={"zuordnung_id": str(data.zuordnung_id), "aktion": "storniert_durch_tausch"},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
        return {
            "id": zuordnung.id,
            "user_id": zuordnung.user_id,
            "datum": zuordnung.datum,
            "schicht_definition_id": zuordnung.schicht_definition_id,
            "typ": zuordnung.typ,
            "grund": zuordnung.grund,
            "tausch_partner": zuordnung.tausch_partner,
            "is_storniert": zuordnung.is_storniert,
            "guards": _guard_json(guards),
        }
    except IntegrityError as exc:
        await db.rollback()
        if EINDEUTIG in str(exc):
            raise HTTPException(status.HTTP_409_CONFLICT, detail=SCHON_ZUGEORDNET)
        raise
    except SchichtGuardBlock as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"meldung": "Rechtliche Schutz-Pruefung blockiert den Tausch",
                    "guards": _guard_json(exc.guards)},
        )
    except SchichtplanFehler as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))


# =============================================================================
# §3b-ZUSCHLAEGE (Lohnart-Feed fuer MS 5/DATEV)
# =============================================================================


@router.get("/zuschlaege", response_model=ZuschlagResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_zuschlaege(
    request: Request,
    von: date = Query(..., description="Startdatum (inklusive)"),
    bis: date = Query(..., description="Enddatum (inklusive, max. 62 Tage)"),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    if bis < von:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="von liegt nach bis")
    if (bis - von).days > 62:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Zeitraum max. 62 Tage")
    try:
        zeilen = await ZuschlagService(db).zeilen(tenant_id=tenant_id, von=von, bis=bis)
    except (SchichtplanFehler, SchichtZyklusFehler) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return {
        "von": von,
        "bis": bis,
        "kaskade_modus": SfnConfig().kaskade,
        "zeilen": zeilen,
    }
