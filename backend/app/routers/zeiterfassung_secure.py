"""
TimeStamps Backend - Zeiterfassung Router (SECURE IMPLEMENTATION)
Fully secured API endpoints with all security features implemented.

Persistenzpfad: Der clockin-Fluss (Zeitnormalisierung, Clock-Drift-Gate,
ArbZG-Gate, atomarer Schreibpfad) lebt in clockin_service (Wave-6-Extraktion);
dieser Router haelt nur HTTP-Wiring dafuer. History/Update/Storno bleiben
hier. Kein Zustandwechsel ohne Audit-Eintrag (GoBD).
"""
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from pydantic import BaseModel
from sqlalchemy import select
from app.core.limiter import limiter
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated, List, Optional
from datetime import datetime, timezone
import uuid

from app.models.schemas import (
    ClockInRequest,
    ClockInResponse,
    ZeitHistoryRequest,
    ZeitEintragResponse,
    StornoResponse,
)
from app.schemas.zeiterfassung_ms3 import ZeitEintragDetailResponse
from app.core.abteilung_rbac import resolve_department_scope
from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.core.stempel_gate import require_stempel_berechtigung, require_stempeluhr_modul
from app.db.database import get_db
from app.models.tenant import TenantSettings
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.repositories.audit_repo import AuditRepo
from app.services.arbzg_kontext import DEFAULT_ARBZG_ZEITZONE
from app.services.clockin_service import fuehre_clockin_aus
from app.services.gps_service import GpsService, resolve_gps_visibility
from app.services.ist_abgleich_tag import tageszeitraum
from app.services.zeitserver_service import (
    DEFAULT_ZEITQUELLE_MODUS,
    baue_serverzeit_payload,
)
from app.core.rate_limits import RATE_LIMITS
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/zeiterfassung", tags=["Zeiterfassung"])


class ServerZeitResponse(BaseModel):
    """Autoritative Serverzeit inkl. lokaler Zeitzone, Wochentag und DST (MEZ/MESZ)."""

    server_utc: datetime
    zeitzone: str
    lokale_zeit: datetime
    wochentag: str
    sommerzeit: bool
    zeitzonen_kuerzel: str
    jahreszeit_label: str
    utc_offset_minuten: int
    zeitquelle_modus: str
    zeitserver: str
    abgleich_ok: Optional[bool] = None
    abgleich_quelle: Optional[str] = None
    abgleich_drift_ms: Optional[int] = None
    abgleich_fehler: Optional[str] = None


@router.get("/server-zeit", response_model=ServerZeitResponse)
@limiter.limit(RATE_LIMITS["history"])
async def server_zeit_abrufen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liefert aktuelle Serverzeit, Wochentag, Sommer-/Winterzeit und Zeitquelle."""
    zeitzone = DEFAULT_ARBZG_ZEITZONE
    zeitquelle_modus = DEFAULT_ZEITQUELLE_MODUS
    zeitserver_hosts: Optional[str] = None

    if db is not None:
        erg = await db.execute(
            select(
                TenantSettings.arbzg_zeitzone,
                TenantSettings.zeitquelle_modus,
                TenantSettings.zeitserver_hosts,
            ).where(TenantSettings.tenant_id == tenant_id)
        )
        row = erg.first()
        if isinstance(row, tuple) or (row is not None and hasattr(row, "__getitem__")):
            try:
                if isinstance(row[0], str) and row[0].strip():
                    zeitzone = row[0].strip()
                if isinstance(row[1], str) and row[1].strip():
                    zeitquelle_modus = row[1].strip()
                if isinstance(row[2], str) and row[2].strip():
                    zeitserver_hosts = row[2].strip()
            except (IndexError, TypeError):
                pass

    payload = await asyncio.to_thread(
        baue_serverzeit_payload,
        zeitzone=zeitzone,
        zeitquelle_modus=zeitquelle_modus,
        zeitserver_hosts=zeitserver_hosts,
    )
    return ServerZeitResponse(**payload)


# =============================================================================
# CLOCK IN/OUT ENDPOINT
# =============================================================================


@router.post("/clockin", response_model=ClockInResponse)
@limiter.limit(RATE_LIMITS["clockin"])
async def clock_in(
    request: Request,
    data: ClockInRequest,
    current_user: TokenPayload = Depends(get_current_user),
    _stempel_gate: None = Depends(require_stempel_berechtigung),
    _stempeluhr_modul: None = Depends(require_stempeluhr_modul),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Clock in/out for authenticated user.

    Der massgebliche Server-Timestamp wird an der HTTP-Grenze gezogen
    (Client kann ihn nicht manipulieren); Zeitnormalisierung, Clock-Drift-
    Gate, ArbZG-Gate und der atomare Schreibpfad liegen in clockin_service.
    """
    server_time = datetime.now(timezone.utc)
    return await fuehre_clockin_aus(
        db,
        request,
        data,
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        server_time=server_time,
    )


