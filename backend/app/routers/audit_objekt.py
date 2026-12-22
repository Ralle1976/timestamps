"""GoBD-Objekt-Historie („Wer hat das geaendert?") — MS3.

Ergaenzt den Audit-Router um die Detail-Sicht auf EIN Objekt (Zeiteintrag,
Korrekturantrag, Antrag, Mitarbeiter, ...). Die Hash-Chain-View liefert nur
`neuer_wert`; fuer die Diff-Darstellung im Viewer braucht es beide Werte.
Deshalb liest dieser Endpoint die append-only Tabelle direkt (SELECT ist
der App-Rolle erlaubt, UPDATE/DELETE nicht) und joint den Mitarbeiternamen.

Berechtigung: Mandanten-Admin (require_tenant_admin) — es ist die Sicht
auf personenbezogene Aenderungshistorie des gesamten Mandanten.
"""
from datetime import date, datetime, timedelta
import re
import uuid
from typing import Any, Dict, List, Literal, Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_user,
    require_audit_leser,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.utils.zeitfenster import normalize_audit_json_utc

BERLIN_TZ = ZoneInfo("Europe/Berlin")

router = APIRouter(prefix="/audit", tags=["Audit Log"])

# Nur bekannte Entitaetstypen sind abfragbar (kein Freitext in den Filter).
_ENTITAET_TYP_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,39}$")

AuditBereich = Literal[
    "zeiterfassung",
    "antraege",
    "kolonnen",
    "auftraege",
    "planung",
    "auswertung",
    "stundenzettel",
    "arbeitsunfaelle",
    "kiosk",
    "branchen",
    "einstellungen",
    "saetze",
]

BEREICH_TITEL: Dict[str, str] = {
    "zeiterfassung": "Zeiterfassung & Korrekturen",
    "antraege": "Anträge, Abwesenheit & Urlaub",
    "kolonnen": "Kolonnen & Zertifikate",
    "auftraege": "Aufträge & Leistungen",
    "planung": "Planungstafel & Schichtplan",
    "auswertung": "Auswertung, Monatsabschluss & Export",
    "stundenzettel": "Projekt-Stundenzettel",
    "arbeitsunfaelle": "Arbeitsunfälle (SGB VII §193)",
    "kiosk": "Kiosk-Terminal & Zugänge",
    "branchen": "Branche & Modul-Auswahl",
    "einstellungen": "Mandanten-Einstellungen & Sicherheit",
    "saetze": "Sätze, Tarifgruppen & Vier-Augen",
}

# Mapping: Bereich -> (Entitaetstypen, optionale Aktions-Einschraenkung)
BEREICH_REGELN: Dict[str, Tuple[Tuple[str, ...], Optional[Tuple[str, ...]]]] = {
    "zeiterfassung": (
        ("zeiteintrag", "zeitbuchung", "korrektur_antrag", "arbeitstag", "aussendienst_buchung", "regiebericht"),
        None,
    ),
    "antraege": (
        ("antrag", "abwesenheitsart", "betriebsferien", "urlaubskonto"),
        None,
    ),
    "kolonnen": (
        ("kolonne", "kolonne_mitglied", "mitarbeiter_zertifikat"),
        None,
    ),
    "auftraege": (
        ("auftrag", "auftrag_leistung"),
        None,
    ),
    "planung": (
        (
            "einsatz",
            "maschine",
            "maschinen_zeit",
            "monitor_geraet",
            "plan_einstellung",
            "plan_eintrag",
            "plan_serie",
            "ressource",
            "schicht_definition",
            "schicht_gruppe",
            "schicht_zuordnung",
            "schicht_zyklus",
            "arbeitszeitkalender",
            "feiertag",
        ),
        None,
    ),
    "auswertung": (
        ("analytics", "datev_upload", "export_batch", "lohnart_mapping", "monatsabschluss"),
        None,
    ),
    "stundenzettel": (("stundenzettel",), None),
    "arbeitsunfaelle": (("arbeitsunfall",), None),
    "kiosk": (("kiosk_zugang",), None),
    "branchen": (
        ("tenant_settings",),
        ("branchen_preset_gesetzt", "branchen_flags_gesetzt", "aussendienst_flag_update"),
    ),
    "einstellungen": (
        ("tenant_settings", "mitarbeiter", "deletion_requests", "data_breach", "hinweis", "security_incident"),
        None,
    ),
    "saetze": (
        (
            "qualifikation",
            "mitarbeiter_stundensatz",
            "qualifikation_satz",
            "zuschlag",
            "verrechnungssatz",
            "tarifgruppe",
            "vier_augen_freigabe",
        ),
        None,
    ),
}


