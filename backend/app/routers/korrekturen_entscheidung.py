"""Nachkorrektur-Workflow (MS3): Sachbearbeiter-Inbox und Entscheidung.

Die Freigabe ist der einzige Schreibpfad auf den Original-Stempel — und sie
schreibt ihn NICHT um: sie erzeugt einen neuen Eintrag (herkunft='korrektur',
korrektur_von_id=Original) und storniert das Original (GoBD). Beides laeuft
in EINER Transaktion mit drei Audit-Eintraegen (Original-Storno, neuer
Eintrag, Antrag-Entscheidung). Ein halber Zustand ist damit unmoeglich.
"""
from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.audit_repo import AuditRepo
from app.repositories.korrektur_repo import KorrekturRepo
from app.schemas.korrektur import (
    KorrekturAblehnungRequest,
    KorrekturAntragListe,
    KorrekturAntragResponse,
    KorrekturEntscheidungRequest,
    KorrekturGegenvorschlagRequest,
    KorrekturRueckfrageRequest,
)
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.korrektur_service import (
    baue_antwort,
    ersetze_zeiteintrag_atomar,
    namen_zu_ids,
    validiere_gegenvorschlag_wert,
)
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/korrekturen", tags=["Korrekturen"])


def _entry_snapshot(entry: Zeiteintrag) -> dict:
    return {
        "typ": entry.typ,
        "timestamp": entry.timestamp.isoformat(),
        "timestamp_gerundet": (
            entry.timestamp_gerundet.isoformat() if entry.timestamp_gerundet else None
        ),
        "notiz": entry.notiz,
        "auftrag_id": str(entry.auftrag_id) if entry.auftrag_id else None,
        "kolonne_id": str(entry.kolonne_id) if entry.kolonne_id else None,
        "herkunft": getattr(entry, "herkunft", None),
    }


