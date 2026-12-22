"""
TimeStamps Backend - Anträge (Leave Requests) Router
API endpoints for leave/absence requests with full Pydantic validation

Persistenzpfad (Phase 2): schreibt Anträge + AuditLog in derselben
Transaktion (GoBD). krank = Anzeige (§5 EFZG): Sick reports are
notifications, not approval requests — created directly with status
'angezeigt', approval is rejected with 409.
"""
from datetime import date, datetime, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
)
from app.models.mitarbeiter import Mitarbeiter
from sqlalchemy import select
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.identity import assert_mitarbeiter_im_mandanten
from app.db.database import get_db
from app.models.schemas import (
    MAX_ABWESENHEIT_TAGE,
    AntragApprovalRequest,
    AntragCreateRequest,
    AntragPruefKontextResponse,
    AntragResponse,
    AntragStatus,
    AntragTyp,
)
from app.repositories.antrag_repo import AntragRepo
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.repositories.audit_repo import AuditRepo
from app.services import urlaubskonto_service
from app.services.antrag_beschaeftigungsfenster import assert_antrag_im_beschaeftigungsfenster
from app.services.antrag_kontext_service import (
    assert_antrag_kontext_zugriff,
    ermittle_antrag_pruef_kontext,
)
from app.services.antrag_ueberlappung import assert_anlage_ohne_ueberlappung, assert_genehmigung_ohne_doppelung
from app.services.antrag_service import (
    FeiertagImZeitraumItem,  # noqa: F401
    VorschauTageResponse,
    antrag_audit_dict,
    antrag_response,
    berechne_abwesenheit,
    ist_admin_user,
    pruefe_urlaubskontingent,
)
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.efzg_ueberwachung import pruefe_efzg_bei_antrag

logger = structlog.get_logger()

router = APIRouter(prefix="/antraege", tags=["Anträge"])

_APPROVAL_TARGET_STATUSES = (
    AntragStatus.GENEHMIGT.value,
    AntragStatus.ABGELEHNT.value,
)


