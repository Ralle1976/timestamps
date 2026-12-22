"""TimeStamps Backend - Regieberichte-Router (MS 14).

Mobiler digitaler Kunden-Regiebericht: anlegen (offen), bearbeiten (nur
offen), mit Touch-/Maus-Signatur signieren (PNG data-URL + Unterzeichner +
serverseitiger Zeitstempel + SHA-256-Nachweis), gebrandetes Kunden-PDF
herunterladen und stornieren (GoBD, Grund-Pflicht). Alles hinter dem
Feature-Flag-Gate (403 wenn Modul aus).
"""
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.abteilung_rbac import READONLY_ROLES, resolve_department_scope
from app.core.auth import get_current_tenant_id, get_current_user, require_admin, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.routers.auftraege_helfer import pruefe_auftrag_sichtbar
from app.schemas.aussendienst import (
    RegieberichtCreateRequest,
    RegieberichtResponse,
    RegieberichtSignaturRequest,
    RegieberichtUpdateRequest,
    regiebericht_response,
)
from app.services.aussendienst_service import (
    AussendienstError,
    _scope_user,
    pruefe_zeitbuchung_zugriff,
    sicherstelle_aktiv,
)
from app.services.regiebericht_service import RegieberichtService

logger = structlog.get_logger()

router = APIRouter(prefix="/aussendienst/regieberichte", tags=["Regieberichte (MS 14)"])


async def _raise_error(db: AsyncSession, exc: AussendienstError) -> None:
    await db.rollback()
    raise HTTPException(exc.status_code, detail=exc.meldung)


async def _gate(db: AsyncSession, tenant_id) -> None:
    await sicherstelle_aktiv(db, tenant_id)


