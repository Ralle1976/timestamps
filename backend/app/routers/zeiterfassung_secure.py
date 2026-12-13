"""
TimeStamps Backend - Zeiterfassung Router (SECURE IMPLEMENTATION)
Fully secured API endpoints with all security features implemented.

Persistenzpfad (Phase 1 Task): schreibt Zeiteinträge + AuditLog in
derselben Transaktion. Kein Zustandwechsel ohne Audit-Eintrag (GoBD).
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from app.core.limiter import limiter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from datetime import datetime, timezone
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.models.schemas import (
    ClockInRequest,
    ClockInResponse,
    ZeitHistoryRequest,
    ZeitEintragResponse,
    StornoResponse,
)
from app.schemas.zeiterfassung_ms3 import ZeitEintragDetailResponse
from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.core.abteilung_rbac import resolve_department_scope
from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.core.stempel_gate import require_stempel_berechtigung
from app.db.database import get_db
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.repositories.zeitbuchung_repo import ZeitbuchungRepo
from app.repositories.audit_repo import AuditRepo
from app.repositories.gps_consent_repo import GPSConsentRepo
from app.services.arbzg_service import ArbZGService, ArbZGViolation
from app.services.gps_service import GpsService, has_gps_input, resolve_gps_visibility
from app.services.ist_abgleich_tag import tageszeitraum
from app.services.tenant_rundung import lade_mandanten_rundung
from app.utils.rundung import rundung_service, RundungsTyp
from app.core.rate_limits import RATE_LIMITS
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/zeiterfassung", tags=["Zeiterfassung"])


async def _assert_tenant_reference(
    db: AsyncSession,
    model,
    referenz_id,
    tenant_id: uuid.UUID,
    feldname: str,
) -> None:
    """Lehnt Referenzen ab, die nicht zum eigenen Mandanten gehoeren."""
    if referenz_id is None:
        return
    vorhanden = (
        await db.execute(
            select(model.id).where(
                model.id == referenz_id,
                model.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if vorhanden is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{feldname} gehoert nicht zum eigenen Mandanten",
        )


async def _lade_mandanten_rundung(db: AsyncSession, tenant_id: uuid.UUID) -> RundungsTyp:
    """Kompatibilitaets-Wrapper: geteilte Funktion (tenant_rundung)."""
    return await lade_mandanten_rundung(db, tenant_id)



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
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Clock in/out for authenticated user.

    Schreibt Zeiteintrag + AuditLog atomar. Server-seitiger Timestamp
    (Client kann nicht manipulieren). Rundung wird als timestamp_gerundet
    mitgespeichert (Rohwert bleibt erhalten für Auditierbarkeit).

    Bei GPS-Erfassung wird die Einwilligung in derselben Transaktion in
    gps_consent protokolliert (DSGVO Art. 7 Abs. 1 Nachweisbarkeit) —
    inklusive Referenz auf den Stempel, der die Einwilligung auslöste.
    GPS ohne Consent wird bereits vom Request-Schema abgelehnt (422).
    """
    server_time = datetime.now(timezone.utc)

    def _to_utc(dt: datetime) -> datetime:
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

    occ_utc = _to_utc(data.occurred_at_utc) if data.occurred_at_utc is not None else server_time
    sent_utc = _to_utc(data.client_sent_at_utc) if data.client_sent_at_utc is not None else None
    drift_ref = sent_utc if sent_utc is not None else occ_utc
    client_drift_sec = int(round((drift_ref - server_time).total_seconds()))
    raw_tz = getattr(data, "event_timezone", None)
    if raw_tz is not None:
        cleaned_tz = raw_tz.strip()
        if not cleaned_tz:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="event_timezone darf nicht leer sein",
            )
        try:
            ZoneInfo(cleaned_tz)
        except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Ungueltige IANA-Zeitzone: {cleaned_tz}",
            ) from exc
        event_tz = cleaned_tz[:64]
    else:
        event_tz = "Europe/Berlin"

    logger.info(
        "clockin_request",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        typ=data.typ,
    )

    tenant_rounding = await _lade_mandanten_rundung(db, tenant_id)
    gerundete_zeit = rundung_service.runde_zeit(
        timestamp=server_time, rundung=tenant_rounding, richtung="mathematisch"
    )
    differenz_sekunden = (gerundete_zeit - server_time).total_seconds()

    zeiteintrag_repo = ZeiteintragRepo(db)
    audit_repo = AuditRepo(db)

    # Referenzen aus dem Request muessen zum eigenen Mandanten gehoeren;
    # sonst koennte ein Client fremde Auftrags-/Kolonnen-IDs an seinen
    # Stempel haengen (Cross-Tenant-Referenz).
    await _assert_tenant_reference(db, Auftrag, data.auftrag_id, tenant_id, "Auftrag")
    await _assert_tenant_reference(db, Kolonne, data.kolonne_id, tenant_id, "Kolonne")

    # === ArbZG-Compliance pre-check (BLOCK or WARN) ===
    arbzg = ArbZGService(db)
    try:
        compliance_warnings = await arbzg.validate_clock_in(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            clock_time=server_time,
            typ=data.typ,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
    except ArbZGViolation as e:
        await db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(e), "regel": e.regel},
        )

    try:
        gps_capture = (
            await GpsService(db).process_stamp_gps(
                tenant_id=tenant_id, auftrag_id=data.auftrag_id, data=data
            )
            if has_gps_input(data)
            else None
        )

        ze_kwargs = dict(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            typ=data.typ,
            timestamp=server_time,
            timestamp_gerundet=gerundete_zeit,
            notiz=data.notiz,
            auftrag_id=data.auftrag_id,
            kolonne_id=data.kolonne_id,
            gps_lat=gps_capture.gps_lat if gps_capture else None,
            gps_lng=gps_capture.gps_lng if gps_capture else None,
            gps_accuracy_m=gps_capture.gps_accuracy_m if gps_capture else None,
            gps_status=gps_capture.gps_status if gps_capture else None,
            gps_source_hint=gps_capture.gps_source_hint if gps_capture else None,
            gps_platform=gps_capture.gps_platform if gps_capture else None,
            gps_zone_status=gps_capture.gps_zone_status if gps_capture else None,
            distance_to_target_m=gps_capture.distance_to_target_m if gps_capture else None,
            matched_standort_id=gps_capture.matched_standort_id if gps_capture else None,
            device_info=request.headers.get("User-Agent"),
            is_manual=False,
            occurred_at_utc=occ_utc,
            server_received_at_utc=server_time,
            event_timezone=event_tz,
            client_clock_drift_sec=client_drift_sec,
        )
        if data.intern_notiz is not None:
            ze_kwargs["intern_notiz"] = data.intern_notiz
        if data.kunden_leistungsbeschreibung is not None:
            ze_kwargs["kunden_leistungsbeschreibung"] = data.kunden_leistungsbeschreibung
        entry = await zeiteintrag_repo.create(**ze_kwargs)

        # Bei Feierabend ("gehen") auch jede noch laufende Auftragsbuchung (Schicht B)
        # automatisch sauber mit demselben Server-Zeitstempel beenden, damit keine
        # Geister-Buchungen ueber den Feierabend hinaus weiterlaufen.
        if data.typ == "gehen":
            buchung_repo = ZeitbuchungRepo(db)
            offene_buchung = await buchung_repo.offene_buchung_sperrend(
                tenant_id=tenant_id, user_id=current_user.user_id
            )
            if offene_buchung is not None:
                await buchung_repo.beenden(
                    offene_buchung,
                    end_zeit=server_time,
                )
                await audit_repo.log(
                    tenant_id=tenant_id,
                    user_id=current_user.user_id,
                    aktion="zeitbuchung_auto_beenden_feierabend",
                    entitaet_typ="zeitbuchung",
                    entitaet_id=offene_buchung.id,
                    neuer_wert={
                        "end_zeit": server_time.isoformat(),
                        "grund": "Automatisch beendet durch Feierabend (Gehen)",
                    },
                    ip_adresse=request.client.host if request.client else None,
                    user_agent=request.headers.get("User-Agent"),
                )

        # GPS-Consent persistieren (Art. 7 Abs. 1 DSGVO): bei gespeicherten
        # Koordinaten mit consent=True, bei ausdruecklicher Ablehnung mit consent=False.
        if gps_capture and gps_capture.coords_stored and data.gps_zweck:
            await GPSConsentRepo(db).record_consent(
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                zweck=data.gps_zweck,
                given=True,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                zeiteintrag_id=entry.id,
            )
        elif (
            gps_capture
            and gps_capture.gps_status == "skipped_by_user"
            and data.gps_consent is False
            and data.gps_zweck
        ):
            await GPSConsentRepo(db).record_consent(
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                zweck=data.gps_zweck,
                given=False,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                zeiteintrag_id=entry.id,
            )

        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="clockin",
            entitaet_typ="zeiteintrag",
            entitaet_id=entry.id,
            neuer_wert={
                "typ": data.typ,
                "timestamp": server_time.isoformat(),
                "timestamp_gerundet": gerundete_zeit.isoformat(),
                "occurred_at_utc": occ_utc.isoformat(),
                "event_timezone": event_tz,
                "client_clock_drift_sec": client_drift_sec,
                "differenz_sekunden": differenz_sekunden,
                "notiz": data.notiz,
                "auftrag_id": str(data.auftrag_id) if data.auftrag_id else None,
                "kolonne_id": str(data.kolonne_id) if data.kolonne_id else None,
                "gps_status": gps_capture.gps_status if gps_capture else None,
                "gps_zone_status": gps_capture.gps_zone_status if gps_capture else None,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "clockin_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info(
        "audit_clockin",
        tenant_id=str(tenant_id),
        user_id=str(current_user.user_id),
        entry_id=str(entry.id),
        typ=data.typ,
        compliance_warnings=len(compliance_warnings),
    )

    return ClockInResponse(
        id=entry.id,
        typ=data.typ,
        timestamp=server_time,
        timestamp_gerundet=gerundete_zeit,
        notiz=data.notiz,
        differenz_sekunden=differenz_sekunden,
        auftrag_id=data.auftrag_id,
        kolonne_id=data.kolonne_id,
        occurred_at_utc=getattr(entry, "occurred_at_utc", occ_utc),
        server_received_at_utc=getattr(entry, "server_received_at_utc", server_time),
        event_timezone=getattr(entry, "event_timezone", event_tz) or event_tz,
        client_clock_drift_sec=getattr(entry, "client_clock_drift_sec", client_drift_sec),
        gps_status=getattr(entry, "gps_status", None),
        gps_zone_status=getattr(entry, "gps_zone_status", None),
        distance_to_target_m=(
            float(entry.distance_to_target_m)
            if getattr(entry, "distance_to_target_m", None) is not None
            else None
        ),
        gps_accuracy_m=(
            float(entry.gps_accuracy_m)
            if getattr(entry, "gps_accuracy_m", None) is not None
            else None
        ),
        gps_source_hint=getattr(entry, "gps_source_hint", None),
        gps_platform=getattr(entry, "gps_platform", None),
        matched_standort_id=getattr(entry, "matched_standort_id", None),
    )


# =============================================================================
# GET HISTORY ENDPOINT
# =============================================================================


@router.get("/history", response_model=List[ZeitEintragDetailResponse])
@limiter.limit(RATE_LIMITS["history"])
async def get_history(
    request: Request,
    query: ZeitHistoryRequest = Depends(),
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
                if gps_redacted or getattr(e, "gps_lng", None) is None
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
