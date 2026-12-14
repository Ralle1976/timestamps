"""TimeStamps Backend - Aussendienst Pro Router (MS 14).

Feature-Flag-Gate (403 wenn Modul aus), VMA-Vorschlag und die
Aussendienst-Felder 1:1 zur Auftragsbuchung (Schicht B). GET /status ist
fuer alle Rollen offen (Frontend-Gating); schreibende Endpoints sind
authentifiziert, das Backoffice sieht alles (LISTE-Regeln wie
/zeitbuchungen).
"""
from datetime import date
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import get_current_tenant_id, get_current_user, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.schemas.aussendienst import (
    AussendienstBuchungPutRequest,
    AussendienstBuchungResponse,
    AussendienstStatusResponse,
    DreimonatsfristResponse,
    VorschlagResponse,
)
from app.services.aussendienst_service import (
    AussendienstError,
    AussendienstService,
    assert_owner_or_department_access,
    pruefe_zeitbuchung_zugriff,
    sicherstelle_aktiv,
)
from app.services.vma import (
    AUSLANDS_PAUSCHALEN_BMF,
    VMA_8H_EUR,
    VMA_24H_EUR,
    pruefe_bmf_aktualitaet,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/aussendienst", tags=["Aussendienst (MS 14)"])


async def _raise_error(db: AsyncSession, exc: AussendienstError) -> None:
    """Business rule violation -> rollback + HTTP status aus dem Service."""
    await db.rollback()
    raise HTTPException(exc.status_code, detail=exc.meldung)


@router.get("/status", response_model=AussendienstStatusResponse)
@limiter.limit(RATE_LIMITS["history"])
async def aussendienst_status(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Modul-Status fuer alle Rollen (Frontend-Gating ohne 403-Rauschen)."""
    from app.services.aussendienst_service import ist_aktiv

    aktiv = await ist_aktiv(db, tenant_id)
    return AussendienstStatusResponse(
        aktiv=aktiv,
        vma_8h_eur=f"{VMA_8H_EUR:.2f}",
        vma_24h_eur=f"{VMA_24H_EUR:.2f}",
    )


@router.get("/vma-pauschalen")
@limiter.limit(RATE_LIMITS["history"])
async def vma_pauschalen_tabelle(
    request: Request,
    bezugsdatum: Optional[date] = Query(None, description="Bezugsdatum fuer BMF-Aktualitaetspruefung"),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Offizielle BMF-Verpflegungs- und Uebernachtungspauschalen (Inland & Ausland) inkl. Aktualitaetswarnung."""
    return {
        "bmf_aktualitaet": pruefe_bmf_aktualitaet(bezugsdatum),
        "pauschalen": [
            {
                "code": p.code,
                "land": p.land,
                "stadt": p.stadt,
                "vma_24h_eur": f"{p.vma_24h_eur:.2f}",
                "vma_8h_eur": f"{p.vma_8h_eur:.2f}",
                "uebernachtung_eur": f"{p.uebernachtung_eur:.2f}",
                "waehrung": p.waehrung,
            }
            for p in AUSLANDS_PAUSCHALEN_BMF
        ],
    }


@router.get("/dreimonatsfrist", response_model=DreimonatsfristResponse)
@limiter.limit(RATE_LIMITS["history"])
async def vma_dreimonatsfrist(
    request: Request,
    auftrag_id: uuid.UUID = Query(..., description="Einsatzstelle / Auftrag"),
    user_id: Optional[uuid.UUID] = Query(None, description="Mitarbeiter-ID; Default eigener Benutzer"),
    stichtag: Optional[date] = Query(None, description="Stichtag fuer Fristpruefung; Default heute"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Prueft die 3-Monats-Frist fuer steuerfreie VMA (§ 9 Abs. 4a Satz 6 EStG)."""
    ziel_user = user_id or current_user.user_id
    try:
        await sicherstelle_aktiv(db, tenant_id)
        if hasattr(current_user, "mitarbeiter"):
            await assert_owner_or_department_access(
                db, current_user, tenant_id, ziel_user, for_write=False
            )
        return await AussendienstService(db).dreimonatsfrist_pruefen(
            tenant_id=tenant_id,
            user_id=ziel_user,
            auftrag_id=auftrag_id,
            stichtag=stichtag,
        )
    except AussendienstError as exc:
        await _raise_error(db, exc)


@router.get("/buchungen/{zeitbuchung_id}/vorschlag", response_model=VorschlagResponse)
@limiter.limit(RATE_LIMITS["history"])
async def vma_vorschlag(
    request: Request,
    zeitbuchung_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """VMA-Vorschlag aus der Buchungsdauer (R 9.11 LStR)."""
    try:
        await sicherstelle_aktiv(db, tenant_id)
        if hasattr(current_user, "mitarbeiter"):
            await pruefe_zeitbuchung_zugriff(db, tenant_id, zeitbuchung_id, current_user, for_write=False)
        return await AussendienstService(db).vorschlag(tenant_id, zeitbuchung_id)
    except AussendienstError as exc:
        await _raise_error(db, exc)


@router.get("/buchungen/{zeitbuchung_id}", response_model=Optional[AussendienstBuchungResponse])
@limiter.limit(RATE_LIMITS["history"])
async def lese_aussendienst_felder(
    request: Request,
    zeitbuchung_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aussendienst-Felder zur Auftragsbuchung; null wenn keine existiert."""
    try:
        await sicherstelle_aktiv(db, tenant_id)
        if hasattr(current_user, "mitarbeiter"):
            await pruefe_zeitbuchung_zugriff(db, tenant_id, zeitbuchung_id, current_user, for_write=False)
        return await AussendienstService(db).lese_felder(tenant_id, zeitbuchung_id)
    except AussendienstError as exc:
        await _raise_error(db, exc)


@router.put("/buchungen/{zeitbuchung_id}", response_model=AussendienstBuchungResponse)
@limiter.limit(RATE_LIMITS["update"])
async def speichere_aussendienst_felder(
    request: Request,
    zeitbuchung_id: uuid.UUID,
    data: AussendienstBuchungPutRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aussendienst-Felder speichern (upsert, absent = Feld bleibt).
    Der VMA-Betrag wird serverseitig fixiert - ein Client-Betrag gibt es
    nicht im Vertrag. Audit-Eintrag in derselben Transaktion."""
    service = AussendienstService(db)
    try:
        await sicherstelle_aktiv(db, tenant_id)
        if hasattr(current_user, "mitarbeiter"):
            await pruefe_zeitbuchung_zugriff(db, tenant_id, zeitbuchung_id, current_user, for_write=True)
        ergebnis = await service.speichere_felder(
            tenant_id=tenant_id,
            zeitbuchung_id=zeitbuchung_id,
            data=data,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="aussendienst_felder_gespeichert",
            entitaet_typ="aussendienst_buchung",
            entitaet_id=zeitbuchung_id,
            neuer_wert={
                "fahrtzeit_minuten": data.fahrtzeit_minuten,
                "fahrtzeit_bezahlt": data.fahrtzeit_bezahlt,
                "kilometer": str(data.kilometer) if data.kilometer is not None else None,
                "vma_typ": data.vma_typ,
                "vorschlag": data.vorschlag,
                "ausloese_eur": str(data.ausloese_eur) if data.ausloese_eur is not None else None,
                "material_notiz": (data.material_notiz or "")[:200] or None,
                "uebernachtung": data.uebernachtung,
                "uebernachtung_pauschale_eur": (
                    str(data.uebernachtung_pauschale_eur)
                    if data.uebernachtung_pauschale_eur is not None
                    else None
                ),
                "uebernachtung_ort": data.uebernachtung_ort,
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
            "aussendienst_felder_persist_failed",
            tenant_id=str(tenant_id),
            zeitbuchung_id=str(zeitbuchung_id),
        )
        raise
    return ergebnis
