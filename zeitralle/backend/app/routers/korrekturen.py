"""Nachkorrektur-Workflow (MS3): Antraege des Mitarbeiters.

Der Original-Stempel wird nie ueberschrieben. Ein Antrag beschreibt die
gewuenschte Aenderung; erst die Freigabe (korrekturen_entscheidung.py)
erzeugt einen neuen Eintrag und storniert das Original — atomar mit
Audit-Log. Diese Datei enthaelt nur die Mitarbeiter-Sicht.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    ADMIN_ROLES,
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.audit_repo import AuditRepo
from app.repositories.korrektur_repo import KorrekturRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.schemas.korrektur import (
    KorrekturAntragListe,
    KorrekturAntragResponse,
    KorrekturAntwortRequest,
    KorrekturCreateRequest,
    KorrekturGegenvorschlagAblehnenRequest,
    KorrekturGegenvorschlagAnnehmenRequest,
)
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.korrektur_service import (
    _as_datetime,
    _iso,
    baue_antwort,
    ersetze_zeiteintrag_atomar,
    namen_zu_ids,
)
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/korrekturen", tags=["Korrekturen"])

# Ein Zeitstempel in der Zukunft ist kein Tippfehler, sondern ein Datenfehler.
_ZUKUNFT_TOLERANZ = timedelta(minutes=5)


def _ist_admin(current_user: TokenPayload) -> bool:
    mitarbeiter = current_user.mitarbeiter
    return bool(
        mitarbeiter and mitarbeiter.is_active and mitarbeiter.rolle in ADMIN_ROLES
    )


def _alt_snapshot(entry: Zeiteintrag, feld: str) -> dict:
    if feld == "timestamp":
        return {"wert": _iso(entry.timestamp)}
    if feld == "typ":
        return {"wert": entry.typ}
    return {"wert": entry.notiz}


async def _lade_aktiven_antrag(
    db: AsyncSession, *, tenant_id: uuid.UUID, zeiteintrag_id: uuid.UUID, user_id: uuid.UUID
) -> Optional[KorrekturAntrag]:
    """Offener/Rueckfrage-Antrag desselben Mitarbeiters zum selben Eintrag."""
    stmt = (
        select(KorrekturAntrag)
        .where(KorrekturAntrag.tenant_id == tenant_id)
        .where(KorrekturAntrag.zeiteintrag_id == zeiteintrag_id)
        .where(KorrekturAntrag.user_id == user_id)
        .where(KorrekturAntrag.status.in_(("offen", "rueckfrage")))
    )
    return (await db.execute(stmt)).scalars().first()


# =============================================================================
# ANTRAG STELLEN
# =============================================================================


@router.post("", response_model=KorrekturAntragResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_korrektur(
    request: Request,
    data: KorrekturCreateRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Korrekturantrag zu einem eigenen, nicht stornierten Eintrag stellen."""
    repo = ZeiteintragRepo(db)
    korrektur_repo = KorrekturRepo(db)
    audit_repo = AuditRepo(db)

    entry = await repo.get(
        tenant_id=tenant_id,
        entry_id=data.zeiteintrag_id,
        user_id=current_user.user_id,
    )
    if entry is None:
        # Fremder Eintrag verhaelt sich wie nicht vorhanden (kein Info-Leak).
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Zeiteintrag nicht gefunden")
    if entry.is_storniert:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Der Eintrag ist storniert und kann nicht korrigiert werden",
        )

    vorhanden = await _lade_aktiven_antrag(
        db,
        tenant_id=tenant_id,
        zeiteintrag_id=entry.id,
        user_id=current_user.user_id,
    )
    if vorhanden is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Zu diesem Eintrag laeuft bereits ein Korrekturantrag",
        )

    alt_wert = _alt_snapshot(entry, data.feld)

    if data.feld == "timestamp":
        neu_ts = _as_datetime(data.neuer_wert)
        if neu_ts is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Ungueltiger Zeitstempel")
        if neu_ts > datetime.now(timezone.utc) + _ZUKUNFT_TOLERANZ:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Ein Zeitstempel in der Zukunft ist nicht zulaessig",
            )
        if neu_ts == _as_datetime(entry.timestamp):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Der neue Zeitstempel entspricht dem Original",
            )
        neu_wert = {"wert": neu_ts.isoformat()}
    else:
        if data.neuer_wert == alt_wert["wert"]:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Der neue Wert entspricht dem Original",
            )
        neu_wert = {"wert": data.neuer_wert}

    try:
        antrag = await korrektur_repo.create(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            zeiteintrag_id=entry.id,
            feld=data.feld,
            alt_wert=alt_wert,
            neu_wert=neu_wert,
            grund=data.grund,
        )

        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="korrektur_beantragt",
            entitaet_typ="korrektur_antrag",
            entitaet_id=antrag.id,
            neuer_wert={
                "zeiteintrag_id": str(entry.id),
                "feld": data.feld,
                "alt_wert": alt_wert,
                "neu_wert": neu_wert,
                "grund": data.grund,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "korrektur_create_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info(
        "korrektur_beantragt",
        tenant_id=str(tenant_id),
        user_id=str(current_user.user_id),
        antrag_id=str(antrag.id),
        feld=data.feld,
    )
    return await baue_antwort(db, antrag=antrag, entry=entry)


