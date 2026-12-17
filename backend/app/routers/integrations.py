"""
TimeStamps Backend - Integrations-Router (Auftrags-Inbound & Bidirectional REST Pull, MS 5 / Wave 4)

  POST /integrations/orders/sync             versionierte API/Webhook (idempotent)
  POST /integrations/orders/import/vorschau    CSV/Excel-Dry-Run
  POST /integrations/orders/import             CSV/Excel-Import (festschreibend)
  GET  /integrations/orders/import/vorlage     leere CSV-Vorlage
  GET  /integrations/zeitbuchungen/export      JSON/CSV Pull nicht-stornierter Zeitbuchungen/-eintraege
  GET  /integrations/abwesenheiten/export      JSON Pull genehmigter Abwesenheiten/Krankmeldungen
  GET  /integrations/mitarbeiter/export        JSON Pull sicherer Mitarbeiter-Stammdaten (ohne Secrets)
"""
import csv
import io
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional, Set
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    DepartmentScope,
    assert_department_access,
    is_within_department_scope,
    normalize_abteilung,
    resolve_department_scope,
)
from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    hash_api_key,
    require_admin,
    require_backoffice,
)
from app.core.berechtigungen import resolve_berechtigungen
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.antrag import Antrag
from app.models.auftrag import Auftrag
from app.models.buchung_schemas import compute_kategorie
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.wave5 import ApiToken
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.audit_repo import AuditRepo
from app.schemas.integrations import (
    ImportErgebnis,
    ImportVorschau,
    OrderSyncRequest,
    OrderSyncResponse,
)
from app.services import auftrag_inbound, order_import
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.export_generators import sanitize_csv_value
from app.utils.download_headers import content_disposition
from app.utils.zeitfenster import lokale_mitternacht

router = APIRouter(prefix="/integrations", tags=["Integrationen"])


