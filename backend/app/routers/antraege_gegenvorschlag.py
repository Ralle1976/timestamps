"""Antrags-Gegenvorschlag-Workflow (§12.4) unter /api/v1/antraege."""
from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.schemas import AntragResponse, AntragStatus, AntragTyp
from app.repositories.antrag_repo import AntragRepo
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.repositories.audit_repo import AuditRepo
from app.services import urlaubskonto_service
from app.services.antrag_beschaeftigungsfenster import assert_antrag_im_beschaeftigungsfenster
from app.services.antrag_service import (
    AntragGegenvorschlagAblehnenRequest,
    AntragGegenvorschlagAnnehmenRequest,
    AntragGegenvorschlagRequest,
    antrag_audit_dict,
    antrag_response,
    berechne_abwesenheit,
    pruefe_urlaubskontingent,
)
from app.services.antrag_ueberlappung import assert_genehmigung_ohne_doppelung
from app.services.audit_history_helper import actor_role_for, record_change_history

router = APIRouter(prefix="/antraege", tags=["Anträge"])


@router.post("/{antrag_id}/gegenvorschlag", response_model=AntragResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def antrag_gegenvorschlag(
    request: Request,
    antrag_id: uuid.UUID,
    data: AntragGegenvorschlagRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Admin macht Gegenvorschlag (Daten/Typ/Grund); Original bleibt unberuehrt."""
    antrag = await AntragRepo(db).get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")
    if antrag.typ in (AntragTyp.KRANK.value, AntragTyp.KRANK_OHNE_LFZ.value):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Krankmeldungen erlauben keinen Gegenvorschlag",
        )
    if antrag.status != AntragStatus.OFFEN.value:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Gegenvorschlag nur aus Status 'offen' moeglich (aktuell: {antrag.status})",
        )

    before_dict = antrag_audit_dict(antrag)
    jetzt = datetime.now(timezone.utc)
    ziel_typ = data.typ.value if data.typ is not None else antrag.typ

    await assert_antrag_im_beschaeftigungsfenster(
        db, tenant_id, antrag.user_id, ziel_typ, data.von_datum, data.bis_datum
    )
    await assert_genehmigung_ohne_doppelung(
        db,
        tenant_id,
        antrag,
        von_datum=data.von_datum,
        bis_datum=data.bis_datum,
        typ=ziel_typ,
        subjekt="Gegenvorschlag",
        hinweis="Anderen Zeitraum wählen.",
    )

    try:
        antrag.status = AntragStatus.GEGENVORSCHLAG.value
        antrag.gegenvorschlag_von_datum = data.von_datum
        antrag.gegenvorschlag_bis_datum = data.bis_datum
        antrag.gegenvorschlag_typ = ziel_typ
        antrag.gegenvorschlag_grund = data.grund
        antrag.gegenvorschlag_von = current_user.user_id
        antrag.gegenvorschlag_am = jetzt
        antrag.updated_at = datetime.now(timezone.utc)
        await db.flush()

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="antrag_gegenvorschlag",
            entitaet_typ="antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": AntragStatus.OFFEN.value},
            neuer_wert={
                "status": AntragStatus.GEGENVORSCHLAG.value,
                "gegenvorschlag_von_datum": data.von_datum.isoformat(),
                "gegenvorschlag_bis_datum": data.bis_datum.isoformat(),
                "gegenvorschlag_typ": ziel_typ,
                "gegenvorschlag_grund": data.grund,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="antrag",
            entity_id=antrag_id,
            action="COUNTER_PROPOSAL",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=data.von_datum,
            reason=data.grund,
            before_dict=before_dict,
            after_dict=antrag_audit_dict(antrag),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return antrag_response(antrag)


@router.post("/{antrag_id}/gegenvorschlag-annehmen", response_model=AntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def antrag_gegenvorschlag_annehmen(
    request: Request,
    antrag_id: uuid.UUID,
    data: Optional[AntragGegenvorschlagAnnehmenRequest] = Body(default=None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Besitzer nimmt Gegenvorschlag an -> Kontingent pruefen, Werte uebernehmen, genehmigt."""
    antrag = await AntragRepo(db).get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")
    if antrag.user_id != current_user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")
    if antrag.status != AntragStatus.GEGENVORSCHLAG.value:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Nur Antraege im Status 'gegenvorschlag' koennen angenommen werden (Status: {antrag.status})",
        )
    if antrag.gegenvorschlag_von_datum is None or antrag.gegenvorschlag_bis_datum is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Gegenvorschlag enthaelt keinen gueltigen Zeitraum")

    ziel_von = antrag.gegenvorschlag_von_datum
    ziel_bis = antrag.gegenvorschlag_bis_datum
    ziel_typ = antrag.gegenvorschlag_typ or antrag.typ

    await assert_antrag_im_beschaeftigungsfenster(db, tenant_id, antrag.user_id, ziel_typ, ziel_von, ziel_bis)
    await assert_genehmigung_ohne_doppelung(
        db, tenant_id, antrag, von_datum=ziel_von, bis_datum=ziel_bis, typ=ziel_typ
    )

    berechnung = await berechne_abwesenheit(
        db,
        tenant_id,
        ziel_von,
        ziel_bis,
        mitarbeiter_id=antrag.user_id,
        urlaubskonto_svc=urlaubskonto_service,
        kalender_repo_cls=ArbeitszeitkalenderRepo,
    )
    if ziel_typ == AntragTyp.URLAUB.value:
        await pruefe_urlaubskontingent(
            db,
            tenant_id,
            antrag.user_id,
            berechnung["tage_je_jahr"],
            urlaubskonto_svc=urlaubskonto_service,
        )

    before_dict = antrag_audit_dict(antrag)
    jetzt = datetime.now(timezone.utc)
    notiz = data.notiz if data else None

    try:
        antrag.von_datum = ziel_von
        antrag.bis_datum = ziel_bis
        antrag.typ = ziel_typ
        antrag.dauer_stunden = berechnung["geschaetzte_stunden"]
        antrag.status = AntragStatus.GENEHMIGT.value
        antrag.genehmigt_von = antrag.gegenvorschlag_von or current_user.user_id
        antrag.genehmigt_am = jetzt
        antrag.updated_at = datetime.now(timezone.utc)
        await db.flush()

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="antrag_gegenvorschlag_angenommen",
            entitaet_typ="antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": AntragStatus.GEGENVORSCHLAG.value},
            neuer_wert={
                "status": AntragStatus.GENEHMIGT.value,
                "von_datum": ziel_von.isoformat(),
                "bis_datum": ziel_bis.isoformat(),
                "typ": ziel_typ,
                "dauer_stunden": float(berechnung["geschaetzte_stunden"]),
                "notiz": notiz,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="antrag",
            entity_id=antrag_id,
            action="ACCEPT_COUNTER_PROPOSAL",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=ziel_von,
            reason=notiz or antrag.gegenvorschlag_grund,
            before_dict=before_dict,
            after_dict=antrag_audit_dict(antrag),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return antrag_response(antrag)


@router.post("/{antrag_id}/gegenvorschlag-ablehnen", response_model=AntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def antrag_gegenvorschlag_ablehnen(
    request: Request,
    antrag_id: uuid.UUID,
    data: Optional[AntragGegenvorschlagAblehnenRequest] = Body(default=None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Besitzer lehnt Gegenvorschlag ab -> Status 'abgelehnt', Originaldaten bleiben."""
    antrag = await AntragRepo(db).get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag not found")
    if antrag.user_id != current_user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")
    if antrag.status != AntragStatus.GEGENVORSCHLAG.value:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Nur Antraege im Status 'gegenvorschlag' koennen abgelehnt werden (Status: {antrag.status})",
        )

    before_dict = antrag_audit_dict(antrag)
    jetzt = datetime.now(timezone.utc)
    grund = data.grund if data and data.grund else None

    try:
        antrag.status = AntragStatus.ABGELEHNT.value
        if grund is not None:
            antrag.ablehnungsgrund = grund
        antrag.genehmigt_von = current_user.user_id
        antrag.genehmigt_am = jetzt
        antrag.updated_at = datetime.now(timezone.utc)
        await db.flush()

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="antrag_gegenvorschlag_abgelehnt",
            entitaet_typ="antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": AntragStatus.GEGENVORSCHLAG.value},
            neuer_wert={"status": AntragStatus.ABGELEHNT.value, "ablehnungsgrund": antrag.ablehnungsgrund},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="antrag",
            entity_id=antrag_id,
            action="REJECT_COUNTER_PROPOSAL",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            valid_from_date=antrag.von_datum,
            reason=grund,
            before_dict=before_dict,
            after_dict=antrag_audit_dict(antrag),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return antrag_response(antrag)
