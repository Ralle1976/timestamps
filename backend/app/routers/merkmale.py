"""TimeStamps Backend - Flexible Merkmale (Custom Attributes) Router (Wave 5).

Mandantenspezifische Custom-Attribute fuer Mitarbeiter & Auftraege
(datentyp: text | boolean | select) mit Sichtbarkeitsstufen
(`team | backoffice | admin_lohn`) und DSGVO-Markierung.
"""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Literal, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    is_within_department_scope,
    load_scoped_user_ids,
    resolve_department_scope,
)
from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_tenant_admin,
)
from app.core.berechtigungen import resolve_berechtigungen
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.auftrag import Auftrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.wave5 import MerkmalDefinition, MerkmalWert
from app.repositories.audit_repo import AuditRepo
from app.services.audit_history_helper import actor_role_for, record_change_history

router = APIRouter(prefix="/merkmale", tags=["Merkmale"])

ZielTyp = Literal["mitarbeiter", "auftrag"]
MerkmalDatentyp = Literal["text", "boolean", "select"]
MerkmalSichtbarkeit = Literal["team", "backoffice", "admin_lohn"]

_SLUG_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def slugify_schluessel(bezeichnung: str) -> str:
    """Erzeugt einen deterministischen ASCII-Schluessel aus einer Bezeichnung."""
    txt = (bezeichnung or "").strip().lower()
    for src, dst in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        txt = txt.replace(src, dst)
    txt = re.sub(r"[^a-z0-9]+", "_", txt).strip("_")
    if not txt:
        return "merkmal"
    if not txt[0].isalpha():
        txt = f"m_{txt}"
    return txt[:64]


def _allowed_sichtbarkeiten(actor: Optional[Mitarbeiter]) -> tuple[str, ...]:
    if actor is None:
        return ("team",)
    rolle = (getattr(actor, "rolle", None) or "mitarbeiter").strip()
    perms = resolve_berechtigungen(actor)
    if rolle in ("admin", "sachbearbeiter_lohn", "pruefer_readonly") or perms.merkmale_verwalten:
        return ("team", "backoffice", "admin_lohn")
    if rolle in ("disponent", "projektleiter", "kolonnenführer"):
        return ("team", "backoffice")
    return ("team",)