class AuditLogDetail(BaseModel):
    """Ein Audit-Eintrag MIT Alt-Wert (Objekt-Historie)."""

    id: uuid.UUID
    sequence_number: Optional[int] = None
    aktion: str
    entitaet_typ: str
    entitaet_id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    user_name: Optional[str] = None
    timestamp: datetime
    alt_wert: Optional[dict] = None
    neuer_wert: Optional[dict] = None
    previous_hash: Optional[str] = None
    current_hash: Optional[str] = None
    hash_version: Optional[int] = None
    ip_adresse: Optional[str] = None


class ObjektHistorieResponse(BaseModel):
    """Antwort der Objekt-Historie inkl. Zaehler fuer die UI."""

    entitaet_typ: str
    entitaet_id: uuid.UUID
    gesamt: int
    items: List[AuditLogDetail]


@router.get("/objekt/{entitaet_typ}/{entitaet_id}", response_model=ObjektHistorieResponse)
@limiter.limit(RATE_LIMITS["audit"])
async def objekt_historie(
    request: Request,
    entitaet_typ: str,
    entitaet_id: uuid.UUID,
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_audit_leser),
):
    """Vollstaendige Aenderungshistorie eines Objekts (neueste zuerst).

    Zeigt je Eintrag: Aktion, Bearbeiter (Name), Zeitpunkt, Alt- und Neuwert
    sowie die Hash-Chain-Verknuepfung (Manipulationsnachweis).
    """
    if not _ENTITAET_TYP_PATTERN.match(entitaet_typ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Ungueltiger Entitaetstyp",
        )
    tenant_id = current_user.tenant_id

    result = await db.execute(
        text(
            """
            SELECT
                a.id,
                a.sequence_number,
                a.aktion,
                a.entitaet_typ,
                a.entitaet_id,
                a.user_id,
                m.name AS user_name,
                a."timestamp",
                a.alt_wert,
                a.neuer_wert,
                a.previous_hash,
                a.current_hash,
                a.hash_version,
                a.ip_adresse
            FROM audit_log a
            LEFT JOIN mitarbeiter m ON m.id = a.user_id AND m.tenant_id = a.tenant_id
            WHERE a.tenant_id = :tenant_id
              AND a.entitaet_typ = :entitaet_typ
              AND a.entitaet_id = :entitaet_id
            ORDER BY a."timestamp" DESC, a.id DESC
            LIMIT :limit
            """
        ),
        {
            "tenant_id": tenant_id,
            "entitaet_typ": entitaet_typ,
            "entitaet_id": entitaet_id,
            "limit": limit,
        },
    )
    rows = result.mappings().all()

    items = _rows_to_details(rows)

    return ObjektHistorieResponse(
        entitaet_typ=entitaet_typ,
        entitaet_id=entitaet_id,
        gesamt=len(items),
        items=items,
    )


class BereichsHistorieResponse(BaseModel):
    """Bereichsbezogene Aenderungshistorie fuer Modul-Ansichten."""

    bereich: str
    titel: str
    nur_eigene: bool
    gesamt: int
    items: List[AuditLogDetail]


def _rows_to_details(rows) -> List[AuditLogDetail]:
    return [
        AuditLogDetail(
            id=row["id"],
            sequence_number=row["sequence_number"],
            aktion=row["aktion"],
            entitaet_typ=row["entitaet_typ"],
            entitaet_id=row["entitaet_id"],
            user_id=row["user_id"],
            user_name=row["user_name"],
            timestamp=row["timestamp"],
            alt_wert=normalize_audit_json_utc(row["alt_wert"]),
            neuer_wert=normalize_audit_json_utc(row["neuer_wert"]),
            previous_hash=row["previous_hash"],
            current_hash=row["current_hash"],
            hash_version=row["hash_version"],
            ip_adresse=str(row["ip_adresse"]) if row["ip_adresse"] else None,
        )
        for row in rows
    ]