async def _lade_entry(
    db: AsyncSession, *, tenant_id: uuid.UUID, entry_id: uuid.UUID
) -> Zeiteintrag | None:
    return (
        await db.execute(
            select(Zeiteintrag).where(
                Zeiteintrag.id == entry_id,
                Zeiteintrag.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()


async def _lade_inbox_eintraege(
    db: AsyncSession, *, tenant_id: uuid.UUID, antraege: list[KorrekturAntrag]
) -> dict:
    ids = [a.zeiteintrag_id for a in antraege if a.zeiteintrag_id is not None]
    if not ids:
        return {}
    rows = (
        await db.execute(
            select(Zeiteintrag).where(
                Zeiteintrag.tenant_id == tenant_id,
                Zeiteintrag.id.in_(ids),
            )
        )
    ).scalars().all()
    return {str(e.id): e for e in rows}


# =============================================================================
# INBOX (SACHBEARBEITER)
# =============================================================================


@router.get("/inbox", response_model=KorrekturAntragListe)
@limiter.limit(RATE_LIMITS["admin"])
async def korrektur_inbox(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Offene Antraege und Rueckfragen mit Diff und ArbZG-Auswirkung.

    Die ArbZG-Bewertung ist Teil der Entscheidungsgrundlage und wird
    deshalb hier (nicht erst im Detail) berechnet.
    """
    repo = KorrekturRepo(db)
    antraege = await repo.list_inbox(tenant_id=tenant_id, limit=limit)
    entries = await _lade_inbox_eintraege(
        db, tenant_id=tenant_id, antraege=antraege
    )
    namen = await namen_zu_ids(
        db,
        tenant_id=tenant_id,
        ids=[a.user_id for a in antraege]
        + [a.entschieden_von for a in antraege]
        + [getattr(a, "gegenvorschlag_von", None) for a in antraege],
    )
    items = [
        await baue_antwort(
            db,
            antrag=a,
            entry=entries.get(str(a.zeiteintrag_id)) if a.zeiteintrag_id else None,
            namen=namen,
        )
        for a in antraege
    ]
    return KorrekturAntragListe(
        items=items,
        gesamt=len(items),
        offen=sum(1 for a in antraege if a.status == "offen"),
        rueckfrage=sum(1 for a in antraege if a.status == "rueckfrage"),
    )


@router.get("/inbox/zaehler")
@limiter.limit(RATE_LIMITS["admin"])
async def korrektur_inbox_zaehler(
    request: Request,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Badge-Zahlen fuer die Navigation (offen / Rueckfrage)."""
    zaehler = await KorrekturRepo(db).zaehle_status(tenant_id=tenant_id)
    return {
        "offen": zaehler.get("offen", 0),
        "rueckfrage": zaehler.get("rueckfrage", 0),
        "gesamt_offen": zaehler.get("offen", 0) + zaehler.get("rueckfrage", 0),
    }


# =============================================================================
# FREIGEBEN (ATOMAR: NEUER EINTRAG + STORNO ORIGINAL + AUDIT)
# =============================================================================


@router.post("/{antrag_id}/freigeben", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def freigeben(
    request: Request,
    antrag_id: uuid.UUID,
    data: KorrekturEntscheidungRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Korrektur freigeben: neuer Eintrag + Storno des Originals, atomar."""
    antrag = await KorrekturRepo(db).get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status != "offen":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Nur offene Antraege koennen freigegeben werden (Status: {antrag.status})",
        )

    try:
        entschieden, neuer_eintrag = await ersetze_zeiteintrag_atomar(
            db,
            antrag=antrag,
            tenant_id=tenant_id,
            actor_user=current_user,
            quelle="neu_wert",
            entscheidung_notiz=data.notiz,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("korrektur_freigabe_failed", tenant_id=str(tenant_id), antrag_id=str(antrag_id))
        raise

    logger.info(
        "korrektur_freigegeben",
        tenant_id=str(tenant_id),
        antrag_id=str(antrag_id),
        neuer_eintrag_id=str(neuer_eintrag.id),
    )
    return await baue_antwort(db, antrag=entschieden, entry=neuer_eintrag)


@router.post("/{antrag_id}/gegenvorschlag", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def gegenvorschlag_erstellen(
    request: Request,
    antrag_id: uuid.UUID,
    data: KorrekturGegenvorschlagRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Admin macht Gegenvorschlag ohne stilles Ueberschreiben des Stempels/Antrags."""
    antrag = await KorrekturRepo(db).get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status not in ("offen", "rueckfrage"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Gegenvorschlag nur aus 'offen' oder 'rueckfrage' moeglich (Status: {antrag.status})",
        )

    gv_wert = validiere_gegenvorschlag_wert(antrag.feld, data.vorgeschlagener_wert)
    jetzt = datetime.now(timezone.utc)
    alt_status = antrag.status

    try:
        antrag.status = "gegenvorschlag"
        antrag.gegenvorschlag_wert = gv_wert
        antrag.gegenvorschlag_grund = data.grund
        antrag.gegenvorschlag_von = current_user.user_id
        antrag.gegenvorschlag_am = jetzt
        antrag.updated_at = datetime.now(timezone.utc)
        await db.flush()

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="korrektur_gegenvorschlag",
            entitaet_typ="korrektur_antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": alt_status},
            neuer_wert={
                "status": "gegenvorschlag",
                "gegenvorschlag_wert": gv_wert,
                "gegenvorschlag_grund": data.grund,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="korrektur_antrag",
            entity_id=antrag_id,
            action="COUNTER_PROPOSAL",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            reason=data.grund,
            before_dict={"status": alt_status, "neu_wert": antrag.neu_wert},
            after_dict={"status": "gegenvorschlag", "gegenvorschlag_wert": gv_wert},
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return await baue_antwort(db, antrag=antrag)


# =============================================================================
# ABLEHNEN / RUECKFRAGE
# =============================================================================


@router.post("/{antrag_id}/ablehnen", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def ablehnen(
    request: Request,
    antrag_id: uuid.UUID,
    data: KorrekturAblehnungRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Antrag ablehnen — Begruendung ist Pflicht, der Mitarbeiter liest sie."""
    korrektur_repo = KorrekturRepo(db)
    audit_repo = AuditRepo(db)

    antrag = await korrektur_repo.get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status not in ("offen", "rueckfrage"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Der Antrag ist bereits entschieden (Status: {antrag.status})",
        )

    try:
        entschieden = await korrektur_repo.set_status(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            status="abgelehnt",
            entschieden_von=current_user.user_id,
            entschieden_am=datetime.now(timezone.utc),
            entscheidung_notiz=data.begruendung,
        )
        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="korrektur_entschieden",
            entitaet_typ="korrektur_antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": antrag.status},
            neuer_wert={
                "status": "abgelehnt",
                "begruendung": data.begruendung,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return await baue_antwort(db, antrag=entschieden, mit_arbzg=False)


@router.post("/{antrag_id}/rueckfrage", response_model=KorrekturAntragResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def rueckfrage(
    request: Request,
    antrag_id: uuid.UUID,
    data: KorrekturRueckfrageRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Rueckfrage an den Mitarbeiter: der Antrag bleibt in der Inbox."""
    korrektur_repo = KorrekturRepo(db)
    audit_repo = AuditRepo(db)

    antrag = await korrektur_repo.get(tenant_id=tenant_id, antrag_id=antrag_id)
    if antrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Korrekturantrag nicht gefunden")
    if antrag.status != "offen":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Nur ein offener Antrag kann in Rueckfrage gehen (Status: {antrag.status})",
        )

    try:
        gefragt = await korrektur_repo.set_status(
            tenant_id=tenant_id,
            antrag_id=antrag_id,
            status="rueckfrage",
            entschieden_von=current_user.user_id,
            rueckfrage=data.frage,
        )
        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="korrektur_rueckfrage",
            entitaet_typ="korrektur_antrag",
            entitaet_id=antrag_id,
            alt_wert={"status": "offen"},
            neuer_wert={"status": "rueckfrage", "frage": data.frage},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return await baue_antwort(db, antrag=gefragt, mit_arbzg=False)