@router.post("", response_model=AntragResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_antrag(
    request: Request,
    data: AntragCreateRequest,
    region: Optional[str] = Query(default=None, description="Optional DACH holiday region code"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Create a new leave/absence request."""
    ziel_user_id = current_user.user_id
    if data.mitarbeiter_id is not None and data.mitarbeiter_id != current_user.user_id:
        if not ist_admin_user(current_user):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Nur Administratoren dürfen Anträge für andere Mitarbeiter anlegen",
            )
        ziel_user_id = data.mitarbeiter_id
        await assert_mitarbeiter_im_mandanten(db, tenant_id, {"Mitarbeiter": data.mitarbeiter_id})

    effektive_region = data.region or region
    logger.info(
        "create_antrag",
        user_id=str(ziel_user_id),
        tenant_id=str(tenant_id),
        typ=data.typ,
        von_datum=str(data.von_datum),
        bis_datum=str(data.bis_datum),
    )

    antrag_repo = AntragRepo(db)
    audit_repo = AuditRepo(db)

    await assert_antrag_im_beschaeftigungsfenster(
        db, tenant_id, ziel_user_id, data.typ, data.von_datum, data.bis_datum
    )
    await assert_anlage_ohne_ueberlappung(db, tenant_id, ziel_user_id, data.typ, data.von_datum, data.bis_datum)

    berechnung = await berechne_abwesenheit(
        db,
        tenant_id,
        data.von_datum,
        data.bis_datum,
        region=effektive_region,
        mitarbeiter_id=ziel_user_id,
        urlaubskonto_svc=urlaubskonto_service,
        kalender_repo_cls=ArbeitszeitkalenderRepo,
    )
    if data.typ == AntragTyp.URLAUB.value:
        await pruefe_urlaubskontingent(
            db,
            tenant_id,
            ziel_user_id,
            berechnung["tage_je_jahr"],
            urlaubskonto_svc=urlaubskonto_service,
        )

    is_anzeige = data.typ in (AntragTyp.KRANK.value, AntragTyp.KRANK_OHNE_LFZ.value)
    antrag_status = AntragStatus.ANGEZEIGT.value if is_anzeige else AntragStatus.OFFEN.value
    anzeige_zeitpunkt = datetime.now(timezone.utc) if is_anzeige else None
    efzg_hinweis = (
        await pruefe_efzg_bei_antrag(
            db,
            tenant_id=tenant_id,
            user_id=ziel_user_id,
            typ=data.typ,
            von_datum=data.von_datum,
            bis_datum=data.bis_datum,
        )
        if is_anzeige
        else None
    )
    warnungen = [efzg_hinweis["meldung"]] if efzg_hinweis else []

    try:
        antrag = await antrag_repo.create(
            tenant_id=tenant_id,
            user_id=ziel_user_id,
            typ=data.typ,
            von_datum=data.von_datum,
            bis_datum=data.bis_datum,
            grund=data.grund,
            status=antrag_status,
            genehmigt_am=anzeige_zeitpunkt,
        )
        antrag.dauer_stunden = berechnung["geschaetzte_stunden"]
        await db.flush()

        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_antrag",
            entitaet_typ="antrag",
            entitaet_id=antrag.id,
            alt_wert=None,
            neuer_wert={
                "typ": data.typ,
                "status": antrag_status,
                "von_datum": data.von_datum.isoformat(),
                "bis_datum": data.bis_datum.isoformat(),
                "dauer_stunden": float(berechnung["geschaetzte_stunden"]),
                "grund": data.grund,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="antrag",
            entity_id=antrag.id,
            action="CREATE",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=antrag.von_datum,
            reason=data.grund,
            before_dict=None,
            after_dict=antrag_audit_dict(antrag),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("create_antrag_persist_failed", tenant_id=str(tenant_id), user_id=str(ziel_user_id))
        raise

    return antrag_response(antrag, warnungen=warnungen, efzg_hinweis=efzg_hinweis)


@router.get("", response_model=List[AntragResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_antraege(
    request: Request,
    status_filter: Optional[AntragStatus] = Query(default=None),
    alle: bool = Query(default=False, description="Verwaltungs-/Team-Ansicht (nur Admin/Leitung)"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """List leave requests (own requests, or tenant/kolonne requests when alle=true)."""
    repo = AntragRepo(db)
    actor_role = current_user.mitarbeiter.rolle if current_user.mitarbeiter else None
    status_val = status_filter.value if status_filter is not None else None
    if alle and actor_role in ("admin", "disponent", "projektleiter", "kolonnenführer", "sachbearbeiter_lohn"):
        scoped_user_ids: Optional[List[uuid.UUID]] = None
        if actor_role == "kolonnenführer" and current_user.mitarbeiter and current_user.mitarbeiter.kolonne_id:
            m_rows = (
                await db.execute(
                    select(Mitarbeiter.id).where(
                        Mitarbeiter.tenant_id == tenant_id,
                        Mitarbeiter.kolonne_id == current_user.mitarbeiter.kolonne_id,
                    )
                )
            ).scalars().all()
            scoped_user_ids = list(m_rows) or [current_user.user_id]
        antraege = await repo.list_for_tenant(
            tenant_id=tenant_id,
            user_ids=scoped_user_ids,
            status_filter=status_val,
        )
        ma_rows = (
            await db.execute(
                select(
                    Mitarbeiter.id,
                    Mitarbeiter.name,
                    Mitarbeiter.is_active,
                    Mitarbeiter.austrittsdatum,
                ).where(Mitarbeiter.tenant_id == tenant_id)
            )
        ).all()
        ma_map = {
            mid: (name, is_active, austrittsdatum)
            for mid, name, is_active, austrittsdatum in ma_rows
        }
        out = []
        for a in antraege:
            resp = antrag_response(a)
            resp.user_id = a.user_id
            ma_info = ma_map.get(a.user_id)
            if ma_info is not None:
                resp.mitarbeiter_name, resp.mitarbeiter_aktiv, resp.mitarbeiter_austrittsdatum = ma_info
            out.append(resp)
        return out

    antraege = await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        status_filter=status_val,
    )
    return [antrag_response(antrag) for antrag in antraege]


@router.patch("/{antrag_id}/approve", response_model=AntragResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def approve_antrag(
    request: Request,
    antrag_id: uuid.UUID,
    data: AntragApprovalRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Approve or reject a leave request (Admin only)."""
    if data.status not in _APPROVAL_TARGET_STATUSES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Zielstatus muss 'genehmigt' oder 'abgelehnt' sein",
        )

    antrag_repo = AntragRepo(db)
    antrag = await antrag_repo.get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")

    if antrag.typ in (AntragTyp.KRANK.value, AntragTyp.KRANK_OHNE_LFZ.value):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Krankmeldungen sind Anzeigen und werden nicht genehmigt — Status ist 'angezeigt'",
        )

    if antrag.status != AntragStatus.OFFEN.value:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Antrag wurde bereits bearbeitet")

    if data.status == AntragStatus.GENEHMIGT.value:
        await assert_antrag_im_beschaeftigungsfenster(
            db, tenant_id, antrag.user_id, antrag.typ, antrag.von_datum, antrag.bis_datum
        )
        await assert_genehmigung_ohne_doppelung(db, tenant_id, antrag)

        # Prüfe Urlaubskontingent bei Genehmigung von Urlaubsanträgen
        # (Issue #113: Offene Anträge werden nicht als Verbrauch gezählt,
        # daher muss bei Genehmigung nochmals geprüft werden)
        if antrag.typ == AntragTyp.URLAUB.value:
            berechnung = await berechne_abwesenheit(
                db,
                tenant_id,
                antrag.von_datum,
                antrag.bis_datum,
                mitarbeiter_id=antrag.user_id,
                urlaubskonto_svc=urlaubskonto_service,
                kalender_repo_cls=ArbeitszeitkalenderRepo,
            )
            await pruefe_urlaubskontingent(
                db,
                tenant_id,
                antrag.user_id,
                berechnung["tage_je_jahr"],
                urlaubskonto_svc=urlaubskonto_service,
            )

    old_status = antrag.status
    before_dict = antrag_audit_dict(antrag)
    genehmigt_am = datetime.now(timezone.utc)

    try:
        updated = await antrag_repo.set_status(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            status=data.status,
            genehmigt_von=current_user.user_id,
            genehmigt_am=genehmigt_am,
            ablehnungsgrund=data.ablehnungsgrund if data.status == AntragStatus.ABGELEHNT.value else None,
            expected_status=AntragStatus.OFFEN.value,
        )
        if updated is None:
            await db.rollback()
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="Antrag wurde bereits bearbeitet",
            )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="approve_antrag",
            entitaet_typ="antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": old_status},
            neuer_wert={"status": data.status, "ablehnungsgrund": data.ablehnungsgrund},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="antrag",
            entity_id=antrag_id,
            action="APPROVE" if data.status == AntragStatus.GENEHMIGT.value else "REJECT",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=updated.von_datum,
            reason=data.ablehnungsgrund,
            before_dict=before_dict,
            after_dict=antrag_audit_dict(updated),
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.error("approve_antrag_persist_failed", tenant_id=str(tenant_id), antrag_id=str(antrag_id))
        raise

    return antrag_response(updated)


