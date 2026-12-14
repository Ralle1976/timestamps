"""
TimeStamps Backend - Zeitbuchungen (Schicht B) Router (MS 2)
Auftrags-/Leistungsbuchung: Start (Einzel-/Kolonnen-/Multikolonne),
Beenden, Notiz, Storno (GoBD, Grund-Pflicht), Listen.

Schicht A (Anwesenheit) bleibt unberuehrt — dieser Router bucht
ausschliesslich zeiteintrag_leistungen-Zeilen. AuditLog atomar in
derselben Transaktion (Muster zeiterfassung_secure.py/auftraege.py).
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from app.core.limiter import limiter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from types import SimpleNamespace
from typing import Dict, List, Optional, Tuple
import uuid

from app.core.abteilung_rbac import (
    SCOPED_MANAGER_ROLES,
    is_within_department_scope,
    resolve_department_scope,
)
from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragsLeistung
from app.models.buchung_schemas import (
    ZeitbuchungStartRequest,
    ZeitbuchungBeendenRequest,
    ZeitbuchungUmstempelnRequest,
    ZeitbuchungNotizUpdate,
    ZeitbuchungResponse,
    compute_kategorie,
)
from app.models.mitarbeiter import Mitarbeiter
from app.models.zeitbuchung import Zeitbuchung
from app.core.auth import (
    get_current_user,
    get_current_tenant_id,
    require_admin,
    TokenPayload,
)
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.repositories.gps_consent_repo import GPSConsentRepo
from app.repositories.zeitbuchung_repo import ZeitbuchungRepo
from app.services.aussendienst_service import _scope_user, assert_owner_or_department_access
from app.services.buchung_service import BuchungService, BuchungError
from app.services.gps_service import GpsService, has_gps_input, resolve_gps_visibility
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/zeitbuchungen", tags=["Zeitbuchungen"])


async def _raise_buchung_error(db: AsyncSession, exc: BuchungError) -> None:
    """Business rule violation -> rollback + HTTP status aus dem Service."""
    await db.rollback()
    raise HTTPException(exc.status_code, detail=exc.meldung)


async def _name_maps(
    db: AsyncSession, tenant_id: uuid.UUID, buchungen: List[Zeitbuchung]
) -> Tuple[Dict[uuid.UUID, str], Dict[uuid.UUID, str]]:
    """Auftrags-/Leistungsnamen batch-weise laden (kein N+1)."""
    auftrag_ids = {b.auftrag_id for b in buchungen if b.auftrag_id is not None}
    leistung_ids = {
        b.auftrag_leistung_id for b in buchungen if b.auftrag_leistung_id is not None
    }

    auftrag_names: Dict[uuid.UUID, str] = {}
    if auftrag_ids:
        rows = await db.execute(
            select(Auftrag.id, Auftrag.name).where(
                Auftrag.tenant_id == tenant_id, Auftrag.id.in_(auftrag_ids)
            )
        )
        auftrag_names = {row_id: name for row_id, name in rows.all()}

    leistung_names: Dict[uuid.UUID, str] = {}
    if leistung_ids:
        rows = await db.execute(
            select(AuftragsLeistung.id, AuftragsLeistung.name).where(
                AuftragsLeistung.tenant_id == tenant_id,
                AuftragsLeistung.id.in_(leistung_ids),
            )
        )
        leistung_names = {row_id: name for row_id, name in rows.all()}

    return auftrag_names, leistung_names


def _opt_float(val) -> Optional[float]:
    return float(val) if val is not None else None


def _buchung_response(
    buchung: Zeitbuchung,
    auftrag_names: Dict[uuid.UUID, str],
    leistung_names: Dict[uuid.UUID, str],
    *,
    gps_redacted: bool = False,
) -> ZeitbuchungResponse:
    ist_prod = bool(getattr(buchung, "ist_produktiv", True))
    ist_bez = bool(getattr(buchung, "ist_bezahlt", True))
    return ZeitbuchungResponse(
        id=buchung.id,
        tenant_id=buchung.tenant_id,
        user_id=buchung.user_id,
        auftrag_id=buchung.auftrag_id,
        auftrag_leistung_id=buchung.auftrag_leistung_id,
        zeiteintrag_id=buchung.zeiteintrag_id,
        kolonne_id=buchung.kolonne_id,
        start_zeit=buchung.start_zeit,
        end_zeit=buchung.end_zeit,
        notiz=buchung.notiz,
        intern_notiz=getattr(buchung, "intern_notiz", None) or buchung.notiz,
        kunden_leistungsbeschreibung=getattr(buchung, "kunden_leistungsbeschreibung", None),
        ist_produktiv=ist_prod,
        ist_bezahlt=ist_bez,
        kategorie=compute_kategorie(ist_prod, ist_bez),
        unproduktiv_grund=getattr(buchung, "unproduktiv_grund", None),
        is_storniert=buchung.is_storniert,
        created_at=buchung.created_at,
        auftrag_name=auftrag_names.get(buchung.auftrag_id),
        leistung_name=leistung_names.get(buchung.auftrag_leistung_id),
        start_gps_lat=None if gps_redacted else _opt_float(getattr(buchung, "start_gps_lat", None)),
        start_gps_lng=None if gps_redacted else _opt_float(getattr(buchung, "start_gps_lng", None)),
        start_gps_accuracy_m=None if gps_redacted else _opt_float(getattr(buchung, "start_gps_accuracy_m", None)),
        start_gps_status=getattr(buchung, "start_gps_status", None),
        start_gps_source_hint=getattr(buchung, "start_gps_source_hint", None),
        start_gps_platform=getattr(buchung, "start_gps_platform", None),
        start_gps_zone_status=getattr(buchung, "start_gps_zone_status", None),
        start_distance_to_target_m=None if gps_redacted else _opt_float(getattr(buchung, "start_distance_to_target_m", None)),
        start_matched_standort_id=None if gps_redacted else getattr(buchung, "start_matched_standort_id", None),
        end_gps_lat=None if gps_redacted else _opt_float(getattr(buchung, "end_gps_lat", None)),
        end_gps_lng=None if gps_redacted else _opt_float(getattr(buchung, "end_gps_lng", None)),
        end_gps_accuracy_m=None if gps_redacted else _opt_float(getattr(buchung, "end_gps_accuracy_m", None)),
        end_gps_status=getattr(buchung, "end_gps_status", None),
        end_gps_source_hint=getattr(buchung, "end_gps_source_hint", None),
        end_gps_platform=getattr(buchung, "end_gps_platform", None),
        end_gps_zone_status=getattr(buchung, "end_gps_zone_status", None),
        end_distance_to_target_m=None if gps_redacted else _opt_float(getattr(buchung, "end_distance_to_target_m", None)),
        end_matched_standort_id=None if gps_redacted else getattr(buchung, "end_matched_standort_id", None),
        gps_redacted=gps_redacted,
    )


async def _buchungen_response(
    db: AsyncSession,
    buchungen: List[Zeitbuchung],
    *,
    current_user: Optional[TokenPayload] = None,
) -> List[ZeitbuchungResponse]:
    if not buchungen:
        return []
    auftrag_names, leistung_names = await _name_maps(
        db, buchungen[0].tenant_id, buchungen
    )
    redacted = False
    if (
        current_user is not None
        and getattr(current_user, "mitarbeiter", None) is not None
        and any(
            getattr(b, "start_gps_lat", None) is not None
            or getattr(b, "end_gps_lat", None) is not None
            for b in buchungen
        )
    ):
        scope = await resolve_department_scope(db, _scope_user(current_user, buchungen[0].tenant_id))
        settings_row = await GpsService(db).load_tenant_settings(buchungen[0].tenant_id)
        target_uid = buchungen[0].user_id if len({b.user_id for b in buchungen}) == 1 else None
        redacted = not resolve_gps_visibility(settings_row, scope, target_user_id=target_uid)
    return [
        _buchung_response(b, auftrag_names, leistung_names, gps_redacted=redacted)
        for b in buchungen
    ]


def _start_gps_dict(cap) -> dict:
    return {
        "start_gps_lat": cap.gps_lat,
        "start_gps_lng": cap.gps_lng,
        "start_gps_accuracy_m": cap.gps_accuracy_m,
        "start_gps_status": cap.gps_status,
        "start_gps_source_hint": cap.gps_source_hint,
        "start_gps_platform": cap.gps_platform,
        "start_gps_zone_status": cap.gps_zone_status,
        "start_distance_to_target_m": cap.distance_to_target_m,
        "start_matched_standort_id": cap.matched_standort_id,
    }


def _end_gps_dict(cap) -> dict:
    return {
        "end_gps_lat": cap.gps_lat,
        "end_gps_lng": cap.gps_lng,
        "end_gps_accuracy_m": cap.gps_accuracy_m,
        "end_gps_status": cap.gps_status,
        "end_gps_source_hint": cap.gps_source_hint,
        "end_gps_platform": cap.gps_platform,
        "end_gps_zone_status": cap.gps_zone_status,
        "end_distance_to_target_m": cap.distance_to_target_m,
        "end_matched_standort_id": cap.matched_standort_id,
    }


def _rolle(current_user: TokenPayload):
    return current_user.mitarbeiter.rolle if current_user.mitarbeiter else None


async def _pruefe_fremd_mitarbeiter_scope(
    db: AsyncSession, *, current_user: TokenPayload, scope, tenant_id: uuid.UUID, mitarbeiter_id: uuid.UUID
) -> None:
    if scope.is_self_only:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Fremd-Buchungen nur fuer Vorgesetzte/Backoffice")
    if not scope.is_tenant_wide:
        await assert_owner_or_department_access(db, current_user, tenant_id, mitarbeiter_id, for_write=False)


async def _pruefe_scoped_buchung_zugriff(
    db: AsyncSession, *, current_user: TokenPayload, tenant_id: uuid.UUID, buchung_id: uuid.UUID, for_write: bool = True
) -> None:
    if _rolle(current_user) not in SCOPED_MANAGER_ROLES:
        return
    zb = (await db.execute(select(Zeitbuchung).where(Zeitbuchung.tenant_id == tenant_id, Zeitbuchung.id == buchung_id))).scalar_one_or_none()
    if zb is not None:
        await assert_owner_or_department_access(db, current_user, tenant_id, zb.user_id, target_kolonne_id=zb.kolonne_id, for_write=for_write)


# =============================================================================
# START BUCHUNG (Einzel-/Kolonnen-/Multikolonne)
# =============================================================================


@router.post("", response_model=List[ZeitbuchungResponse], status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["clockin"])
async def start_zeitbuchung(
    request: Request,
    data: ZeitbuchungStartRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Startet Buchungen (bei Kolonne je Mitglied eine). Ohne auftrag_id
    laeuft die Buchung auf den internen Sammelauftrag des Mandanten."""
    service = BuchungService(db)
    try:
        resolved_intern = data.intern_notiz
        resolved_kunde = data.kunden_leistungsbeschreibung
        if (
            data.notiz
            and resolved_intern is None
            and resolved_kunde is None
            and getattr(data, "sichtbarkeit", "intern") == "kundenrelevant"
        ):
            resolved_kunde = data.notiz
        elif data.notiz and resolved_intern is None and resolved_kunde is None:
            resolved_intern = data.notiz

        kwargs = dict(
            current_user=current_user,
            tenant_id=tenant_id,
            auftrag_id=data.auftrag_id,
            auftrag_leistung_id=data.auftrag_leistung_id,
            modus=data.modus,
            kolonne_id=data.kolonne_id,
            mitglieder_ids=data.mitglieder_ids,
            start=data.start,
            notiz=data.notiz,
        )
        if resolved_intern is not None:
            kwargs["intern_notiz"] = resolved_intern
        if resolved_kunde is not None:
            kwargs["kunden_leistungsbeschreibung"] = resolved_kunde
        if data.ist_produktiv is not None:
            kwargs["ist_produktiv"] = data.ist_produktiv
        if data.ist_bezahlt is not None:
            kwargs["ist_bezahlt"] = data.ist_bezahlt
        if data.unproduktiv_grund is not None:
            kwargs["unproduktiv_grund"] = data.unproduktiv_grund
        gps_cap = None
        if has_gps_input(data):
            gps_cap = await GpsService(db).process_stamp_gps(
                tenant_id=tenant_id, auftrag_id=data.auftrag_id, data=data
            )
            kwargs["start_gps"] = _start_gps_dict(gps_cap)
        erzeugt = await service.start_buchung(**kwargs)
        for zb in erzeugt:
            if data.ist_produktiv is not None:
                zb.ist_produktiv = data.ist_produktiv
            elif getattr(zb, "ist_produktiv", None) is None:
                zb.ist_produktiv = True
            if data.ist_bezahlt is not None:
                zb.ist_bezahlt = data.ist_bezahlt
            elif getattr(zb, "ist_bezahlt", None) is None:
                zb.ist_bezahlt = True
            if not bool(getattr(zb, "ist_produktiv", True)):
                if data.unproduktiv_grund is not None:
                    zb.unproduktiv_grund = data.unproduktiv_grund
            else:
                zb.unproduktiv_grund = None
        if gps_cap and gps_cap.coords_stored and data.gps_zweck:
            await GPSConsentRepo(db).record_consent(
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                zweck=data.gps_zweck,
                given=True,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                zeiteintrag_id=None,
            )
        await db.flush()
        await db.commit()
    except BuchungError as exc:
        await _raise_buchung_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "start_zeitbuchung_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info(
        "start_zeitbuchung",
        tenant_id=str(tenant_id),
        user_id=str(current_user.user_id),
        modus=data.modus,
        anzahl=len(erzeugt),
    )
    return await _buchungen_response(db, erzeugt)