@router.get("/bereich/{bereich}", response_model=BereichsHistorieResponse)
@limiter.limit(RATE_LIMITS["audit"])
async def bereichs_historie(
    request: Request,
    bereich: AuditBereich,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Aenderungshistorie fuer einen konkreten Fachbereich (neueste zuerst).

    Mandanten-Admins sehen den gesamten Bereich im Mandanten; alle anderen
    Rollen sehen ausschliesslich ihre eigenen ausgeloesten Aenderungen
    (kein fremder Personenbezug).
    """
    typen, aktionen = BEREICH_REGELN[bereich]
    ist_admin = getattr(current_user.mitarbeiter, "rolle", None) == "admin"
    nur_eigene = not ist_admin

    klauseln = [
        "a.tenant_id = :tenant_id",
        "a.entitaet_typ IN :typen",
    ]
    params: Dict[str, object] = {
        "tenant_id": current_user.tenant_id,
        "typen": list(typen),
        "limit": limit,
    }
    bind_params = [bindparam("typen", expanding=True)]

    if aktionen:
        klauseln.append("a.aktion IN :aktionen")
        params["aktionen"] = list(aktionen)
        bind_params.append(bindparam("aktionen", expanding=True))

    if nur_eigene:
        klauseln.append("a.user_id = :user_id")
        params["user_id"] = current_user.user_id

    sql = f"""
        SELECT
            a.id,
            a.sequence_number,
            a.aktion,
            a.entitaet_typ,
            a.entitaet_id,
            a.user_id,
            m.name AS user_name,
            a."timestamp",
            a.alt_wert,
            a.neuer_wert,
            a.previous_hash,
            a.current_hash,
            a.hash_version,
            a.ip_adresse
        FROM audit_log a
        LEFT JOIN mitarbeiter m ON m.id = a.user_id AND m.tenant_id = a.tenant_id
        WHERE {' AND '.join(klauseln)}
        ORDER BY a."timestamp" DESC, a.id DESC
        LIMIT :limit
    """
    stmt = text(sql).bindparams(*bind_params)
    result = await db.execute(stmt, params)
    items = _rows_to_details(result.mappings().all())

    return BereichsHistorieResponse(
        bereich=bereich,
        titel=BEREICH_TITEL[bereich],
        nur_eigene=nur_eigene,
        gesamt=len(items),
        items=items,
    )


class AuditSucheEintrag(BaseModel):
    quelle: str
    id: uuid.UUID
    sequence_number: Optional[int] = None
    zeitpunkt: datetime
    entitaet_typ: str
    entitaet_id: str
    aktion: str
    user_id: Optional[uuid.UUID] = None
    user_name: Optional[str] = None
    grund: Optional[str] = None
    alt_wert: Optional[Dict[str, Any]] = None
    neuer_wert: Optional[Dict[str, Any]] = None
    changed_fields: List[str] = []


class AuditSucheResponse(BaseModel):
    gesamt: int
    von: Optional[date] = None
    bis: Optional[date] = None
    items: List[AuditSucheEintrag]


@router.get("/suche", response_model=AuditSucheResponse)
@limiter.limit(RATE_LIMITS["audit"])
async def audit_suche(
    request: Request,
    von: Optional[date] = Query(None, description="Startdatum (Europe/Berlin)"),
    bis: Optional[date] = Query(None, description="Enddatum (Europe/Berlin)"),
    entitaet_typ: Optional[str] = Query(None, description="z.B. zeitmodell, zeiteintrag, mitarbeiter"),
    aktion: Optional[str] = Query(None, description="Teilstring der Aktion"),
    user_id: Optional[uuid.UUID] = Query(None, description="Filter nach Bearbeiter-ID"),
    q: Optional[str] = Query(None, max_length=120, description="Freitextsuche in Aktion, Name, Diff"),
    limit: int = Query(default=100, ge=1, le=300),
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(require_audit_leser),
):
    """Zeitbereichs- und Ereignissuche ueber Audit-Log + Change-History (inkl. Zeitmodell-/Satz-Aenderungen)."""
    if entitaet_typ is not None and not _ENTITAET_TYP_PATTERN.match(entitaet_typ):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Ungueltiger Entitaetstyp")
    if von and bis and bis < von:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bis liegt vor von")

    tenant_id = current_user.tenant_id
    von_utc = datetime.combine(von, datetime.min.time(), tzinfo=BERLIN_TZ) if von else None
    bis_utc = datetime.combine(bis + timedelta(days=1), datetime.min.time(), tzinfo=BERLIN_TZ) if bis else None

    clauses_a = ["a.tenant_id = :tenant_id"]
    clauses_h = ["h.tenant_id = :tenant_id"]
    params: Dict[str, Any] = {"tenant_id": tenant_id, "limit": limit}

    if von_utc is not None:
        clauses_a.append('a."timestamp" >= :von_utc')
        clauses_h.append("h.changed_at_utc >= :von_utc")
        params["von_utc"] = von_utc
    if bis_utc is not None:
        clauses_a.append('a."timestamp" < :bis_utc')
        clauses_h.append("h.changed_at_utc < :bis_utc")
        params["bis_utc"] = bis_utc
    if entitaet_typ:
        clauses_a.append("a.entitaet_typ = :entitaet_typ")
        clauses_h.append("h.entity_type = :entitaet_typ")
        params["entitaet_typ"] = entitaet_typ
    if aktion:
        clauses_a.append("LOWER(a.aktion) LIKE :aktion_pat")
        clauses_h.append("LOWER(h.action) LIKE :aktion_pat")
        params["aktion_pat"] = f"%{aktion.strip().lower()}%"
    if user_id is not None:
        clauses_a.append("a.user_id = :user_id")
        clauses_h.append("h.actor_user_id = :user_id")
        params["user_id"] = user_id
    if q and q.strip():
        params["q_pat"] = f"%{q.strip().lower()}%"
        clauses_a.append(
            "(LOWER(a.aktion) LIKE :q_pat OR LOWER(a.entitaet_typ) LIKE :q_pat "
            "OR LOWER(COALESCE(m.name, '')) LIKE :q_pat "
            "OR LOWER(COALESCE(a.alt_wert::text, '')) LIKE :q_pat "
            "OR LOWER(COALESCE(a.neuer_wert::text, '')) LIKE :q_pat)"
        )
        clauses_h.append(
            "(LOWER(h.action) LIKE :q_pat OR LOWER(h.entity_type) LIKE :q_pat "
            "OR LOWER(COALESCE(m.name, '')) LIKE :q_pat "
            "OR LOWER(COALESCE(h.reason, '')) LIKE :q_pat "
            "OR LOWER(COALESCE(h.before_json::text, '')) LIKE :q_pat "
            "OR LOWER(COALESCE(h.after_json::text, '')) LIKE :q_pat)"
        )

    rows_a = (
        await db.execute(
            text(
                f"""
                SELECT a.id, a.sequence_number, a."timestamp" AS zeitpunkt, a.entitaet_typ,
                       a.entitaet_id::text AS entitaet_id, a.aktion, a.user_id,
                       m.name AS user_name, a.alt_wert, a.neuer_wert
                FROM audit_log a
                LEFT JOIN mitarbeiter m ON m.id = a.user_id AND m.tenant_id = a.tenant_id
                WHERE {' AND '.join(clauses_a)}
                ORDER BY a."timestamp" DESC, a.sequence_number DESC
                LIMIT :limit
                """
            ),
            params,
        )
    ).mappings().all()

    rows_h = (
        await db.execute(
            text(
                f"""
                SELECT h.id, h.changed_at_utc AS zeitpunkt, h.entity_type AS entitaet_typ,
                       h.entity_id AS entitaet_id, h.action AS aktion, h.actor_user_id AS user_id,
                       m.name AS user_name, h.reason AS grund, h.before_json AS alt_wert,
                       h.after_json AS neuer_wert, h.changed_fields
                FROM audit_change_history h
                LEFT JOIN mitarbeiter m ON m.id = h.actor_user_id AND m.tenant_id = h.tenant_id
                WHERE {' AND '.join(clauses_h)}
                ORDER BY h.changed_at_utc DESC
                LIMIT :limit
                """
            ),
            params,
        )
    ).mappings().all()

    items: List[AuditSucheEintrag] = []
    for r in rows_a:
        items.append(
            AuditSucheEintrag(
                quelle="audit_log",
                id=r["id"],
                sequence_number=r["sequence_number"],
                zeitpunkt=r["zeitpunkt"],
                entitaet_typ=r["entitaet_typ"],
                entitaet_id=r["entitaet_id"],
                aktion=r["aktion"],
                user_id=r["user_id"],
                user_name=r["user_name"],
                alt_wert=normalize_audit_json_utc(r["alt_wert"]),
                neuer_wert=normalize_audit_json_utc(r["neuer_wert"]),
            )
        )
    for r in rows_h:
        items.append(
            AuditSucheEintrag(
                quelle="change_history",
                id=r["id"],
                zeitpunkt=r["zeitpunkt"],
                entitaet_typ=r["entitaet_typ"],
                entitaet_id=r["entitaet_id"],
                aktion=r["aktion"],
                user_id=r["user_id"],
                user_name=r["user_name"],
                grund=r["grund"],
                alt_wert=normalize_audit_json_utc(r["alt_wert"]),
                neuer_wert=normalize_audit_json_utc(r["neuer_wert"]),
                changed_fields=list(r["changed_fields"] or []),
            )
        )
    items.sort(key=lambda x: x.zeitpunkt, reverse=True)
    items = items[:limit]
    return AuditSucheResponse(gesamt=len(items), von=von, bis=bis, items=items)