@router.get("", response_model=List[RegieberichtResponse])
@limiter.limit(RATE_LIMITS["history"])
async def liste_regieberichte(
    request: Request,
    auftrag_id: uuid.UUID = Query(None),
    status_filter: str = Query(None, alias="status"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liste der Regieberichte des Mandanten (neueste zuerst), Filter je
    nach Auftrag oder Status (offen/signiert/storniert)."""
    try:
        await _gate(db, tenant_id)
        if status_filter is not None and status_filter not in ("offen", "signiert", "storniert"):
            raise AussendienstError("Unbekannter Status-Filter", status_code=422)
        berichte = await RegieberichtService(db).liste_gefiltert(
            tenant_id=tenant_id,
            current_user=current_user,
            auftrag_id=auftrag_id,
            status_filter=status_filter,
        )
        return [regiebericht_response(b) for b in berichte]
    except AussendienstError as exc:
        await _raise_error(db, exc)


@router.post("", response_model=RegieberichtResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def anlegen_regiebericht(
    request: Request,
    data: RegieberichtCreateRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Neuer Regiebericht (Status 'offen'); Bericht-Nummer serverseitig."""
    service = RegieberichtService(db)
    try:
        await _gate(db, tenant_id)
        if hasattr(current_user, "mitarbeiter"):
            scope = await resolve_department_scope(db, _scope_user(current_user, tenant_id))
            if scope.role in READONLY_ROLES:
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Read-only role: writes are not permitted")
            await pruefe_auftrag_sichtbar(
                db,
                current_user=current_user,
                tenant_id=tenant_id,
                auftrag_id=data.auftrag_id,
            )
            if data.zeitbuchung_id is not None:
                buchung = await pruefe_zeitbuchung_zugriff(
                    db, tenant_id, data.zeitbuchung_id, current_user, for_write=False
                )
                buchung_auftrag_id = getattr(buchung, "auftrag_id", None)
                if buchung_auftrag_id is not None and buchung_auftrag_id != data.auftrag_id:
                    await pruefe_auftrag_sichtbar(
                        db,
                        current_user=current_user,
                        tenant_id=tenant_id,
                        auftrag_id=buchung_auftrag_id,
                    )
        bericht = await service.anlegen(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="regiebericht_erstellt",
            entitaet_typ="regiebericht",
            entitaet_id=bericht.id,
            neuer_wert={
                "bericht_nummer": bericht.bericht_nummer,
                "auftrag_id": str(data.auftrag_id),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except AussendienstError as exc:
        await _raise_error(db, exc)
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.error(
            "regiebericht_anlegen_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return regiebericht_response(bericht)


@router.get("/{bericht_id}", response_model=RegieberichtResponse)
@limiter.limit(RATE_LIMITS["history"])
async def lese_regiebericht(
    request: Request,
    bericht_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Einen Regiebericht lesen (ohne PDF-/Signatur-Bytes)."""
    try:
        await _gate(db, tenant_id)
        bericht = await RegieberichtService(db).pruefe_zugriff(
            tenant_id=tenant_id,
            bericht_id=bericht_id,
            current_user=current_user,
            for_write=False,
        )
        return regiebericht_response(bericht)
    except AussendienstError as exc:
        await _raise_error(db, exc)


@router.put("/{bericht_id}", response_model=RegieberichtResponse)
@limiter.limit(RATE_LIMITS["update"])
async def aktualisiere_regiebericht(
    request: Request,
    bericht_id: uuid.UUID,
    data: RegieberichtUpdateRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Bearbeitung nur im Status 'offen' (nach Signatur: Storno + Neuanlage)."""
    service = RegieberichtService(db)
    try:
        await _gate(db, tenant_id)
        if hasattr(service, "pruefe_zugriff"):
            await service.pruefe_zugriff(
                tenant_id=tenant_id,
                bericht_id=bericht_id,
                current_user=current_user,
                for_write=True,
            )
        bericht = await service.aktualisieren(
            tenant_id=tenant_id,
            bericht_id=bericht_id,
            data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="regiebericht_bearbeitet",
            entitaet_typ="regiebericht",
            entitaet_id=bericht_id,
            neuer_wert={
                "geaenderte_felder": sorted(data.model_fields_set),
                "positionen_anzahl": len(bericht.positionen or []),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except AussendienstError as exc:
        await _raise_error(db, exc)
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.error(
            "regiebericht_aktualisieren_persist_failed",
            tenant_id=str(tenant_id),
            bericht_id=str(bericht_id),
        )
        raise
    return regiebericht_response(bericht)


@router.post("/{bericht_id}/signatur", response_model=RegieberichtResponse)
@limiter.limit(RATE_LIMITS["report_generate"])
async def signiere_regiebericht(
    request: Request,
    bericht_id: uuid.UUID,
    data: RegieberichtSignaturRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Touch-/Maus-Signatur anwenden: Status 'signiert', serverseitiger
    Zeitpunkt, SHA-256-Nachweis-Hash und gebrandetes PDF (atomar + Audit)."""
    service = RegieberichtService(db)
    try:
        await _gate(db, tenant_id)
        if hasattr(service, "pruefe_zugriff"):
            await service.pruefe_zugriff(
                tenant_id=tenant_id,
                bericht_id=bericht_id,
                current_user=current_user,
                for_write=True,
            )
        bericht = await service.signieren(
            tenant_id=tenant_id,
            bericht_id=bericht_id,
            data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="regiebericht_signiert",
            entitaet_typ="regiebericht",
            entitaet_id=bericht_id,
            neuer_wert={
                "bericht_nummer": bericht.bericht_nummer,
                "unterzeichner": bericht.unterzeichner_name,
                "unterschrift_hash": bericht.unterschrift_hash,
                "pdf_hash": bericht.pdf_hash,
                "unterschrift_zeitpunkt": bericht.unterschrift_zeitpunkt.isoformat(),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except AussendienstError as exc:
        await _raise_error(db, exc)
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.error(
            "regiebericht_signieren_persist_failed",
            tenant_id=str(tenant_id),
        )
        raise
    return regiebericht_response(bericht)


@router.get("/{bericht_id}/pdf", response_class=Response)
@limiter.limit(RATE_LIMITS["download"])
async def regiebericht_pdf_download(
    request: Request,
    bericht_id: uuid.UUID,
    neu: bool = Query(False),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Kunden-PDF herunterladen; stored bytes are the evidence, 'offen'
    darf neu generieren (?neu=true)."""
    try:
        await _gate(db, tenant_id)
        service = RegieberichtService(db)
        await service.pruefe_zugriff(
            tenant_id=tenant_id,
            bericht_id=bericht_id,
            current_user=current_user,
            for_write=False,
        )
        pdf = await service.pdf_holen(
            tenant_id=tenant_id,
            bericht_id=bericht_id,
            neu_generieren=neu,
        )
        return Response(
            content=pdf,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="regiebericht.pdf"',
            },
        )
    except AussendienstError as exc:
        await _raise_error(db, exc)


@router.delete("/{bericht_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def storno_regiebericht(
    request: Request,
    bericht_id: uuid.UUID,
    grund: str = Query(..., min_length=5, max_length=1000),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Storno statt Loeschung (GoBD) - admin/kolonnenfuehrer mit Pflicht-Grund."""
    service = RegieberichtService(db)
    try:
        await _gate(db, tenant_id)
        if hasattr(service, "pruefe_zugriff"):
            await service.pruefe_zugriff(
                tenant_id=tenant_id,
                bericht_id=bericht_id,
                current_user=current_user,
                for_write=True,
            )
        bericht = await service.stornieren(
            tenant_id=tenant_id,
            bericht_id=bericht_id,
            grund=grund,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="regiebericht_storniert",
            entitaet_typ="regiebericht",
            entitaet_id=bericht_id,
            neuer_wert={
                "storno_grund": grund,
                "bericht_nummer": bericht.bericht_nummer,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except AussendienstError as exc:
        await _raise_error(db, exc)
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.error(
            "regiebericht_storno_persist_failed",
            tenant_id=str(tenant_id),
            bericht_id=str(bericht_id),
        )
        raise
    return None