async def _require_orders_sync_access(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if not actor or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    if getattr(actor, "rolle", None) == "admin":
        return current_user
    if getattr(current_user, "api_token_scope", None) in ("read_write", "admin"):
        return current_user
    raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")


async def _require_api_key_manager(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if not actor or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    if getattr(actor, "rolle", None) == "pruefer_readonly":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Read-only role: writes are not permitted")
    if getattr(current_user, "api_token_scope", None) in ("read", "read_write"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="API-Key-Verwaltung erfordert Admin-Rechte")
    if getattr(actor, "rolle", None) == "admin" or resolve_berechtigungen(actor).api_schluessel_verwalten:
        return current_user
    raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")


@router.post("/orders/sync", response_model=OrderSyncResponse)
@limiter.limit(RATE_LIMITS["create"])
async def orders_sync(
    request: Request,
    data: OrderSyncRequest,
    current_user: TokenPayload = Depends(_require_orders_sync_access),
    tenant_id=Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Idempotenter Auftrags-Upsert je (extern_quelle, extern_id).

    Derselbe Payload ein zweites Mal geliefert aendert nichts und meldet
    je Auftrag `unveraendert` - ein Webhook-Retry ist damit gefahrlos.
    """
    gesehene_ids: Set[str] = set()
    eintraege: List[auftrag_inbound.SyncAuftrag] = []
    for eintrag in data.auftraege:
        ext_id = eintrag.extern_id.strip()
        name = eintrag.name.strip()
        if not ext_id or not name:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "extern_id und name duerfen nicht leer sein",
            )
        if ext_id in gesehene_ids:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Doppelte extern_id im Sync-Payload: '{ext_id}'",
            )
        gesehene_ids.add(ext_id)
        if (eintrag.start_datum is not None and eintrag.ende_datum is not None and eintrag.ende_datum < eintrag.start_datum):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"ende_datum darf nicht vor start_datum liegen (extern_id '{ext_id}')")
        eintraege.append(auftrag_inbound.SyncAuftrag(
            extern_id=ext_id, name=name, nummer=eintrag.nummer.strip() if eintrag.nummer else None,
            beschreibung=eintrag.beschreibung, kunde=eintrag.kunde, adresse=eintrag.adresse,
            start_datum=eintrag.start_datum, ende_datum=eintrag.ende_datum, status=eintrag.status,
        ))

    ergebnisse = await auftrag_inbound.synchronisiere(db, tenant_id=tenant_id, extern_quelle=data.extern_quelle, auftraege=eintraege)
    anzahl = {
        "angelegt": sum(1 for e in ergebnisse if e.status == "angelegt"),
        "aktualisiert": sum(1 for e in ergebnisse if e.status == "aktualisiert"),
        "unveraendert": sum(1 for e in ergebnisse if e.status == "unveraendert"),
        "fehler": sum(1 for e in ergebnisse if e.status == "fehler"),
    }
    await AuditRepo(db).log(
        tenant_id=tenant_id, user_id=current_user.user_id, aktion="auftrag_inbound_sync",
        entitaet_typ="auftrag", entitaet_id=current_user.user_id,
        neuer_wert={"extern_quelle": data.extern_quelle, **anzahl},
        ip_adresse=request.client.host if request.client else None, user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db, tenant_id=tenant_id, entity_type="auftrag_sync", entity_id=current_user.user_id,
        action="SYNC", actor_user_id=current_user.user_id, actor_role=actor_role_for(current_user),
        reason=f"sync:{data.extern_quelle}", before_dict=None, after_dict={"extern_quelle": data.extern_quelle, **anzahl},
    )
    await db.commit()
    return OrderSyncResponse(extern_quelle=data.extern_quelle, anzahl=anzahl, ergebnisse=[e.als_dict() for e in ergebnisse])


async def _lese_upload(datei: UploadFile) -> bytes:
    inhalt = await datei.read()
    if not inhalt:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Datei ist leer")
    return inhalt


def _parse(inhalt: bytes, dateiname: str) -> List[order_import.ImportZeile]:
    try:
        return order_import.parse_tabelle(inhalt, dateiname)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/orders/import/vorschau", response_model=ImportVorschau)
@limiter.limit(RATE_LIMITS["export"])
async def orders_import_vorschau(
    request: Request, datei: UploadFile = File(...),
    current_user: TokenPayload = Depends(require_admin), tenant_id=Depends(get_current_tenant_id), db: AsyncSession = Depends(get_db),
):
    """Dry-Run des Imports: zeigt je Zeile anlegen/aktualisieren/Fehler."""
    inhalt = await _lese_upload(datei)
    zeilen = _parse(inhalt, datei.filename or "")
    vorschau = await auftrag_inbound.import_vorschau(db, tenant_id=tenant_id, zeilen=zeilen)
    anzahl = {
        "zeilen": len(vorschau),
        "anlegen": sum(1 for z in vorschau if z["aktion"] == "anlegen"),
        "aktualisieren": sum(1 for z in vorschau if z["aktion"] == "aktualisieren"),
        "fehler": sum(1 for z in vorschau if z["aktion"] == "fehler"),
    }
    return ImportVorschau(dateiname=datei.filename or "", zeilen=vorschau, anzahl=anzahl)


@router.post("/orders/import", response_model=ImportErgebnis, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def orders_import(
    request: Request, datei: UploadFile = File(...),
    current_user: TokenPayload = Depends(require_admin), tenant_id=Depends(get_current_tenant_id), db: AsyncSession = Depends(get_db),
):
    """Import festschreiben; ungueltige Zeilen werden gezaehlt, nicht gespeichert."""
    inhalt = await _lese_upload(datei)
    zeilen = _parse(inhalt, datei.filename or "")
    ergebnis = await auftrag_inbound.importiere(db, tenant_id=tenant_id, zeilen=zeilen)
    await AuditRepo(db).log(
        tenant_id=tenant_id, user_id=current_user.user_id, aktion="auftrag_import",
        entitaet_typ="auftrag", entitaet_id=current_user.user_id,
        neuer_wert={"datei": datei.filename or "", **ergebnis},
        ip_adresse=request.client.host if request.client else None, user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return ImportErgebnis(**ergebnis)


@router.get("/orders/import/vorlage")
@limiter.limit(RATE_LIMITS["download"])
async def orders_import_vorlage(
    request: Request,
    current_user: TokenPayload = Depends(require_admin),
):
    """Leere CSV-Vorlage mit den erwarteten Spalten."""
    return Response(
        content=order_import.csv_vorlage(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": content_disposition("TimeStamps_Auftraege_Vorlage.csv"),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
        },
    )


MAX_EXPORT_RANGE_DAYS = 732


def _validate_export_range(von_datum: date, bis_datum: date) -> None:
    if von_datum > bis_datum:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "von_datum muss <= bis_datum sein")
    if (bis_datum - von_datum).days > MAX_EXPORT_RANGE_DAYS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Maximaler Zeitraum ist {MAX_EXPORT_RANGE_DAYS} Tage",
        )


def _matches_abteilung_filter(emp_abteilung: Optional[str], abteilung_filter: Optional[str]) -> bool:
    if abteilung_filter is None:
        return True
    norm_filter = normalize_abteilung(abteilung_filter)
    if norm_filter is None:
        return True
    norm_emp = normalize_abteilung(emp_abteilung)
    return norm_emp is not None and norm_emp.casefold() == norm_filter.casefold()


async def _load_kolonne_map(
    db: AsyncSession, tenant_id: UUID, scope: DepartmentScope
) -> Dict[UUID, Set[UUID]]:
    if scope.is_tenant_wide:
        return {}
    rows = (
        await db.execute(
            select(KolonneMitglied.user_id, KolonneMitglied.kolonne_id).where(
                KolonneMitglied.tenant_id == tenant_id
            )
        )
    ).all()
    mapping: Dict[UUID, Set[UUID]] = {}
    for uid, kid in rows:
        if uid is not None and kid is not None:
            mapping.setdefault(uid, set()).add(kid)
    return mapping


def _emp_allowed(
    scope: DepartmentScope,
    emp: Mitarbeiter,
    kol_map: Dict[UUID, Set[UUID]],
    abteilung_filter: Optional[str],
) -> bool:
    if not _matches_abteilung_filter(getattr(emp, "abteilung", None), abteilung_filter):
        return False
    extra = set(kol_map.get(emp.id, ()))
    return is_within_department_scope(
        scope,
        target_abteilung=getattr(emp, "abteilung", None),
        target_kolonne_id=getattr(emp, "kolonne_id", None),
        target_user_id=emp.id,
        target_kolonne_ids=extra,
        for_write=False,
    )


@router.get("/zeitbuchungen/export")
@limiter.limit(RATE_LIMITS["export"])
async def export_zeitbuchungen(
    request: Request,
    von_datum: date = Query(...),
    bis_datum: date = Query(...),
    abteilung: Optional[str] = Query(None),
    format: Literal["json", "csv"] = Query("json"),
    limit: Optional[int] = Query(None, ge=1, le=50000),
    current_user: TokenPayload = Depends(require_backoffice),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Bidirectional pull of non-cancelled order bookings & time entries (department-scoped)."""
    _validate_export_range(von_datum, bis_datum)
    scope = await resolve_department_scope(db, current_user)
    if abteilung is not None:
        assert_department_access(scope, target_abteilung=abteilung, for_write=False)

    kol_map = await _load_kolonne_map(db, tenant_id, scope)
    win_start = lokale_mitternacht(von_datum)
    win_end = lokale_mitternacht(bis_datum + timedelta(days=1))

    buchung_stmt = (
        select(Zeitbuchung, Mitarbeiter, Auftrag)
        .join(Mitarbeiter, Zeitbuchung.user_id == Mitarbeiter.id)
        .outerjoin(Auftrag, Zeitbuchung.auftrag_id == Auftrag.id)
        .where(
            Zeitbuchung.tenant_id == tenant_id,
            Zeitbuchung.is_storniert.is_(False),
            Zeitbuchung.start_zeit >= win_start,
            Zeitbuchung.start_zeit < win_end,
        )
        .order_by(Zeitbuchung.start_zeit)
    )
    if limit is not None:
        buchung_stmt = buchung_stmt.limit(limit)
    buchung_rows = (await db.execute(buchung_stmt)).all()

    eintrag_stmt = (
        select(Zeiteintrag, Mitarbeiter, Auftrag)
        .join(Mitarbeiter, Zeiteintrag.user_id == Mitarbeiter.id)
        .outerjoin(Auftrag, Zeiteintrag.auftrag_id == Auftrag.id)
        .where(
            Zeiteintrag.tenant_id == tenant_id,
            Zeiteintrag.is_storniert.is_(False),
            Zeiteintrag.timestamp >= win_start,
            Zeiteintrag.timestamp < win_end,
        )
        .order_by(Zeiteintrag.timestamp)
    )
    if limit is not None:
        eintrag_stmt = eintrag_stmt.limit(limit)
    eintrag_rows = (await db.execute(eintrag_stmt)).all()

    zeitbuchungen: List[Dict[str, Any]] = []
    for zb, emp, auftrag in buchung_rows:
        if not _emp_allowed(scope, emp, kol_map, abteilung):
            continue
        dauer_min = (
            int(max((zb.end_zeit - zb.start_zeit).total_seconds(), 0) // 60)
            if zb.end_zeit is not None
            else None
        )
        ist_prod = bool(getattr(zb, "ist_produktiv", True))
        ist_bez = bool(getattr(zb, "ist_bezahlt", True))
        zeitbuchungen.append({
            "id": str(zb.id), "mitarbeiter_id": str(emp.id), "personalnummer": emp.personalnummer,
            "mitarbeiter_name": emp.full_name, "abteilung": emp.abteilung,
            "kolonne_id": str(zb.kolonne_id or emp.kolonne_id) if (zb.kolonne_id or emp.kolonne_id) else None,
            "auftrag_id": str(zb.auftrag_id), "auftrag_nummer": auftrag.nummer if auftrag else None,
            "auftrag_name": auftrag.name if auftrag else None, "start_zeit": zb.start_zeit.isoformat(),
            "end_zeit": zb.end_zeit.isoformat() if zb.end_zeit else None, "dauer_minuten": dauer_min,
            "ist_produktiv": ist_prod,
            "ist_bezahlt": ist_bez,
            "kategorie": compute_kategorie(ist_prod, ist_bez),
            "unproduktiv_grund": getattr(zb, "unproduktiv_grund", None),
        })

    zeiteintraege: List[Dict[str, Any]] = []
    for ze, emp, auftrag in eintrag_rows:
        if not _emp_allowed(scope, emp, kol_map, abteilung):
            continue
        zeiteintraege.append({
            "id": str(ze.id), "mitarbeiter_id": str(emp.id), "personalnummer": emp.personalnummer,
            "mitarbeiter_name": emp.full_name, "abteilung": emp.abteilung, "typ": ze.typ,
            "timestamp": ze.timestamp.isoformat(), "auftrag_id": str(ze.auftrag_id) if ze.auftrag_id else None,
            "auftrag_nummer": auftrag.nummer if auftrag else None, "herkunft": ze.herkunft,
        })

    if limit is not None:
        zeitbuchungen = zeitbuchungen[:limit]
        zeiteintraege = zeiteintraege[:limit]

    if format == "csv":
        buf = io.StringIO(newline="")
        writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
        writer.writerow(["Typ", "ID", "Personalnummer", "Mitarbeiter", "Abteilung", "Auftrag-Nr", "Start/Zeit", "Ende", "Dauer-Minuten"])
        for zb in zeitbuchungen:
            writer.writerow([
                "zeitbuchung", sanitize_csv_value(zb["id"]), sanitize_csv_value(zb["personalnummer"] or ""),
                sanitize_csv_value(zb["mitarbeiter_name"]), sanitize_csv_value(zb["abteilung"] or ""),
                sanitize_csv_value(zb["auftrag_nummer"] or ""), sanitize_csv_value(zb["start_zeit"]),
                sanitize_csv_value(zb["end_zeit"] or ""), "" if zb["dauer_minuten"] is None else str(zb["dauer_minuten"]),
            ])
        for ze in zeiteintraege:
            writer.writerow([
                sanitize_csv_value(f"stempel:{ze['typ']}"), sanitize_csv_value(ze["id"]),
                sanitize_csv_value(ze["personalnummer"] or ""), sanitize_csv_value(ze["mitarbeiter_name"]),
                sanitize_csv_value(ze["abteilung"] or ""), sanitize_csv_value(ze["auftrag_nummer"] or ""),
                sanitize_csv_value(ze["timestamp"]), "", "",
            ])
        filename = f"zeitbuchungen_{von_datum.isoformat()}_{bis_datum.isoformat()}.csv"
        return Response(
            content=buf.getvalue().encode("utf-8-sig"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": content_disposition(filename), "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store, private"},
        )

    payload: Dict[str, Any] = {
        "api_version": "v1",
        "von_datum": von_datum.isoformat(),
        "bis_datum": bis_datum.isoformat(),
        "abteilung": abteilung,
        "anzahl": {"zeitbuchungen": len(zeitbuchungen), "zeiteintraege": len(zeiteintraege)},
        "zeitbuchungen": zeitbuchungen,
        "zeiteintraege": zeiteintraege,
    }
    if limit is not None:
        payload["limit"] = limit
    return payload


@router.get("/abwesenheiten/export")
@limiter.limit(RATE_LIMITS["export"])
async def export_abwesenheiten(
    request: Request,
    von_datum: date = Query(...),
    bis_datum: date = Query(...),
    abteilung: Optional[str] = Query(None),
    limit: Optional[int] = Query(None, ge=1, le=50000),
    current_user: TokenPayload = Depends(require_backoffice),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Bidirectional pull of approved absences and sick notices (department-scoped)."""
    _validate_export_range(von_datum, bis_datum)
    scope = await resolve_department_scope(db, current_user)
    if abteilung is not None:
        assert_department_access(scope, target_abteilung=abteilung, for_write=False)

    kol_map = await _load_kolonne_map(db, tenant_id, scope)
    abw_stmt = (
        select(Antrag, Mitarbeiter)
        .join(Mitarbeiter, Antrag.user_id == Mitarbeiter.id)
        .where(
            Antrag.tenant_id == tenant_id,
            Antrag.von_datum <= bis_datum,
            Antrag.bis_datum >= von_datum,
            or_(
                Antrag.status == "genehmigt",
                and_(
                    Antrag.typ.in_(("krank", "krank_ohne_lfz")),
                    Antrag.status.in_(("genehmigt", "angezeigt")),
                ),
            ),
        )
        .order_by(Antrag.von_datum, Antrag.user_id)
    )
    if limit is not None:
        abw_stmt = abw_stmt.limit(limit)
    rows = (await db.execute(abw_stmt)).all()

    items: List[Dict[str, Any]] = []
    for antrag, emp in rows:
        if not _emp_allowed(scope, emp, kol_map, abteilung):
            continue
        items.append({
            "id": str(antrag.id), "mitarbeiter_id": str(emp.id), "personalnummer": emp.personalnummer,
            "mitarbeiter_name": emp.full_name, "abteilung": emp.abteilung,
            "kolonne_id": str(emp.kolonne_id) if emp.kolonne_id else None,
            "typ": antrag.typ, "status": antrag.status,
            "von_datum": antrag.von_datum.isoformat(), "bis_datum": antrag.bis_datum.isoformat(),
            "dauer_stunden": str(Decimal(antrag.dauer_stunden).quantize(Decimal("0.01"))) if antrag.dauer_stunden is not None else None,
        })

    if limit is not None:
        items = items[:limit]

    abw_payload: Dict[str, Any] = {
        "api_version": "v1",
        "von_datum": von_datum.isoformat(),
        "bis_datum": bis_datum.isoformat(),
        "abteilung": abteilung,
        "anzahl": len(items),
        "abwesenheiten": items,
    }
    if limit is not None:
        abw_payload["limit"] = limit
    return abw_payload


@router.get("/mitarbeiter/export")
@limiter.limit(RATE_LIMITS["export"])
async def export_mitarbeiter(
    request: Request,
    aktiv_nur: bool = Query(True),
    abteilung: Optional[str] = Query(None),
    current_user: TokenPayload = Depends(require_backoffice),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Bidirectional pull of employee master & department metadata without credentials."""
    scope = await resolve_department_scope(db, current_user)
    if abteilung is not None:
        assert_department_access(scope, target_abteilung=abteilung, for_write=False)

    kol_map = await _load_kolonne_map(db, tenant_id, scope)
    stmt = select(Mitarbeiter).where(Mitarbeiter.tenant_id == tenant_id)
    if aktiv_nur:
        stmt = stmt.where(Mitarbeiter.is_active.is_(True))
    stmt = stmt.order_by(Mitarbeiter.name)
    employees = list((await db.execute(stmt)).scalars().all())

    items: List[Dict[str, Any]] = []
    for emp in employees:
        if not _emp_allowed(scope, emp, kol_map, abteilung):
            continue
        items.append({
            "id": str(emp.id), "personalnummer": emp.personalnummer, "name": emp.name,
            "vorname": emp.vorname, "nachname": emp.nachname, "email": emp.email,
            "rolle": emp.rolle, "abteilung": emp.abteilung,
            "kolonne_id": str(emp.kolonne_id) if emp.kolonne_id else None,
            "qualifikation_id": str(emp.qualifikation_id) if emp.qualifikation_id else None,
            "employment_type": emp.employment_type, "ist_festgehalt": bool(emp.ist_festgehalt),
            "erfasst_eigene_zeit": bool(emp.erfasst_eigene_zeit), "is_active": bool(emp.is_active),
            "preferred_locale": emp.preferred_locale,
        })

    return {
        "api_version": "v1",
        "aktiv_nur": aktiv_nur,
        "abteilung": abteilung,
        "anzahl": len(items),
        "mitarbeiter": items,
    }


# =============================================================================
# WAVE 5: API-KEY-VERWALTUNG (/integrations/api-keys)
# =============================================================================


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    scope: Literal["read", "read_write", "admin"] = "read"
    gueltig_bis: Optional[datetime] = None


class ApiKeySummaryResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    prefix: str
    scope: Literal["read", "read_write", "admin"]
    erstellt_von: Optional[UUID] = None
    letzte_nutzung_am: Optional[datetime] = None
    gueltig_bis: Optional[datetime] = None
    is_active: bool
    created_at: datetime


class ApiKeyCreateResponse(ApiKeySummaryResponse):
    api_key: str


def _api_key_summary(tok: ApiToken) -> ApiKeySummaryResponse:
    return ApiKeySummaryResponse(
        id=tok.id,
        tenant_id=tok.tenant_id,
        name=tok.name,
        prefix=tok.prefix,
        scope=tok.scope,  # type: ignore[arg-type]
        erstellt_von=tok.erstellt_von,
        letzte_nutzung_am=tok.letzte_nutzung_am,
        gueltig_bis=tok.gueltig_bis,
        is_active=bool(tok.is_active),
        created_at=tok.created_at or datetime.now(timezone.utc),
    )


@router.get("/api-keys", response_model=List[ApiKeySummaryResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_api_keys(
    request: Request,
    include_inactive: bool = Query(False),
    current_user: TokenPayload = Depends(_require_api_key_manager),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet alle API-Schluessel des Mandanten (ohne Klartext-Schluessel/Hash)."""
    stmt = select(ApiToken).where(ApiToken.tenant_id == tenant_id)
    if not include_inactive:
        stmt = stmt.where(ApiToken.is_active.is_(True))
    rows = (await db.execute(stmt.order_by(ApiToken.created_at.desc()))).scalars().all()
    return [_api_key_summary(t) for t in rows]


@router.post("/api-keys", response_model=ApiKeyCreateResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_api_key(
    request: Request,
    data: ApiKeyCreateRequest,
    current_user: TokenPayload = Depends(_require_api_key_manager),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Erstellt einen neuen SHA-256 gehashten REST-API-Schluessel (Klartext wird einmalig angezeigt)."""
    raw_key = f"zr_{secrets.token_urlsafe(32)}"
    prefix = raw_key[:12]
    token_hash = hash_api_key(raw_key)

    tok = ApiToken(
        tenant_id=tenant_id,
        name=data.name.strip(),
        prefix=prefix,
        token_hash=token_hash,
        scope=data.scope,
        erstellt_von=current_user.user_id,
        gueltig_bis=data.gueltig_bis,
        is_active=True,
    )
    db.add(tok)
    await db.flush()

    after = {"name": tok.name, "prefix": tok.prefix, "scope": tok.scope}
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="create_api_key",
        entitaet_typ="api_token",
        entitaet_id=tok.id,
        neuer_wert=after,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="api_token",
        entity_id=tok.id,
        action="CREATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        after_dict=after,
    )
    await db.commit()
    summary = _api_key_summary(tok)
    return ApiKeyCreateResponse(**summary.model_dump(), api_key=raw_key)


@router.delete("/api-keys/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def revoke_api_key(
    request: Request,
    token_id: UUID,
    current_user: TokenPayload = Depends(_require_api_key_manager),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Widerruft einen API-Schluessel (Soft-Deaktivierung)."""
    tok = (
        await db.execute(
            select(ApiToken).where(
                ApiToken.tenant_id == tenant_id,
                ApiToken.id == token_id,
            )
        )
    ).scalar_one_or_none()
    if tok is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "API-Schluessel nicht gefunden")

    tok.is_active = False
    await db.flush()
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="revoke_api_key",
        entitaet_typ="api_token",
        entitaet_id=tok.id,
        alt_wert={"is_active": True},
        neuer_wert={"is_active": False},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="api_token",
        entity_id=tok.id,
        action="DEACTIVATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        before_dict={"is_active": True},
        after_dict={"is_active": False},
    )
    await db.commit()
    return None