# =============================================================================
# EIGENE ANTRAEGE
# =============================================================================


@router.get("", response_model=KorrekturAntragListe)
@limiter.limit(RATE_LIMITS["history"])
async def list_eigene_korrekturen(
    request: Request,
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        pattern="^(offen|rueckfrage|gegenvorschlag|freigegeben|abgelehnt|zurueckgezogen)$",
    ),
    limit: int = Query(default=100, ge=1, le=200),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Eigene Korrekturantraege, neueste zuerst."""
    repo = KorrekturRepo(db)
    antraege = await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        status=status_filter,
        limit=limit,
    )
    namen = await namen_zu_ids(
        db,
        tenant_id=tenant_id,
        ids=[a.user_id for a in antraege]
        + [a.entschieden_von for a in antraege]
        + [getattr(a, "gegenvorschlag_von", None) for a in antraege],
    )
    items = [
        await baue_antwort(db, antrag=a, namen=namen, mit_arbzg=False)
        for a in antraege
    ]
    return KorrekturAntragListe(
        items=items,
        gesamt=len(items),
        offen=sum(1 for a in antraege if a.status == "offen"),
        rueckfrage=sum(1 for a in antraege if a.status == "rueckfrage"),
    )


# =============================================================================
# EINZELNER ANTRAG
# =============================================================================


@router.get("/{antrag_id}", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_korrektur(
    request: Request,
    antrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Antrag lesen: eigener Antrag oder (als Sachbearbeiter) jeder des Mandanten."""
    repo = KorrekturRepo(db)
    antrag = await repo.get(
        tenant_id=tenant_id,
        antrag_id=antrag_id,
        user_id=None if _ist_admin(current_user) else current_user.user_id,
    )
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    return await baue_antwort(db, antrag=antrag)


# =============================================================================
# ANTWORT AUF RUECKFRAGE
# =============================================================================