# =============================================================================
# LIST BUCHUNGEN (eigene; Fremd-Mitarbeiter/Auftrag nur ADMIN_ROLES)
# =============================================================================


@router.get("", response_model=List[ZeitbuchungResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_zeitbuchungen(
    request: Request,
    mitarbeiter_id: uuid.UUID = Query(None),
    auftrag_id: uuid.UUID = Query(None),
    limit: int = Query(100, ge=1, le=500),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liste eigener Buchungen (neueste zuerst). mitarbeiter_id/auftrag_id
    als Fremd-Filter erfordern Rolle admin oder kolonnenfuehrer."""
    scope = await resolve_department_scope(db, _scope_user(current_user, tenant_id))
    if mitarbeiter_id is not None and mitarbeiter_id != current_user.user_id:
        await _pruefe_fremd_mitarbeiter_scope(
            db, current_user=current_user, scope=scope, tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id
        )
        ziel_id = mitarbeiter_id
    else:
        ziel_id = current_user.user_id

    if auftrag_id is not None and scope.is_self_only:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Auftrags-Buchungen nur fuer Vorgesetzte/Backoffice",
        )

    if auftrag_id is not None:
        buchungen = await ZeitbuchungRepo(db).list_fuer_auftrag(
            tenant_id=tenant_id, auftrag_id=auftrag_id, limit=limit
        )
        if not scope.is_tenant_wide and buchungen:
            user_ids = {b.user_id for b in buchungen}
            emp_rows = (
                await db.execute(
                    select(Mitarbeiter).where(
                        Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id.in_(user_ids)
                    )
                )
            ).scalars().all()
            emp_map = {e.id: e for e in emp_rows}
            gefiltert: List[Zeitbuchung] = []
            for b in buchungen:
                emp = emp_map.get(b.user_id)
                if is_within_department_scope(
                    scope,
                    target_abteilung=getattr(emp, "abteilung", None),
                    target_kolonne_id=b.kolonne_id or getattr(emp, "kolonne_id", None),
                    target_user_id=b.user_id,
                    for_write=False,
                ):
                    gefiltert.append(b)
            buchungen = gefiltert
    else:
        buchungen = await ZeitbuchungRepo(db).list_fuer_user(
            tenant_id=tenant_id, user_id=ziel_id, limit=limit
        )
    return await _buchungen_response(db, buchungen, current_user=current_user)


# =============================================================================
# OFFENE BUCHUNG (1-Klick-UI: "Was laeuft gerade?")
# =============================================================================


@router.get("/aktiv", response_model=List[ZeitbuchungResponse])
@limiter.limit(RATE_LIMITS["history"])
async def aktive_zeitbuchungen(
    request: Request,
    mitarbeiter_id: uuid.UUID = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Offene Buchung(en): eigene; mitarbeiter_id nur fuer berechtigte Rollen."""
    scope = await resolve_department_scope(db, _scope_user(current_user, tenant_id))
    if mitarbeiter_id is not None and mitarbeiter_id != current_user.user_id:
        await _pruefe_fremd_mitarbeiter_scope(
            db, current_user=current_user, scope=scope, tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id
        )
        ziel_id = mitarbeiter_id
    else:
        ziel_id = current_user.user_id

    offene = await ZeitbuchungRepo(db).offene_buchung(
        tenant_id=tenant_id, user_id=ziel_id
    )
    return await _buchungen_response(db, [offene] if offene else [], current_user=current_user)


# =============================================================================
# ATOMARES UMSTEMPELN (AUFTRAGSWECHSEL MIT GPS-WEGPUNKT)
# =============================================================================


@router.post("/umstempeln", response_model=List[ZeitbuchungResponse], status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["clockin"])
async def umstempeln_zeitbuchung(
    request: Request,
    data: ZeitbuchungUmstempelnRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Beendet eine laufende eigene Buchung und startet atomar den naechsten Auftrag inkl. GPS-Wegpunkt."""
    service = BuchungService(db)
    repo = ZeitbuchungRepo(db)
    try:
        offene = await repo.offene_buchung_sperrend(
            tenant_id=tenant_id, user_id=current_user.user_id
        )
        end_gps_cap = None
        if offene is not None:
            if has_gps_input(data):
                end_gps_cap = await GpsService(db).process_stamp_gps(
                    tenant_id=tenant_id, auftrag_id=offene.auftrag_id, data=data
                )
            await service.beenden_buchung(
                current_user=current_user,
                tenant_id=tenant_id,
                buchung_id=offene.id,
                end=data.start,
                end_gps=_end_gps_dict(end_gps_cap) if end_gps_cap else None,
            )

        resolved_intern = data.intern_notiz
        resolved_kunde = data.kunden_leistungsbeschreibung
        if (
            data.notiz
            and resolved_intern is None
            and resolved_kunde is None
            and getattr(data, "sichtbarkeit", "intern") == "kundenrelevant"
        ):
            resolved_kunde = data.notiz
        elif data.notiz and resolved_intern is None and resolved_kunde is None:
            resolved_intern = data.notiz

        kwargs = dict(
            current_user=current_user,
            tenant_id=tenant_id,
            auftrag_id=data.auftrag_id,
            auftrag_leistung_id=data.auftrag_leistung_id,
            modus=data.modus,
            kolonne_id=data.kolonne_id,
            mitglieder_ids=data.mitglieder_ids,
            start=data.start,
            notiz=data.notiz,
        )
        if resolved_intern is not None:
            kwargs["intern_notiz"] = resolved_intern
        if resolved_kunde is not None:
            kwargs["kunden_leistungsbeschreibung"] = resolved_kunde
        if data.ist_produktiv is not None:
            kwargs["ist_produktiv"] = data.ist_produktiv
        if data.ist_bezahlt is not None:
            kwargs["ist_bezahlt"] = data.ist_bezahlt
        if data.unproduktiv_grund is not None:
            kwargs["unproduktiv_grund"] = data.unproduktiv_grund
        start_gps_cap = None
        if has_gps_input(data):
            start_gps_cap = await GpsService(db).process_stamp_gps(
                tenant_id=tenant_id, auftrag_id=data.auftrag_id, data=data
            )
            kwargs["start_gps"] = _start_gps_dict(start_gps_cap)

        erzeugt = await service.start_buchung(**kwargs)
        for zb in erzeugt:
            if data.ist_produktiv is not None:
                zb.ist_produktiv = data.ist_produktiv
            elif getattr(zb, "ist_produktiv", None) is None:
                zb.ist_produktiv = True
            if data.ist_bezahlt is not None:
                zb.ist_bezahlt = data.ist_bezahlt
            elif getattr(zb, "ist_bezahlt", None) is None:
                zb.ist_bezahlt = True
            if not bool(getattr(zb, "ist_produktiv", True)):
                if data.unproduktiv_grund is not None:
                    zb.unproduktiv_grund = data.unproduktiv_grund
            else:
                zb.unproduktiv_grund = None

        if start_gps_cap and start_gps_cap.coords_stored and data.gps_zweck:
            await GPSConsentRepo(db).record_consent(
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                zweck=data.gps_zweck,
                given=True,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                zeiteintrag_id=None,
            )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="umstempeln_zeitbuchung",
            entitaet_typ="zeitbuchung",
            entitaet_id=erzeugt[0].id if erzeugt else current_user.user_id,
            neuer_wert={
                "vorherige_buchung_id": str(offene.id) if offene else None,
                "neuer_auftrag_id": str(data.auftrag_id) if data.auftrag_id else None,
                "gps_status": start_gps_cap.gps_status if start_gps_cap else None,
                "gps_zone_status": start_gps_cap.gps_zone_status if start_gps_cap else None,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except BuchungError as exc:
        await _raise_buchung_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error("umstempeln_zeitbuchung_failed", tenant_id=str(tenant_id))
        raise

    return await _buchungen_response(db, erzeugt, current_user=current_user)


# =============================================================================
# BEENDEN
# =============================================================================


@router.patch("/{buchung_id}/beenden", response_model=ZeitbuchungResponse)
@limiter.limit(RATE_LIMITS["update"])
async def beende_zeitbuchung(
    request: Request,
    buchung_id: uuid.UUID,
    data: ZeitbuchungBeendenRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Offene Buchung beenden (end = jetzt, oder explizit im Request)."""
    service = BuchungService(db)
    try:
        await _pruefe_scoped_buchung_zugriff(
            db, current_user=current_user, tenant_id=tenant_id, buchung_id=buchung_id, for_write=True
        )
        end_gps_cap = None
        if has_gps_input(data):
            ziel_zb = await ZeitbuchungRepo(db).get(tenant_id=tenant_id, buchung_id=buchung_id)
            end_gps_cap = await GpsService(db).process_stamp_gps(
                tenant_id=tenant_id,
                auftrag_id=ziel_zb.auftrag_id if ziel_zb else None,
                data=data,
            )
        buchung = await service.beenden_buchung(
            current_user=current_user,
            tenant_id=tenant_id,
            buchung_id=buchung_id,
            end=data.end,
            end_gps=_end_gps_dict(end_gps_cap) if end_gps_cap else None,
        )
        if end_gps_cap and end_gps_cap.coords_stored and data.gps_zweck:
            await GPSConsentRepo(db).record_consent(
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                zweck=data.gps_zweck,
                given=True,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                zeiteintrag_id=None,
            )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="beende_zeitbuchung",
            entitaet_typ="zeitbuchung",
            entitaet_id=buchung_id,
            neuer_wert={"end_zeit": str(buchung.end_zeit)},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except BuchungError as exc:
        await _raise_buchung_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "beende_zeitbuchung_persist_failed",
            tenant_id=str(tenant_id),
            buchung_id=str(buchung_id),
        )
        raise

    return (await _buchungen_response(db, [buchung]))[0]


# =============================================================================
# NOTIZ KORRIGIEREN
# =============================================================================


@router.patch("/{buchung_id}", response_model=ZeitbuchungResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_zeitbuchung_notiz(
    request: Request,
    buchung_id: uuid.UUID,
    data: ZeitbuchungNotizUpdate,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Notiz einer Buchung korrigieren (stornierte bleiben gesperrt)."""
    service = BuchungService(db)
    try:
        await _pruefe_scoped_buchung_zugriff(
            db, current_user=current_user, tenant_id=tenant_id, buchung_id=buchung_id, for_write=True
        )
        notiz_kwargs = dict(
            current_user=current_user,
            tenant_id=tenant_id,
            buchung_id=buchung_id,
            notiz=data.notiz,
        )
        if data.intern_notiz is not None:
            notiz_kwargs["intern_notiz"] = data.intern_notiz
        if data.kunden_leistungsbeschreibung is not None:
            notiz_kwargs["kunden_leistungsbeschreibung"] = data.kunden_leistungsbeschreibung
        buchung = await service.aktualisiere_notiz(**notiz_kwargs)

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="update_zeitbuchung_notiz",
            entitaet_typ="zeitbuchung",
            entitaet_id=buchung_id,
            neuer_wert={
                "notiz": data.notiz,
                "intern_notiz": data.intern_notiz,
                "kunden_leistungsbeschreibung": data.kunden_leistungsbeschreibung,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except BuchungError as exc:
        await _raise_buchung_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "update_zeitbuchung_notiz_persist_failed",
            tenant_id=str(tenant_id),
            buchung_id=str(buchung_id),
        )
        raise

    return (await _buchungen_response(db, [buchung]))[0]


# =============================================================================
# STORNO (GoBD: nie physisch loeschen, Grund ist Pflicht)
# =============================================================================


@router.delete("/{buchung_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def storno_zeitbuchung(
    request: Request,
    buchung_id: uuid.UUID,
    grund: str = Query(..., min_length=5, max_length=1000),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Storno statt Delete (GoBD) — admin/kolonnenfuehrer mit Pflicht-Grund
    (min. 5 Zeichen). Fremde Buchungen korrigiert das Backoffice."""
    service = BuchungService(db)
    try:
        await _pruefe_scoped_buchung_zugriff(
            db, current_user=current_user, tenant_id=tenant_id, buchung_id=buchung_id, for_write=True
        )
        buchung = await service.storno_buchung(
            current_user=current_user,
            tenant_id=tenant_id,
            buchung_id=buchung_id,
            grund=grund,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="storno_zeitbuchung",
            entitaet_typ="zeitbuchung",
            entitaet_id=buchung_id,
            neuer_wert={"storno_grund": grund, "user_id": str(buchung.user_id)},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except BuchungError as exc:
        await _raise_buchung_error(db, exc)
    except Exception:
        await db.rollback()
        logger.error(
            "storno_zeitbuchung_persist_failed",
            tenant_id=str(tenant_id),
            buchung_id=str(buchung_id),
        )
        raise

    return None
