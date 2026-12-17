"""
TimeStamps Backend - Clockin-Persistenzdienst

Aus zeiterfassung_secure extrahiert (Wave 6): Der Router haelt nur das
HTTP-Wiring, hier liegt der komplette Stempel-Ablauf —

1. Zeitnormalisierung: occurred_at_utc / client_sent_at_utc nach UTC,
   Clock-Drift-Berechnung, IANA-Validierung von event_timezone.
2. Clock-Drift-Gate: ueberschreitet die Geraeteuhr die Hard-Block-Schwelle
   des Mandanten, wird der Blockvorfall ALS EINZIGES in der Transaktion
   audit-fest gehalten (GoBD: kein Stempel ohne dokumentierten Block) und
   mit 422 abgelehnt.
3. ArbZG-Gate: validate_clock_in in der konfigurierten Auswertungszeitzone
   (Auftrag > Mandant > Europe/Berlin, siehe arbzg_kontext).
4. Atomarer Schreibpfad: Zeiteintrag + evtl. Feierabend-Buchungsabschluss
   + GPS-Consent + Audit in EINER Transaktion; Drift-Warnung als zusaetzlicher
   Audit-Eintrag in derselben Transaktion und als Response-Feld.

Wirft wie der bisherige Router-Pfad HTTPException(422) — dieser Dienst ist
der HTTP-geformte Stempel-Fluss, keine generische Bibliothek.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import structlog
from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.schemas import ClockInRequest, ClockInResponse
from app.repositories.audit_repo import AuditRepo
from app.repositories.gps_consent_repo import GPSConsentRepo
from app.repositories.zeitbuchung_repo import ZeitbuchungRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.services.arbzg_kontext import (
    ClockDriftPolicy,
    bewerte_clock_drift,
    drift_warnung_text,
    lade_arbzg_zeitzone,
    lade_clock_drift_policy,
)
from app.services.arbzg_service import ArbZGService, ArbZGViolation
from app.services.gps_service import GpsService, has_gps_input
from app.services.tenant_rundung import lade_mandanten_rundung
from app.utils.rundung import rundung_service
from app.utils.schichtpaarung import LOKALE_ZEITZONE
from app.utils.zeitfenster import lokale_mitternacht

logger = structlog.get_logger()

DEFAULT_EVENT_TIMEZONE = "Europe/Berlin"


@dataclass(frozen=True)
class ClockinZeiten:
    """Normalisierte Ereignis-Zeiten eines Stempels (alles UTC ausser event_tz)."""

    occ_utc: datetime
    sent_utc: Optional[datetime]
    client_drift_sec: int
    event_tz: str


def _zu_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def normalisiere_ereigniszeiten(
    data: ClockInRequest, server_time: datetime
) -> ClockinZeiten:
    """
    UTC-Normalisierung + Clock-Drift + event_timezone-Validierung.

    Server-seitiger Timestamp bleibt massgeblich; occurred_at_utc (Offline-
    Replay) und client_sent_at_utc (Drift-Telemetrie) werden nur protokolliert.
    """
    occ_utc = _zu_utc(data.occurred_at_utc) if data.occurred_at_utc is not None else server_time
    sent_utc = _zu_utc(data.client_sent_at_utc) if data.client_sent_at_utc is not None else None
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
        event_tz = DEFAULT_EVENT_TIMEZONE

    return ClockinZeiten(
        occ_utc=occ_utc,
        sent_utc=sent_utc,
        client_drift_sec=client_drift_sec,
        event_tz=event_tz,
    )


async def _assert_tenant_reference(
    db: AsyncSession,
    model,
    referenz_id,
    tenant_id: UUID,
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


async def gate_clock_drift(
    db: AsyncSession,
    *,
    request: Request,
    data: ClockInRequest,
    tenant_id: UUID,
    user_id: UUID,
    zeiten: ClockinZeiten,
) -> ClockDriftPolicy:
    """
    Wave 6: Clock-Drift-Policy des Mandanten laden und anwenden.

    Hard-Block: Nur der Audit-Eintrag landet in der Transaktion — Atomarität
    heißt hier, der Block geht nie ohne GoBD-Eintrag durch (und umgekehrt).
    """
    policy = await lade_clock_drift_policy(db, tenant_id)
    if bewerte_clock_drift(policy, zeiten.client_drift_sec) != "block":
        return policy

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=user_id,
        aktion="clock_drift_block",
        entitaet_typ="zeiteintrag",
        entitaet_id=user_id,
        neuer_wert={
            "typ": data.typ,
            "client_clock_drift_sec": zeiten.client_drift_sec,
            "warn_sec": policy.warn_sec,
            "block_sec": policy.block_sec,
            "client_sent_at_utc": zeiten.sent_utc.isoformat() if zeiten.sent_utc else None,
            "occurred_at_utc": zeiten.occ_utc.isoformat(),
            "event_timezone": zeiten.event_tz,
            "grund": "Abweichung zwischen Geräteuhr und Serverzeit ueber Hard-Block-Schwelle",
        },
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    logger.info(
        "clock_drift_block",
        tenant_id=str(tenant_id),
        user_id=str(user_id),
        drift_sec=zeiten.client_drift_sec,
        block_sec=policy.block_sec,
    )
    raise HTTPException(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail={
            "message": (
                f"Uhrzeit-Abweichung von {abs(zeiten.client_drift_sec)} Sekunden: "
                f"Stempel blockiert (Toleranz {policy.block_sec // 60} min). "
                "Bitte Geräteuhr synchronisieren und erneut stempeln."
            ),
            "regel": "Clock_Drift_Block",
        },
    )


_ERLAUBTE_FOLGETYPEN = {
    None: frozenset({"kommen", "dienstgang"}),
    "gehen": frozenset({"kommen", "dienstgang"}),
    "kommen": frozenset({"pause_start", "dienstgang", "gehen"}),
    "pause_ende": frozenset({"pause_start", "dienstgang", "gehen"}),
    "dienstgang": frozenset({"pause_start", "dienstgang", "gehen"}),
    "pause_start": frozenset({"pause_ende", "gehen"}),
}

_STEMPELFOLGE_FEHLER = {
    "kommen": (
        "Sie befinden sich in einer Pause — bitte zuerst die Pause beenden.",
        "Bereits eingestempelt — bitte zuerst Pause starten oder ausstempeln.",
        "Stempelfolge_Bereits_Eingestempelt",
    ),
    "pause_start": (
        "Pause läuft bereits.",
        "Pause kann nur während einer aktiven Arbeitszeit gestartet werden.",
        "Stempelfolge_Pause_Nicht_Moeglich",
    ),
    "pause_ende": (
        "Keine aktive Pause zum Beenden.",
        "Keine aktive Pause zum Beenden.",
        "Stempelfolge_Keine_Aktive_Pause",
    ),
    "dienstgang": (
        "Sie befinden sich in einer Pause — bitte zuerst die Pause beenden.",
        "Dienstgang während aktiver Pause nicht möglich.",
        "Stempelfolge_Pause_Aktiv",
    ),
    "gehen": (
        "Bereits ausgestempelt bzw. noch nicht eingestempelt.",
        "Bereits ausgestempelt bzw. noch nicht eingestempelt.",
        "Stempelfolge_Bereits_Ausgestempelt",
    ),
}


def stempelfolge_beginn(heute: date) -> datetime:
    """
    Ab hier zaehlen Stempelfolge-Gate, Kolonnen-Stempeln und eigener
    Stempel-Status: gestern 00:00 Ortszeit.

    Ein Stempel davor, der nie geschlossen wurde (vergessenes Ausstempeln), ist
    ein Korrekturfall und kein laufender Zustand - er sperrt den heutigen
    Arbeitsbeginn nicht (#92). Gestern gehoert dazu, damit Nachtschichten ueber
    Mitternacht ihre Folge behalten.
    """
    return lokale_mitternacht(heute - timedelta(days=1))


async def letzter_stempel_im_fenster(
    repo: ZeiteintragRepo,
    *,
    heute: date,
    tenant_id: UUID,
    user_id: UUID,
) -> Optional[object]:
    """Der juengste Stempel seit stempelfolge_beginn - die eine Datenbasis, aus
    Gate und Stempel-Status denselben Folgezustand lesen."""
    recent = await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=user_id,
        von_datum=stempelfolge_beginn(heute),
        limit=1,
    )
    return recent[0] if recent else None


async def gate_stempelfolge(
    db: AsyncSession,
    *,
    heute: date,
    tenant_id: UUID,
    user_id: UUID,
    typ: str,
) -> None:
    """Prueft zulaessige Zustandsuebergaenge anhand des letzten Stempels seit
    gestern (#90, #92). heute kommt vom server_time des Requests - dieselbe Uhr,
    mit der der Stempel gespeichert wird."""
    repo = ZeiteintragRepo(db)
    if not callable(getattr(repo, "list_for_user", None)):
        return
    last_entry = await letzter_stempel_im_fenster(
        repo,
        heute=heute,
        tenant_id=tenant_id,
        user_id=user_id,
    )
    last_typ = getattr(last_entry, "typ", None) if last_entry is not None else None
    if not isinstance(last_typ, str):
        last_typ = None
    allowed = _ERLAUBTE_FOLGETYPEN.get(last_typ)
    if allowed is None or typ in allowed:
        return
    pause_msg, other_msg, regel = _STEMPELFOLGE_FEHLER.get(
        typ,
        ("Ungültiger Stempelübergang.", "Ungültiger Stempelübergang.", "Stempelfolge_Ungueltig"),
    )
    msg = pause_msg if last_typ == "pause_start" else other_msg
    logger.warning(
        "clockin_sequence_rejected",
        tenant_id=str(tenant_id),
        user_id=str(user_id),
        last_typ=last_typ,
        requested_typ=typ,
    )
    raise HTTPException(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail={"message": msg, "regel": regel},
    )


async def gate_arbzg(
    db: AsyncSession,
    *,
    request: Request,
    data: ClockInRequest,
    tenant_id: UUID,
    user_id: UUID,
    server_time: datetime,
) -> List[str]:
    """
    ArbZG-Compliance pre-check (BLOCK or WARN) in der Auswertungszeitzone
    des Mandanten/Auftrags. Violation -> rollback + 422 mit Regel-Namen.
    """
    arbzg_tz_name = await lade_arbzg_zeitzone(db, tenant_id, auftrag_id=data.auftrag_id)
    try:
        return await ArbZGService(db).validate_clock_in(
            tenant_id=tenant_id,
            user_id=user_id,
            clock_time=server_time,
            typ=data.typ,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
            zeitzone=arbzg_tz_name,
        )
    except ArbZGViolation as e:
        await db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(e), "regel": e.regel},
        )


async def persistiere_stempel(
    db: AsyncSession,
    *,
    request: Request,
    data: ClockInRequest,
    tenant_id: UUID,
    user_id: UUID,
    server_time: datetime,
    zeiten: ClockinZeiten,
    gerundete_zeit: datetime,
    differenz_sekunden: float,
    drift_policy: ClockDriftPolicy,
    compliance_warnings: List[str],
) -> ClockInResponse:
    """
    Atomarer Schreibpfad: Zeiteintrag, Feierabend-Buchungsabschluss,
    GPS-Consent, Drift-Warn-Audit und Clockin-Audit in EINER Transaktion.
    """
    zeiteintrag_repo = ZeiteintragRepo(db)
    audit_repo = AuditRepo(db)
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
            user_id=user_id,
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
            occurred_at_utc=zeiten.occ_utc,
            server_received_at_utc=server_time,
            event_timezone=zeiten.event_tz,
            client_clock_drift_sec=zeiten.client_drift_sec,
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
                tenant_id=tenant_id, user_id=user_id
            )
            if offene_buchung is not None:
                await buchung_repo.beenden(
                    offene_buchung,
                    end_zeit=server_time,
                )
                await audit_repo.log(
                    tenant_id=tenant_id,
                    user_id=user_id,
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
                user_id=user_id,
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
                user_id=user_id,
                zweck=data.gps_zweck,
                given=False,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                zeiteintrag_id=entry.id,
            )

        # Wave 6: Drift-WARN-Stufe — Audit in derselben Transaktion wie der
        # Stempel (GoBD), plus nutzerlesbarer Hinweis im Response.
        drift_warnung = None
        if bewerte_clock_drift(drift_policy, zeiten.client_drift_sec) == "warn":
            drift_warnung = drift_warnung_text(zeiten.client_drift_sec, drift_policy)
            await audit_repo.log(
                tenant_id=tenant_id,
                user_id=user_id,
                aktion="clock_drift_warnung",
                entitaet_typ="zeiteintrag",
                entitaet_id=user_id,
                neuer_wert={
                    "typ": data.typ,
                    "client_clock_drift_sec": zeiten.client_drift_sec,
                    "warn_sec": drift_policy.warn_sec,
                    "block_sec": drift_policy.block_sec,
                    "warnung": drift_warnung,
                    "client_sent_at_utc": zeiten.sent_utc.isoformat() if zeiten.sent_utc else None,
                    "occurred_at_utc": zeiten.occ_utc.isoformat(),
                    "event_timezone": zeiten.event_tz,
                },
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
            )

        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="clockin",
            entitaet_typ="zeiteintrag",
            entitaet_id=entry.id,
            neuer_wert={
                "typ": data.typ,
                "timestamp": server_time.isoformat(),
                "timestamp_gerundet": gerundete_zeit.isoformat(),
                "occurred_at_utc": zeiten.occ_utc.isoformat(),
                "event_timezone": zeiten.event_tz,
                "client_clock_drift_sec": zeiten.client_drift_sec,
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
            user_id=str(user_id),
        )
        raise

    logger.info(
        "audit_clockin",
        tenant_id=str(tenant_id),
        user_id=str(user_id),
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
        occurred_at_utc=getattr(entry, "occurred_at_utc", zeiten.occ_utc),
        server_received_at_utc=getattr(entry, "server_received_at_utc", server_time),
        event_timezone=getattr(entry, "event_timezone", zeiten.event_tz) or zeiten.event_tz,
        client_clock_drift_sec=getattr(entry, "client_clock_drift_sec", zeiten.client_drift_sec),
        clock_drift_warnung=drift_warnung,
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


async def fuehre_clockin_aus(
    db: AsyncSession,
    request: Request,
    data: ClockInRequest,
    *,
    tenant_id: UUID,
    user_id: UUID,
    server_time: datetime,
) -> ClockInResponse:
    """
    Kompletter Stempel-Ablauf; der massgebliche server_time wird an der
    HTTP-Grenze (Router) gezogen und hier nur verarbeitet.
    """
    logger.info(
        "clockin_request",
        user_id=str(user_id),
        tenant_id=str(tenant_id),
        typ=data.typ,
    )
    zeiten = normalisiere_ereigniszeiten(data, server_time)

    tenant_rounding = await lade_mandanten_rundung(db, tenant_id)
    gerundete_zeit = rundung_service.runde_zeit(
        timestamp=server_time, rundung=tenant_rounding, richtung="mathematisch"
    )
    differenz_sekunden = (gerundete_zeit - server_time).total_seconds()

    # Referenzen aus dem Request muessen zum eigenen Mandanten gehoeren;
    # sonst koennte ein Client fremde Auftrags-/Kolonnen-IDs an seinen
    # Stempel haengen (Cross-Tenant-Referenz).
    await _assert_tenant_reference(db, Auftrag, data.auftrag_id, tenant_id, "Auftrag")
    await _assert_tenant_reference(db, Kolonne, data.kolonne_id, tenant_id, "Kolonne")

    drift_policy = await gate_clock_drift(
        db, request=request, data=data, tenant_id=tenant_id, user_id=user_id, zeiten=zeiten
    )
    await gate_stempelfolge(
        db,
        heute=server_time.astimezone(LOKALE_ZEITZONE).date(),
        tenant_id=tenant_id,
        user_id=user_id,
        typ=data.typ,
    )
    compliance_warnings = await gate_arbzg(
        db, request=request, data=data, tenant_id=tenant_id, user_id=user_id,
        server_time=server_time,
    )

    return await persistiere_stempel(
        db,
        request=request,
        data=data,
        tenant_id=tenant_id,
        user_id=user_id,
        server_time=server_time,
        zeiten=zeiten,
        gerundete_zeit=gerundete_zeit,
        differenz_sekunden=differenz_sekunden,
        drift_policy=drift_policy,
        compliance_warnings=compliance_warnings,
    )