@router.post("/{antrag_id}/antwort", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def antworte_auf_rueckfrage(
    request: Request,
    antrag_id: uuid.UUID,
    data: KorrekturAntwortRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Mitarbeiter beantwortet die Rueckfrage; der Antrag geht zurueck in die Inbox."""
    korrektur_repo = KorrekturRepo(db)
    audit_repo = AuditRepo(db)

    antrag = await korrektur_repo.get(
        tenant_id=tenant_id, antrag_id=antrag_id, user_id=current_user.user_id
    )
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status != "rueckfrage":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Nur ein Antrag mit offener Rueckfrage kann beantwortet werden",
        )

    try:
        antwortet = await korrektur_repo.set_status(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            status="offen",
            antwort=data.antwort,
            user_id=current_user.user_id,
        )
        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="korrektur_antwort",
            entitaet_typ="korrektur_antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": "rueckfrage"},
            neuer_wert={"status": "offen", "antwort": data.antwort},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return await baue_antwort(db, antrag=antwortet)


# =============================================================================
# ANTRAG ZURUECKZIEHEN
# =============================================================================


@router.post("/{antrag_id}/zurueckziehen", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def ziehe_korrektur_zurueck(
    request: Request,
    antrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Mitarbeiter zieht seinen noch nicht entschiedenen Antrag zurueck."""
    korrektur_repo = KorrekturRepo(db)
    audit_repo = AuditRepo(db)

    antrag = await korrektur_repo.get(
        tenant_id=tenant_id, antrag_id=antrag_id, user_id=current_user.user_id
    )
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status not in ("offen", "rueckfrage"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Nur offene Antraege oder Rueckfragen koennen zurueckgezogen werden",
        )

    alt_status = antrag.status
    try:
        zurueckgezogen = await korrektur_repo.set_status(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            status="zurueckgezogen",
            entschieden_von=current_user.user_id,
            entschieden_am=datetime.now(timezone.utc),
            user_id=current_user.user_id,
        )
        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="korrektur_zurueckgezogen",
            entitaet_typ="korrektur_antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": alt_status},
            neuer_wert={"status": "zurueckgezogen"},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return await baue_antwort(db, antrag=zurueckgezogen, mit_arbzg=False)


# =============================================================================
# GEGENVORSCHLAG ANNEHMEN / ABLEHNEN (BESITZER)
# =============================================================================


@router.post("/{antrag_id}/gegenvorschlag-annehmen", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def gegenvorschlag_annehmen(
    request: Request,
    antrag_id: uuid.UUID,
    data: Optional[KorrekturGegenvorschlagAnnehmenRequest] = Body(default=None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Besitzer nimmt Gegenvorschlag an -> atomarer Ersatz-Eintrag + Storno Original."""
    antrag = await KorrekturRepo(db).get(
        tenant_id=tenant_id, antrag_id=antrag_id, user_id=current_user.user_id
    )
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status != "gegenvorschlag":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Nur ein Antrag im Status 'gegenvorschlag' kann angenommen werden (Status: {antrag.status})",
        )

    try:
        entschieden, neuer_eintrag = await ersetze_zeiteintrag_atomar(
            db,
            antrag=antrag,
            tenant_id=tenant_id,
            actor_user=current_user,
            quelle="gegenvorschlag",
            entscheidung_notiz=data.notiz if data else None,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return await baue_antwort(db, antrag=entschieden, entry=neuer_eintrag)


@router.post("/{antrag_id}/gegenvorschlag-ablehnen", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def gegenvorschlag_ablehnen(
    request: Request,
    antrag_id: uuid.UUID,
    data: KorrekturGegenvorschlagAblehnenRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Besitzer lehnt Gegenvorschlag ab -> Status 'abgelehnt', Original bleibt unberuehrt."""
    korrektur_repo = KorrekturRepo(db)
    antrag = await korrektur_repo.get(
        tenant_id=tenant_id, antrag_id=antrag_id, user_id=current_user.user_id
    )
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status != "gegenvorschlag":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Nur ein Antrag im Status 'gegenvorschlag' kann abgelehnt werden (Status: {antrag.status})",
        )

    jetzt = datetime.now(timezone.utc)
    try:
        abgelehnt = await korrektur_repo.set_status(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            status="abgelehnt",
            antwort=data.grund,
            entschieden_von=current_user.user_id,
            entschieden_am=jetzt,
            user_id=current_user.user_id,
        )
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="korrektur_gegenvorschlag_abgelehnt",
            entitaet_typ="korrektur_antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": "gegenvorschlag"},
            neuer_wert={"status": "abgelehnt", "antwort": data.grund},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="korrektur_antrag",
            entity_id=antrag_id,
            action="REJECT_COUNTER_PROPOSAL",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            reason=data.grund,
            before_dict={"status": "gegenvorschlag"},
            after_dict={"status": "abgelehnt", "antwort": data.grund},
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return await baue_antwort(db, antrag=abgelehnt, mit_arbzg=False)
