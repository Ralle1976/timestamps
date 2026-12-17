"""TimeStamps Backend - Arbeitsunfaelle-Router (MS 15).

Arbeitsunfall-Dokumentation nach SGB VII §193: erfassen (erfasst),
bearbeiten (nur erfasst), BG-Meldung binnen Meldefrist, Abschluss,
Melde-PDF und Storno statt Loeschung (GoBD). Lesen: Backoffice-Rollen
oder die betroffene Person; Schreiben: admin/kolonnenfuehrer.
Gesundheitsdaten (Hergang, Verletzungsart) gehen NIE in Audit oder Logs.
"""
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import (
    get_current_tenant_id,
    get_current_user,
    TokenPayload,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.arbeitsunfall import ARBEITSUNFALL_STATUS, Arbeitsunfall
from app.repositories.audit_repo import AuditRepo
from app.schemas.arbeitsunfall import (
    ArbeitsunfallCreateRequest,
    ArbeitsunfallResponse,
    ArbeitsunfallUpdateRequest,
    arbeitsunfall_response,
)
from app.services.arbeitsunfall_regeln import ist_meldepflichtig
from app.services.arbeitsunfall_service import ArbeitsunfallError, ArbeitsunfallService

logger = structlog.get_logger()

router = APIRouter(prefix="/arbeitsunfaelle", tags=["Arbeitsunfaelle (MS 15)"])

# Lesen duerfen Backoffice-Rollen + Kolonnenfuehrer; die betroffene Person
# ihren eigenen Eintrag (Art. 15 DSGVO). Erfassen/Bearbeiten/Melden/Abschluss
# duerfen alle schreibenden Fuehrungs-/Verwaltungsrollen (ohne pruefer_readonly);
# Storno bleibt admin-only (require_admin).
BACKOFFICE_ROLLEN = (
    "admin",
    "disponent",
    "projektleiter",
    "kolonnenführer",
    "sachbearbeiter_lohn",
    "pruefer_readonly",
)
ARBEITSUNFALL_SCHREIB_ROLLEN = (
    "admin",
    "disponent",
    "projektleiter",
    "kolonnenführer",
    "sachbearbeiter_lohn",
)


def ist_backoffice(current_user: TokenPayload) -> bool:
    """Lesen duerfen Backoffice-Rollen + Kolonnenfuehrer."""
    mitarbeiter = current_user.mitarbeiter
    return bool(mitarbeiter and mitarbeiter.rolle in BACKOFFICE_ROLLEN)


async def require_arbeitsunfall_schreiber(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Erfassen/Bearbeiten/BG-Meldung/Abschluss fuer aktive Schreib-Rollen (nie pruefer_readonly)."""
    mitarbeiter = current_user.mitarbeiter
    if (
        not mitarbeiter
        or not getattr(mitarbeiter, "is_active", True)
        or mitarbeiter.rolle not in ARBEITSUNFALL_SCHREIB_ROLLEN
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Keine Berechtigung zum Erfassen oder Melden von Arbeitsunfällen",
        )
    return current_user


async def _raise_error(db: AsyncSession, exc: ArbeitsunfallError) -> None:
    await db.rollback()
    raise HTTPException(exc.status_code, detail=exc.meldung)


@router.get("", response_model=List[ArbeitsunfallResponse])
@limiter.limit(RATE_LIMITS["history"])
async def liste_arbeitsunfaelle(
    request: Request,
    status_filter: str = Query(None, alias="status"),
    mitarbeiter_id: uuid.UUID = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liste der Unfall-Dokumentationen des Mandanten (neueste zuerst).
    Nur Backoffice-Rollen; status/mitarbeiter_id optional filternd."""
    if not ist_backoffice(current_user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    try:
        if status_filter is not None and status_filter not in ARBEITSUNFALL_STATUS:
            raise ArbeitsunfallError("Unbekannter Status-Filter", status_code=422)
        stmt = select(Arbeitsunfall).where(
            Arbeitsunfall.tenant_id == tenant_id
        ).order_by(Arbeitsunfall.created_at.desc()).limit(200)
        if status_filter is not None:
            stmt = stmt.where(Arbeitsunfall.status == status_filter)
        if mitarbeiter_id is not None:
            stmt = stmt.where(Arbeitsunfall.mitarbeiter_id == mitarbeiter_id)
        unfalle = (await db.execute(stmt)).scalars().all()
        return [arbeitsunfall_response(u) for u in unfalle]
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)


@router.post("", response_model=ArbeitsunfallResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def erfasse_arbeitsunfall(
    request: Request,
    data: ArbeitsunfallCreateRequest,
    current_user: TokenPayload = Depends(require_arbeitsunfall_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Neue Unfall-Dokumentation (Status 'erfasst'); Nummer und Meldefrist
    serverseitig. Gesundheitsdaten bleiben aus dem Audit ausgeschlossen."""
    service = ArbeitsunfallService(db)
    try:
        unfall = await service.anlegen(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="arbeitsunfall_erfasst",
            entitaet_typ="arbeitsunfall",
            entitaet_id=unfall.id,
            neuer_wert={
                "unfall_nummer": unfall.unfall_nummer,
                "meldepflichtig": ist_meldepflichtig(unfall),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "arbeitsunfall_erfassen_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise
    return arbeitsunfall_response(unfall)


@router.get("/{unfall_id}", response_model=ArbeitsunfallResponse)
@limiter.limit(RATE_LIMITS["history"])
async def lese_arbeitsunfall(
    request: Request,
    unfall_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Einzelabruf: Backoffice-Rollen oder die betroffene Person (Art. 15)."""
    try:
        unfall = await ArbeitsunfallService(db).laden(tenant_id, unfall_id)
        if not ist_backoffice(current_user) and unfall.mitarbeiter_id != current_user.user_id:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Kein Zugriff auf fremde Unfall-Dokumentation",
            )
        return arbeitsunfall_response(unfall)
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)


@router.put("/{unfall_id}", response_model=ArbeitsunfallResponse)
@limiter.limit(RATE_LIMITS["update"])
async def bearbeite_arbeitsunfall(
    request: Request,
    unfall_id: uuid.UUID,
    data: ArbeitsunfallUpdateRequest,
    current_user: TokenPayload = Depends(require_arbeitsunfall_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Bearbeitung nur im Status 'erfasst' (nach BG-Meldung: Storno +
    Neuanlage)."""
    service = ArbeitsunfallService(db)
    try:
        unfall = await service.aktualisieren(
            tenant_id=tenant_id,
            unfall_id=unfall_id,
            data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="arbeitsunfall_bearbeitet",
            entitaet_typ="arbeitsunfall",
            entitaet_id=unfall_id,
            neuer_wert={"geaenderte_felder": sorted(data.model_fields_set)},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except ArbeitsunfallError as exc:
        await _raise_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "arbeitsunfall_bearbeiten_persist_failed",
            tenant_id=str(tenant_id),
            unfall_id=str(unfall_id),
        )
        raise
    return arbeitsunfall_response(unfall)