async def _require_merkmale_verwalter(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if actor is None or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    rolle = getattr(actor, "rolle", None)
    if rolle == "pruefer_readonly":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Read-only role: writes are not permitted")
    if rolle == "admin" or resolve_berechtigungen(actor).merkmale_verwalten:
        return current_user
    # Fallback to standard admin requirement semantics
    return await require_tenant_admin(current_user=current_user)


def _strip_html(val: str) -> str:
    return re.sub(r"<[^>]+>", "", val).strip()


# =============================================================================
# SCHEMAS
# =============================================================================


class MerkmalDefinitionCreateRequest(BaseModel):
    ziel_typ: ZielTyp
    bezeichnung: str = Field(..., min_length=1, max_length=120)
    schluessel: Optional[str] = Field(None, max_length=64)
    datentyp: MerkmalDatentyp = "text"
    optionen: Optional[List[str]] = None
    ist_filterrelevant: bool = True
    vorne_anzeigen: bool = False
    sichtbarkeit: MerkmalSichtbarkeit = "backoffice"
    dsgvo_relevant: bool = False
    sortierung: int = Field(0, ge=0, le=10000)

    @field_validator("bezeichnung")
    @classmethod
    def _clean_bezeichnung(cls, v: str) -> str:
        cleaned = _strip_html(v)
        if not cleaned:
            raise ValueError("bezeichnung darf nicht leer sein")
        return cleaned

    @field_validator("schluessel")
    @classmethod
    def _clean_schluessel(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().lower()
        if not cleaned:
            return None
        if not _SLUG_PATTERN.match(cleaned):
            raise ValueError("schluessel muss ^[a-z][a-z0-9_]{0,63}$ entsprechen")
        return cleaned

    @model_validator(mode="after")
    def _validate_options(self) -> "MerkmalDefinitionCreateRequest":
        if self.datentyp == "select":
            opts = [
                _strip_html(o)
                for o in (self.optionen or [])
                if isinstance(o, str) and _strip_html(o)
            ]
            # dedupe preserving order
            opts = list(dict.fromkeys(opts))
            if not opts:
                raise ValueError("datentyp='select' erfordert mindestens eine Option")
            self.optionen = opts
        else:
            self.optionen = None
        if not self.schluessel:
            self.schluessel = slugify_schluessel(self.bezeichnung)
        return self


class MerkmalDefinitionUpdateRequest(BaseModel):
    bezeichnung: Optional[str] = Field(None, min_length=1, max_length=120)
    datentyp: Optional[MerkmalDatentyp] = None
    optionen: Optional[List[str]] = None
    ist_filterrelevant: Optional[bool] = None
    vorne_anzeigen: Optional[bool] = None
    sichtbarkeit: Optional[MerkmalSichtbarkeit] = None
    dsgvo_relevant: Optional[bool] = None
    sortierung: Optional[int] = Field(None, ge=0, le=10000)
    is_active: Optional[bool] = None

    @field_validator("bezeichnung")
    @classmethod
    def _clean_bezeichnung(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = _strip_html(v)
        if not cleaned:
            raise ValueError("bezeichnung darf nicht leer sein")
        return cleaned


class MerkmalDefinitionResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    ziel_typ: ZielTyp
    schluessel: str
    bezeichnung: str
    datentyp: MerkmalDatentyp
    optionen: Optional[List[str]] = None
    ist_filterrelevant: bool
    vorne_anzeigen: bool
    sichtbarkeit: MerkmalSichtbarkeit
    dsgvo_relevant: bool
    sortierung: int
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class MerkmalWertResponse(BaseModel):
    id: uuid.UUID
    definition_id: uuid.UUID
    schluessel: str
    bezeichnung: str
    datentyp: MerkmalDatentyp
    entitaet_typ: ZielTyp
    entitaet_id: uuid.UUID
    wert_text: Optional[str] = None
    wert_bool: Optional[bool] = None
    wert: Optional[Any] = None
    updated_at: Optional[datetime] = None


class MerkmalWerteBatchRequest(BaseModel):
    """Batch-Upsert {schluessel: wert} (unterstuetzt {'werte': {...}} oder direktes Dict)."""

    werte: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _unwrap_flat_dict(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "werte" in data and isinstance(data["werte"], dict) and len(data) == 1:
                return data
            return {"werte": data}
        return data


def _def_response(d: MerkmalDefinition) -> MerkmalDefinitionResponse:
    return MerkmalDefinitionResponse(
        id=d.id,
        tenant_id=d.tenant_id,
        ziel_typ=d.ziel_typ,  # type: ignore[arg-type]
        schluessel=d.schluessel,
        bezeichnung=d.bezeichnung,
        datentyp=d.datentyp,  # type: ignore[arg-type]
        optionen=list(d.optionen_json) if d.optionen_json is not None else None,
        ist_filterrelevant=bool(d.ist_filterrelevant),
        vorne_anzeigen=bool(d.vorne_anzeigen),
        sichtbarkeit=d.sichtbarkeit,  # type: ignore[arg-type]
        dsgvo_relevant=bool(d.dsgvo_relevant),
        sortierung=int(d.sortierung),
        is_active=bool(d.is_active),
        created_at=d.created_at,
        updated_at=d.updated_at,
    )


def _wert_response(w: MerkmalWert, defn: MerkmalDefinition) -> MerkmalWertResponse:
    wert: Any = w.wert_bool if defn.datentyp == "boolean" else w.wert_text
    return MerkmalWertResponse(
        id=w.id,
        definition_id=w.definition_id,
        schluessel=defn.schluessel,
        bezeichnung=defn.bezeichnung,
        datentyp=defn.datentyp,  # type: ignore[arg-type]
        entitaet_typ=w.entitaet_typ,  # type: ignore[arg-type]
        entitaet_id=w.entitaet_id,
        wert_text=w.wert_text,
        wert_bool=w.wert_bool,
        wert=wert,
        updated_at=w.updated_at,
    )


def _validate_merkmal_wert(defn: MerkmalDefinition, raw_val: Any) -> tuple[Optional[str], Optional[bool]]:
    """Validiert und normalisiert einen Merkmalwert nach datentyp/optionen."""
    if raw_val is None:
        return None, None
    if defn.datentyp == "boolean":
        if not isinstance(raw_val, bool):
            raise ValueError(f"Merkmal '{defn.schluessel}' erwartet einen booleschen Wert")
        return None, raw_val
    if defn.datentyp == "select":
        if not isinstance(raw_val, str):
            raise ValueError(f"Merkmal '{defn.schluessel}' erwartet einen Auswahlwert (Text)")
        cleaned = _strip_html(raw_val)
        allowed = list(defn.optionen_json or [])
        if cleaned not in allowed:
            raise ValueError(
                f"Ungueltige Option '{cleaned}' fuer Merkmal '{defn.schluessel}'"
            )
        return cleaned, None
    # datentyp == "text"
    if isinstance(raw_val, (bool, dict, list)):
        raise ValueError(f"Merkmal '{defn.schluessel}' erwartet einen Textwert")
    cleaned_txt = _strip_html(str(raw_val))
    return (cleaned_txt or None), None


# =============================================================================
# DEFINITIONEN CRUD
# =============================================================================


@router.get("/definitionen", response_model=List[MerkmalDefinitionResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_definitionen(
    request: Request,
    ziel_typ: Optional[ZielTyp] = Query(None),
    include_inactive: bool = Query(False),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet mandantenspezifische Merkmal-Definitionen (rollen-gescoped)."""
    allowed = _allowed_sichtbarkeiten(current_user.mitarbeiter)
    stmt = select(MerkmalDefinition).where(
        MerkmalDefinition.tenant_id == tenant_id,
        MerkmalDefinition.sichtbarkeit.in_(allowed),
    )
    if ziel_typ is not None:
        stmt = stmt.where(MerkmalDefinition.ziel_typ == ziel_typ)
    if not include_inactive:
        stmt = stmt.where(MerkmalDefinition.is_active.is_(True))
    stmt = stmt.order_by(MerkmalDefinition.sortierung.asc(), MerkmalDefinition.bezeichnung.asc())
    rows = (await db.execute(stmt)).scalars().all()
    return [_def_response(d) for d in rows]


@router.post(
    "/definitionen",
    response_model=MerkmalDefinitionResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def create_definition(
    request: Request,
    data: MerkmalDefinitionCreateRequest,
    current_user: TokenPayload = Depends(_require_merkmale_verwalter),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Legt eine neue Merkmal-Definition an (nur Admin / merkmale_verwalten)."""
    schluessel = data.schluessel or slugify_schluessel(data.bezeichnung)
    existing = (
        await db.execute(
            select(MerkmalDefinition.id).where(
                MerkmalDefinition.tenant_id == tenant_id,
                MerkmalDefinition.ziel_typ == data.ziel_typ,
                MerkmalDefinition.schluessel == schluessel,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Merkmal mit Schluessel '{schluessel}' existiert bereits fuer {data.ziel_typ}",
        )

    defn = MerkmalDefinition(
        tenant_id=tenant_id,
        ziel_typ=data.ziel_typ,
        schluessel=schluessel,
        bezeichnung=data.bezeichnung,
        datentyp=data.datentyp,
        optionen_json=data.optionen,
        ist_filterrelevant=data.ist_filterrelevant,
        vorne_anzeigen=data.vorne_anzeigen,
        sichtbarkeit=data.sichtbarkeit,
        dsgvo_relevant=data.dsgvo_relevant,
        sortierung=data.sortierung,
        is_active=True,
    )
    db.add(defn)
    await db.flush()

    after = {
        "ziel_typ": defn.ziel_typ,
        "schluessel": defn.schluessel,
        "bezeichnung": defn.bezeichnung,
        "datentyp": defn.datentyp,
        "optionen": defn.optionen_json,
        "sichtbarkeit": defn.sichtbarkeit,
        "dsgvo_relevant": defn.dsgvo_relevant,
    }
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="create_merkmal_definition",
        entitaet_typ="merkmal_definition",
        entitaet_id=defn.id,
        neuer_wert=after,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="merkmal_definition",
        entity_id=defn.id,
        action="CREATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        after_dict=after,
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Merkmal-Schluessel existiert bereits",
        ) from exc
    return _def_response(defn)


@router.patch("/definitionen/{definition_id}", response_model=MerkmalDefinitionResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_definition(
    request: Request,
    definition_id: uuid.UUID,
    data: MerkmalDefinitionUpdateRequest,
    current_user: TokenPayload = Depends(_require_merkmale_verwalter),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktualisiert eine Merkmal-Definition (nur Admin / merkmale_verwalten)."""
    defn = (
        await db.execute(
            select(MerkmalDefinition).where(
                MerkmalDefinition.tenant_id == tenant_id,
                MerkmalDefinition.id == definition_id,
            )
        )
    ).scalar_one_or_none()
    if defn is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Merkmal-Definition nicht gefunden")

    before = {
        "bezeichnung": defn.bezeichnung,
        "datentyp": defn.datentyp,
        "optionen": defn.optionen_json,
        "ist_filterrelevant": defn.ist_filterrelevant,
        "vorne_anzeigen": defn.vorne_anzeigen,
        "sichtbarkeit": defn.sichtbarkeit,
        "dsgvo_relevant": defn.dsgvo_relevant,
        "sortierung": defn.sortierung,
        "is_active": defn.is_active,
    }

    if data.bezeichnung is not None:
        defn.bezeichnung = data.bezeichnung
    if data.datentyp is not None:
        defn.datentyp = data.datentyp
    if data.optionen is not None:
        opts = [
            _strip_html(o)
            for o in data.optionen
            if isinstance(o, str) and _strip_html(o)
        ]
        defn.optionen_json = list(dict.fromkeys(opts))
    if defn.datentyp == "select":
        if not (defn.optionen_json or []):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="datentyp='select' erfordert mindestens eine Option",
            )
    else:
        defn.optionen_json = None

    if data.ist_filterrelevant is not None:
        defn.ist_filterrelevant = data.ist_filterrelevant
    if data.vorne_anzeigen is not None:
        defn.vorne_anzeigen = data.vorne_anzeigen
    if data.sichtbarkeit is not None:
        defn.sichtbarkeit = data.sichtbarkeit
    if data.dsgvo_relevant is not None:
        defn.dsgvo_relevant = data.dsgvo_relevant
    if data.sortierung is not None:
        defn.sortierung = data.sortierung
    if data.is_active is not None:
        defn.is_active = data.is_active

    await db.flush()
    after = {
        "bezeichnung": defn.bezeichnung,
        "datentyp": defn.datentyp,
        "optionen": defn.optionen_json,
        "ist_filterrelevant": defn.ist_filterrelevant,
        "vorne_anzeigen": defn.vorne_anzeigen,
        "sichtbarkeit": defn.sichtbarkeit,
        "dsgvo_relevant": defn.dsgvo_relevant,
        "sortierung": defn.sortierung,
        "is_active": defn.is_active,
    }
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="update_merkmal_definition",
        entitaet_typ="merkmal_definition",
        entitaet_id=defn.id,
        alt_wert=before,
        neuer_wert=after,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="merkmal_definition",
        entity_id=defn.id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        before_dict=before,
        after_dict=after,
    )
    await db.commit()
    return _def_response(defn)


# =============================================================================
# WERTE LESEN & BATCH-UPSERT
# =============================================================================


@router.get("/werte/{ziel_typ}", response_model=List[MerkmalWertResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_werte(
    request: Request,
    ziel_typ: ZielTyp,
    entitaet_id: Optional[uuid.UUID] = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liest Merkmalwerte fuer Mitarbeiter oder Auftraege (rollen-/scope-gefiltert)."""
    allowed = _allowed_sichtbarkeiten(current_user.mitarbeiter)
    allowed_user_ids: Optional[set[uuid.UUID]] = None

    if ziel_typ == "mitarbeiter":
        scope = await resolve_department_scope(db, current_user)
        perms = resolve_berechtigungen(current_user.mitarbeiter)
        if scope.is_self_only and perms.mitarbeiter_lesen == "keine":
            allowed_user_ids = {current_user.user_id}
        elif not scope.is_tenant_wide and perms.mitarbeiter_lesen != "alle":
            allowed_user_ids = await load_scoped_user_ids(db, scope)
            if allowed_user_ids is not None:
                allowed_user_ids.add(current_user.user_id)

        if entitaet_id is not None and allowed_user_ids is not None and entitaet_id not in allowed_user_ids:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Kein Zugriff auf Merkmale dieses Mitarbeiters",
            )

    stmt = (
        select(MerkmalWert, MerkmalDefinition)
        .join(MerkmalDefinition, MerkmalWert.definition_id == MerkmalDefinition.id)
        .where(
            MerkmalWert.tenant_id == tenant_id,
            MerkmalWert.entitaet_typ == ziel_typ,
            MerkmalDefinition.tenant_id == tenant_id,
            MerkmalDefinition.is_active.is_(True),
            MerkmalDefinition.sichtbarkeit.in_(allowed),
        )
    )
    if entitaet_id is not None:
        stmt = stmt.where(MerkmalWert.entitaet_id == entitaet_id)
    elif allowed_user_ids is not None:
        stmt = stmt.where(MerkmalWert.entitaet_id.in_(list(allowed_user_ids)))

    rows = (await db.execute(stmt.order_by(MerkmalDefinition.sortierung.asc()))).all()
    return [_wert_response(w, d) for w, d in rows]


@router.put("/werte/{ziel_typ}/{entitaet_id}", response_model=List[MerkmalWertResponse])
@limiter.limit(RATE_LIMITS["update"])
async def upsert_werte(
    request: Request,
    ziel_typ: ZielTyp,
    entitaet_id: uuid.UUID,
    data: MerkmalWerteBatchRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Batch-Upsert von Merkmalwerten {schluessel: wert} inkl. Typ-/Option-Pruefung."""
    actor = current_user.mitarbeiter
    rolle = getattr(actor, "rolle", None) if actor else None
    if rolle == "pruefer_readonly":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Read-only role: writes are not permitted")

    perms = resolve_berechtigungen(actor)
    can_write = (
        rolle == "admin"
        or perms.merkmale_verwalten
        or (ziel_typ == "mitarbeiter" and (perms.mitarbeiter_bearbeiten or rolle in ("disponent", "projektleiter", "sachbearbeiter_lohn")))
        or (ziel_typ == "auftrag" and (perms.auftraege_bearbeiten or rolle in ("disponent", "projektleiter")))
    )
    if not can_write:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Keine Berechtigung zum Bearbeiten von Merkmalwerten",
        )

    if ziel_typ == "mitarbeiter":
        target = (
            await db.execute(
                select(Mitarbeiter).where(
                    Mitarbeiter.tenant_id == tenant_id,
                    Mitarbeiter.id == entitaet_id,
                )
            )
        ).scalar_one_or_none()
        if target is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiter nicht gefunden")
        scope = await resolve_department_scope(db, current_user)
        if not scope.is_tenant_wide and not is_within_department_scope(
            scope,
            target_abteilung=getattr(target, "abteilung", None),
            target_kolonne_id=getattr(target, "kolonne_id", None),
            target_user_id=target.id,
            for_write=True,
        ):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Zugriff ausserhalb der eigenen Abteilung")
    else:
        target_order = (
            await db.execute(
                select(Auftrag).where(
                    Auftrag.tenant_id == tenant_id,
                    Auftrag.id == entitaet_id,
                )
            )
        ).scalar_one_or_none()
        if target_order is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Auftrag nicht gefunden")

    if not data.werte:
        return []

    allowed_sicht = _allowed_sichtbarkeiten(actor)
    defs = (
        await db.execute(
            select(MerkmalDefinition).where(
                MerkmalDefinition.tenant_id == tenant_id,
                MerkmalDefinition.ziel_typ == ziel_typ,
                MerkmalDefinition.is_active.is_(True),
                MerkmalDefinition.schluessel.in_(list(data.werte.keys())),
            )
        )
    ).scalars().all()
    def_by_key = {d.schluessel: d for d in defs}

    unknown = [k for k in data.werte.keys() if k not in def_by_key]
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unbekannte Merkmal-Schluessel: {', '.join(unknown)}",
        )
    for key, defn in def_by_key.items():
        if defn.sichtbarkeit not in allowed_sicht:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail=f"Keine Berechtigung fuer Merkmal '{key}' ({defn.sichtbarkeit})",
            )

    existing_rows = (
        await db.execute(
            select(MerkmalWert).where(
                MerkmalWert.tenant_id == tenant_id,
                MerkmalWert.entitaet_typ == ziel_typ,
                MerkmalWert.entitaet_id == entitaet_id,
                MerkmalWert.definition_id.in_([d.id for d in defs]),
            )
        )
    ).scalars().all()
    existing_by_def = {w.definition_id: w for w in existing_rows}

    before_map: Dict[str, Any] = {}
    after_map: Dict[str, Any] = {}
    out: List[MerkmalWertResponse] = []

    for key, raw_val in data.werte.items():
        defn = def_by_key[key]
        try:
            w_text, w_bool = _validate_merkmal_wert(defn, raw_val)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

        row = existing_by_def.get(defn.id)
        before_map[key] = (
            (row.wert_bool if defn.datentyp == "boolean" else row.wert_text)
            if row is not None
            else None
        )
        after_map[key] = w_bool if defn.datentyp == "boolean" else w_text

        if row is None:
            row = MerkmalWert(
                tenant_id=tenant_id,
                definition_id=defn.id,
                entitaet_typ=ziel_typ,
                entitaet_id=entitaet_id,
                wert_text=w_text,
                wert_bool=w_bool,
            )
            db.add(row)
        else:
            row.wert_text = w_text
            row.wert_bool = w_bool
            row.updated_at = datetime.now(timezone.utc)
        await db.flush()
        out.append(_wert_response(row, defn))

    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type=f"merkmal_werte_{ziel_typ}",
        entity_id=entitaet_id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        before_dict=before_map,
        after_dict=after_map,
    )
    await db.commit()
    return out