# =============================================================================
# GET HISTORY ENDPOINT
# =============================================================================


@router.get("/history", response_model=List[ZeitEintragDetailResponse])
@limiter.limit(RATE_LIMITS["history"])
async def get_history(
    request: Request,
    # Query() makes FastAPI answer the validator of the window with a 422; behind
    # Depends() it ran when the model was instantiated and escaped as a 500 (#314)
    query: Annotated[ZeitHistoryRequest, Query()],
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Get time entry history for authenticated user.

    Multi-Tenancy: Repo erzwingt tenant_id-Filterung aus dem JWT. User
    sieht nur eigene Einträge. Paginiert gegen Daten-Dumps.
    """
    logger.info(
        "history_request",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        von_datum=query.von_datum,
        bis_datum=query.bis_datum,
    )

    zeiteintrag_repo = ZeiteintragRepo(db)
    von, bis = tageszeitraum(query.von_datum, query.bis_datum)
    entries = await zeiteintrag_repo.list_for_user(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        von_datum=von,
        bis_datum=bis,
        typ=query.typ,
        limit=query.limit,
        offset=query.offset,
    )

    gps_redacted = False
    if (
        entries
        and db is not None
        and getattr(current_user, "mitarbeiter", None) is not None
        and any(
            getattr(e, "gps_lat", None) is not None or getattr(e, "gps_lng", None) is not None
            for e in entries
        )
    ):
        scope = await resolve_department_scope(db, current_user)
        settings_row = await GpsService(db).load_tenant_settings(tenant_id)
        gps_redacted = not resolve_gps_visibility(
            settings_row, scope, target_user_id=current_user.user_id
        )

    return [
        ZeitEintragDetailResponse(
            id=e.id,
            user_id=e.user_id,
            typ=e.typ,
            timestamp=e.timestamp,
            timestamp_gerundet=e.timestamp_gerundet or e.timestamp,
            notiz=e.notiz,
            intern_notiz=getattr(e, "intern_notiz", None),
            kunden_leistungsbeschreibung=getattr(e, "kunden_leistungsbeschreibung", None),
            auftrag_id=e.auftrag_id,
            kolonne_id=e.kolonne_id,
            is_manual=e.is_manual,
            created_at=e.created_at,
            herkunft=getattr(e, "herkunft", None),
            geklont_von_zeiteintrag_id=getattr(e, "geklont_von_zeiteintrag_id", None),
            korrektur_von_id=getattr(e, "korrektur_von_id", None),
            erstellt_von_user_id=getattr(e, "erstellt_von_user_id", None),
            occurred_at_utc=getattr(e, "occurred_at_utc", None),
            server_received_at_utc=getattr(e, "server_received_at_utc", None),
            event_timezone=getattr(e, "event_timezone", None),
            client_clock_drift_sec=getattr(e, "client_clock_drift_sec", None),
            gps_lat=(
                None
                if gps_redacted or getattr(e, "gps_lat", None) is None
                else float(e.gps_lat)
            ),
            gps_lng=(
                None
                if gps_redacted or getattr(e, "gps_lat", None) is None
                else float(e.gps_lng)
            ),
            gps_accuracy_m=(
                None
                if gps_redacted or getattr(e, "gps_accuracy_m", None) is None
                else float(e.gps_accuracy_m)
            ),
            gps_status=getattr(e, "gps_status", None),
            gps_source_hint=getattr(e, "gps_source_hint", None),
            gps_platform=getattr(e, "gps_platform", None),
            gps_zone_status=getattr(e, "gps_zone_status", None),
            distance_to_target_m=(
                None
                if gps_redacted or getattr(e, "distance_to_target_m", None) is None
                else float(e.distance_to_target_m)
            ),
            matched_standort_id=(
                None if gps_redacted else getattr(e, "matched_standort_id", None)
            ),
            gps_redacted=gps_redacted,
        )
        for e in entries
    ]


# =============================================================================
# UPDATE TIME ENTRY (WITH RESTRICTIONS)
# =============================================================================


@router.patch("/entries/{entry_id}", response_model=ZeitEintragResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_entry(
    request: Request,
    entry_id: uuid.UUID,
    notiz: str,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Update time entry (restricted to notiz only).

    - Nur notiz (nie timestamp!) änderbar
    - Nur eigene Einträge
    - Audit mit alt_wert + neuer_wert (GoBD-Vollständigkeit)
    """
    zeiteintrag_repo = ZeiteintragRepo(db)
    audit_repo = AuditRepo(db)

    entry = await zeiteintrag_repo.get(
        tenant_id=tenant_id,
        entry_id=entry_id,
        user_id=current_user.user_id,
    )
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found")
    if entry.is_storniert:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Entry is storniert (GoBD) and cannot be edited",
        )

    alt_wert = {"notiz": entry.notiz}
    updated = await zeiteintrag_repo.update_notiz(
        tenant_id=tenant_id,
        entry_id=entry_id,
        user_id=current_user.user_id,
        neue_notiz=notiz,
    )

    await audit_repo.log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="edit",
        entitaet_typ="zeiteintrag",
        entitaet_id=entry_id,
        alt_wert=alt_wert,
        neuer_wert={"notiz": notiz},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )

    await db.commit()

    return ZeitEintragResponse(
        id=updated.id,
        user_id=updated.user_id,
        typ=updated.typ,
        timestamp=updated.timestamp,
        timestamp_gerundet=updated.timestamp_gerundet or updated.timestamp,
        notiz=updated.notiz,
        auftrag_id=updated.auftrag_id,
        kolonne_id=updated.kolonne_id,
        is_manual=updated.is_manual,
        created_at=updated.created_at,
        occurred_at_utc=getattr(updated, "occurred_at_utc", None),
        server_received_at_utc=getattr(updated, "server_received_at_utc", None),
        event_timezone=getattr(updated, "event_timezone", None),
        client_clock_drift_sec=getattr(updated, "client_clock_drift_sec", None),
    )