@router.get("/vorschau-tage", response_model=VorschauTageResponse)
@limiter.limit(RATE_LIMITS["history"])
async def vorschau_tage(
    request: Request,
    von_datum: date = Query(..., description="Start date YYYY-MM-DD"),
    bis_datum: date = Query(..., description="End date YYYY-MM-DD"),
    region: Optional[str] = Query(default=None, description="Optional DACH holiday region code"),
    mitarbeiter_id: Optional[uuid.UUID] = Query(default=None, description="Optional employee ID (admin only)"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Preview net working days, holidays, Betriebsferien, and estimated hours."""
    if bis_datum < von_datum:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="bis_datum darf nicht vor von_datum liegen",
        )
    if (bis_datum - von_datum).days + 1 > MAX_ABWESENHEIT_TAGE:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Zeitraum max. {MAX_ABWESENHEIT_TAGE} Tage",
        )
    ziel_user_id = current_user.user_id
    if mitarbeiter_id is not None and mitarbeiter_id != current_user.user_id:
        if not ist_admin_user(current_user):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Nur Administratoren dürfen Vorschauen für andere Mitarbeiter abfragen",
            )
        ziel_user_id = mitarbeiter_id

    berechnung = await berechne_abwesenheit(
        db,
        tenant_id,
        von_datum,
        bis_datum,
        region=region,
        mitarbeiter_id=ziel_user_id,
        urlaubskonto_svc=urlaubskonto_service,
        kalender_repo_cls=ArbeitszeitkalenderRepo,
    )
    return VorschauTageResponse(
        von_datum=von_datum,
        bis_datum=bis_datum,
        arbeitstage_netto=float(berechnung["arbeitstage_netto"]),
        kalender_tage=berechnung["kalender_tage"],
        feiertage_im_zeitraum=berechnung["feiertage_im_zeitraum"],
        betriebsferien_tage=float(berechnung["betriebsferien_tage"]),
        geschaetzte_stunden=float(berechnung["geschaetzte_stunden"]),
        zeitmodell_name=berechnung["zeitmodell_name"],
        wochen_arbeitstage=berechnung["wochen_arbeitstage"],
    )


@router.get("/{antrag_id}/kontext", response_model=AntragPruefKontextResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_antrag_kontext(
    request: Request,
    antrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Prüf-Kontext (Resturlaub, Beschäftigungsstatus/Austritt, Kollisionen) für einen Antrag."""
    antrag = await AntragRepo(db).get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")
    await assert_antrag_kontext_zugriff(db, tenant_id, current_user, antrag)
    return await ermittle_antrag_pruef_kontext(db, tenant_id, antrag)


@router.get("/{antrag_id}", response_model=AntragResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_antrag(
    request: Request,
    antrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Get single leave request by ID (own requests only)."""
    antrag = await AntragRepo(db).get(
        tenant_id=tenant_id,
        antrag_id=antrag_id,
        user_id=current_user.user_id,
    )
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")
    return antrag_response(antrag)


@router.patch("/{antrag_id}/withdraw", response_model=AntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def withdraw_antrag(
    request: Request,
    antrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Withdraw a leave request (owner only, only if OFFEN)."""
    antrag_repo = AntragRepo(db)
    antrag = await antrag_repo.get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")

    if antrag.user_id != current_user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")

    if antrag.typ in (AntragTyp.KRANK.value, AntragTyp.KRANK_OHNE_LFZ.value):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Krankmeldungen können nicht zurückgezogen werden; korrigiere die Daten per Korrektur-Eintrag",
        )

    if antrag.status != AntragStatus.OFFEN.value:
        detail = (
            "Can only withdraw OFFEN requests (genehmigte Anträge über /stornieren mit Begründung aufheben)"
            if antrag.status == AntragStatus.GENEHMIGT.value
            else "Can only withdraw OFFEN requests"
        )
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail)

    before_dict = antrag_audit_dict(antrag)
    try:
        updated = await antrag_repo.withdraw(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            user_id=current_user.user_id,
            expected_status=AntragStatus.OFFEN.value,
        )
        if updated is None:
            await db.rollback()
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="Antrag wurde bereits bearbeitet",
            )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="withdraw_antrag",
            entitaet_typ="antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": antrag.status},
            neuer_wert={"status": AntragStatus.ZURUECKGEZOGEN.value},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="antrag",
            entity_id=antrag_id,
            action="WITHDRAW",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=updated.von_datum,
            before_dict=before_dict,
            after_dict=antrag_audit_dict(updated),
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.error("withdraw_antrag_persist_failed", tenant_id=str(tenant_id), antrag_id=str(antrag_id))
        raise

    return antrag_response(updated)