# =============================================================================
# STORNO TIME ENTRY (GoBD: DELETE WIRD ZUM STORNO)
# =============================================================================


@router.delete("/entries/{entry_id}", response_model=StornoResponse)
@limiter.limit(RATE_LIMITS["delete"])
async def delete_entry(
    request: Request,
    entry_id: uuid.UUID,
    grund: str = Query(..., min_length=5, description="Storno-Begruendung (Pflicht, min. 5 Zeichen, GoBD)"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Storniert einen Zeiteintrag statt ihn physisch zu loeschen (GoBD)."""
    zeiteintrag_repo = ZeiteintragRepo(db)
    audit_repo = AuditRepo(db)
    entry = await zeiteintrag_repo.get(tenant_id=tenant_id, entry_id=entry_id, user_id=current_user.user_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found")
    if entry.is_storniert:
        raise HTTPException(status.HTTP_409_CONFLICT, "Entry is already storniert (GoBD)")

    storno_zeitpunkt = datetime.now(timezone.utc)
    alt_wert_snapshot = {
        "typ": entry.typ,
        "timestamp": entry.timestamp.isoformat(),
        "timestamp_gerundet": entry.timestamp_gerundet.isoformat() if entry.timestamp_gerundet else None,
        "notiz": entry.notiz,
        "auftrag_id": str(entry.auftrag_id) if entry.auftrag_id else None,
        "kolonne_id": str(entry.kolonne_id) if entry.kolonne_id else None,
        "is_storniert": False,
    }
    storniert = await zeiteintrag_repo.storno(
        tenant_id=tenant_id, entry_id=entry_id, user_id=current_user.user_id,
        storniert_von=current_user.user_id, storno_grund=grund, storniert_am=storno_zeitpunkt,
    )
    if storniert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found")
    await audit_repo.log(
        tenant_id=tenant_id, user_id=current_user.user_id, aktion="storno",
        entitaet_typ="zeiteintrag", entitaet_id=entry_id, alt_wert=alt_wert_snapshot,
        neuer_wert={"is_storniert": True, "storniert_am": storno_zeitpunkt.isoformat(), "storniert_von": str(current_user.user_id), "storno_grund": grund},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("storno_persist_failed", tenant_id=str(tenant_id), user_id=str(current_user.user_id), entry_id=str(entry_id))
        raise
    return StornoResponse(id=entry_id, storniert=True, grund=grund, storniert_am=storno_zeitpunkt)
