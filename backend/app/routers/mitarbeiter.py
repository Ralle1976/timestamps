"""TimeStamps Backend - Mitarbeiter- & Rollenverwaltung Router.

Ermoeglicht Administratoren die vollstaendige Verwaltung von Mitarbeitern,
Rollen (`admin`, `kolonnenführer`, `mitarbeiter`, `disponent`, `projektleiter`,
`sachbearbeiter_lohn`, `pruefer_readonly`) sowie der Kolonnen-Zuweisung direkt
ueber die UI — strikt DSGVO-/GoBD-konform ohne Rueckgabe von Secrets oder
sensiblen Steuer-/SV-Nummern in Listenansichten.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    load_allowed_kolonne_ids,
    load_scoped_user_ids,
    resolve_department_scope,
)
from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_tenant_admin,
)
from app.core.berechtigungen import (
    resolve_berechtigungen,
    validate_berechtigungen_override,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.security import hash_password
from app.db.database import get_db
from app.models import auth_schemas
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation
from app.models.rollen import ist_backoffice_rolle
from app.models.wave5 import MitarbeiterHistorie
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.audit_repo import AuditRepo
from app.repositories.kolonne_repo import KolonneRepo
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.mitarbeiter_kolonne import assert_kolonne_im_mandanten, sync_kolonne_membership
from app.services.mitarbeiter_foto_service import (
    delete_mitarbeiter_foto_file,
    load_mitarbeiter_foto,
    save_mitarbeiter_foto,
)
from app.services.urlaubskonto_fenster_service import (
    audit_werte,
    fenster_aus_stammsatz_uebernehmen,
    fenster_ist_umgekehrt,
    letzte_rueckkehr,
)

router = APIRouter(prefix="/mitarbeiter", tags=["Mitarbeiter"])

_ERLAUBTE_ROLLEN = frozenset(
    {
        "admin",
        "kolonnenführer",
        "mitarbeiter",
        "disponent",
        "projektleiter",
        "sachbearbeiter_lohn",
        "pruefer_readonly",
    }
)
_READ_ROLES = frozenset(
    {
        "admin",
        "disponent",
        "projektleiter",
        "kolonnenführer",
        "sachbearbeiter_lohn",
        "pruefer_readonly",
    }
)
_PRIVATE_CONTACT_ROLES = frozenset({"admin", "sachbearbeiter_lohn"})

_ERLAUBTE_ERFASSUNGSMODI = {
    "kommen_gehen",
    "auftragsbezogen",
    "kolonne",
    "multikolonne",
}


async def _require_mitarbeiter_bearbeiter(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if actor is None or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    rolle = getattr(actor, "rolle", None)
    if rolle == "pruefer_readonly":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Read-only role: writes are not permitted",
        )
    if rolle == "admin" or resolve_berechtigungen(actor).mitarbeiter_bearbeiten:
        return current_user
    return await require_tenant_admin(current_user=current_user)


def _assert_admin_fuer_rolle_und_rechte(
    current_user: TokenPayload, *, hat_rolle_oder_rechte: bool
) -> None:
    """Delegated editors may update master data, never roles or permission overrides (#304)."""
    if not hat_rolle_oder_rechte:
        return
    actor_role = getattr(getattr(current_user, "mitarbeiter", None), "rolle", None)
    if actor_role != "admin":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Rolle und Berechtigungen duerfen nur von Administratoren geaendert werden",
        )


class MitarbeiterSummaryResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    vorname: Optional[str] = None
    nachname: Optional[str] = None
    namenskuerzel: Optional[str] = None
    personalnummer: Optional[str] = None
    abteilung: Optional[str] = None
    stammabteilung: Optional[str] = None
    qualifikation_id: Optional[uuid.UUID] = None
    telefon: Optional[str] = None
    eintrittsdatum: Optional[date] = None
    austrittsdatum: Optional[date] = None
    email_privat: Optional[str] = None
    telefon_privat: Optional[str] = None
    rolle: str
    kolonne_id: Optional[uuid.UUID] = None
    erfasst_eigene_zeit: bool
    erfassungsmodus: str = "kommen_gehen"
    berechtigungen_json: Optional[Dict[str, Any]] = None
    effektive_berechtigungen: Optional[Dict[str, Any]] = None
    hat_foto: bool = False
    foto_einwilligung_am: Optional[datetime] = None
    is_active: bool
    created_at: Optional[datetime] = None


class MitarbeiterCreateRequest(BaseModel):
    vorname: str = Field(..., min_length=1, max_length=80)
    nachname: str = Field(..., min_length=1, max_length=80)
    email: EmailStr
    password: auth_schemas.GueltigesPasswort
    rolle: str = Field("mitarbeiter")
    kolonne_id: Optional[uuid.UUID] = None
    qualifikation_id: Optional[uuid.UUID] = None
    namenskuerzel: Optional[str] = Field(None, max_length=20)
    personalnummer: Optional[str] = Field(None, max_length=40)
    abteilung: Optional[str] = Field(None, max_length=80)
    stammabteilung: Optional[str] = Field(None, max_length=80)
    telefon: Optional[str] = Field(None, max_length=40)
    eintrittsdatum: Optional[date] = None
    austrittsdatum: Optional[date] = None
    email_privat: Optional[EmailStr] = None
    telefon_privat: Optional[str] = Field(None, max_length=40)
    erfasst_eigene_zeit: bool = True
    erfassungsmodus: Optional[str] = None
    berechtigungen_json: Optional[Dict[str, Any]] = None
    zeitmodell_id: Optional[uuid.UUID] = None
    zeitmodell_gueltig_ab: Optional[date] = None

    @field_validator("rolle")
    @classmethod
    def _check_rolle(cls, v: str) -> str:
        val = (v or "").strip()
        if val not in _ERLAUBTE_ROLLEN:
            raise ValueError(f"Ungueltige Rolle: {val}")
        return val

    @field_validator("erfassungsmodus")
    @classmethod
    def _check_create_modus(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        if val not in _ERLAUBTE_ERFASSUNGSMODI:
            raise ValueError(f"Ungueltiger Erfassungsmodus: {val}")
        return val

    @field_validator("berechtigungen_json")
    @classmethod
    def _check_berechtigungen(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return validate_berechtigungen_override(v)

    @model_validator(mode="after")
    def _check_dates(self) -> "MitarbeiterCreateRequest":
        if (
            self.eintrittsdatum is not None
            and self.austrittsdatum is not None
            and self.austrittsdatum < self.eintrittsdatum
        ):
            raise ValueError("austrittsdatum liegt vor eintrittsdatum")
        return self


class MitarbeiterUpdateRequest(BaseModel):
    vorname: Optional[str] = Field(None, min_length=1, max_length=80)
    nachname: Optional[str] = Field(None, min_length=1, max_length=80)
    namenskuerzel: Optional[str] = Field(None, max_length=20)
    rolle: Optional[str] = None
    kolonne_id: Optional[uuid.UUID] = None
    clear_kolonne: bool = False
    qualifikation_id: Optional[uuid.UUID] = None
    clear_qualifikation: bool = False
    personalnummer: Optional[str] = Field(None, max_length=40)
    abteilung: Optional[str] = Field(None, max_length=80)
    stammabteilung: Optional[str] = Field(None, max_length=80)
    telefon: Optional[str] = Field(None, max_length=40)
    eintrittsdatum: Optional[date] = None
    austrittsdatum: Optional[date] = None
    email_privat: Optional[EmailStr] = None
    telefon_privat: Optional[str] = Field(None, max_length=40)
    erfasst_eigene_zeit: Optional[bool] = None
    erfassungsmodus: Optional[str] = None
    berechtigungen_json: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None

    @field_validator("rolle")
    @classmethod
    def _check_rolle(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        if val not in _ERLAUBTE_ROLLEN:
            raise ValueError(f"Ungueltige Rolle: {val}")
        return val

    @field_validator("erfassungsmodus")
    @classmethod
    def _check_update_modus(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        if val not in _ERLAUBTE_ERFASSUNGSMODI:
            raise ValueError(f"Ungueltiger Erfassungsmodus: {val}")
        return val

    @field_validator("berechtigungen_json")
    @classmethod
    def _check_berechtigungen(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return validate_berechtigungen_override(v)


class VoraussetzungenResponse(BaseModel):
    zeitmodelle_count: int
    qualifikationen_count: int
    kolonnen_count: int
    abteilungen: List[str]
    bereit: bool


class MitarbeiterHistorieResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    mitarbeiter_id: uuid.UUID
    kategorie: str
    aktion: str
    alter_wert: Optional[str] = None
    neuer_wert: Optional[str] = None
    gueltig_ab: Optional[date] = None
    gueltig_bis: Optional[date] = None
    grund: Optional[str] = None
    actor_user_id: Optional[uuid.UUID] = None
    created_at: Optional[datetime] = None


class BerechtigungenUpdateRequest(BaseModel):
    berechtigungen_json: Optional[Dict[str, Any]] = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_body(cls, data: Any) -> Any:
        if isinstance(data, dict) and "berechtigungen_json" not in data:
            return {"berechtigungen_json": data or None}
        return data

    @field_validator("berechtigungen_json")
    @classmethod
    def _check_override(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return validate_berechtigungen_override(v)


def _to_response(
    m: Mitarbeiter,
    *,
    actor_role: Optional[str] = None,
) -> MitarbeiterSummaryResponse:
    show_private = actor_role in _PRIVATE_CONTACT_ROLES
    perms = resolve_berechtigungen(m).model_dump()
    return MitarbeiterSummaryResponse(
        id=m.id,
        email=m.email,
        name=m.name,
        vorname=m.vorname,
        nachname=m.nachname,
        namenskuerzel=getattr(m, "namenskuerzel", None),
        personalnummer=m.personalnummer,
        abteilung=m.abteilung,
        stammabteilung=getattr(m, "stammabteilung", None),
        qualifikation_id=getattr(m, "qualifikation_id", None),
        telefon=getattr(m, "telefon", None),
        eintrittsdatum=getattr(m, "eintrittsdatum", None),
        austrittsdatum=getattr(m, "austrittsdatum", None),
        email_privat=getattr(m, "email_privat", None) if show_private else None,
        telefon_privat=getattr(m, "telefon_privat", None) if show_private else None,
        rolle=m.rolle or "mitarbeiter",
        kolonne_id=m.kolonne_id,
        erfasst_eigene_zeit=bool(m.erfasst_eigene_zeit),
        erfassungsmodus=getattr(m, "erfassungsmodus", "kommen_gehen") or "kommen_gehen",
        berechtigungen_json=getattr(m, "berechtigungen_json", None),
        effektive_berechtigungen=perms,
        hat_foto=bool(getattr(m, "foto_storage_key", None)),
        foto_einwilligung_am=getattr(m, "foto_einwilligung_am", None),
        is_active=bool(m.is_active),
        created_at=m.created_at,
    )


def _historie_response(h: MitarbeiterHistorie) -> MitarbeiterHistorieResponse:
    return MitarbeiterHistorieResponse(
        id=h.id,
        tenant_id=h.tenant_id,
        mitarbeiter_id=h.mitarbeiter_id,
        kategorie=h.kategorie,
        aktion=h.aktion,
        alter_wert=h.alter_wert,
        neuer_wert=h.neuer_wert,
        gueltig_ab=h.gueltig_ab,
        gueltig_bis=h.gueltig_bis,
        grund=h.grund,
        actor_user_id=h.actor_user_id,
        created_at=h.created_at,
    )


def _clean_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


@router.get("/voraussetzungen", response_model=VoraussetzungenResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_voraussetzungen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Prueft Mandanten-Voraussetzungen fuer Mitarbeiter-Anlage (Zeitmodelle, Qualifikationen, Kolonnen)."""
    zm_count = (
        await db.execute(
            select(func.count(Zeitmodell.id)).where(
                Zeitmodell.tenant_id == tenant_id,
                Zeitmodell.is_active.is_(True),
            )
        )
    ).scalar() or 0
    qual_count = (
        await db.execute(
            select(func.count(Qualifikation.id)).where(
                Qualifikation.tenant_id == tenant_id,
                Qualifikation.is_active.is_(True),
            )
        )
    ).scalar() or 0
    kol_count = (
        await db.execute(
            select(func.count(Kolonne.id)).where(
                Kolonne.tenant_id == tenant_id,
                Kolonne.is_active.is_(True),
            )
        )
    ).scalar() or 0
    abt_rows = (
        await db.execute(
            select(Mitarbeiter.abteilung, Mitarbeiter.stammabteilung).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.is_active.is_(True),
            )
        )
    ).all()
    abteilungen_set = {
        val.strip()
        for row in abt_rows
        for val in row
        if isinstance(val, str) and val.strip()
    }
    return VoraussetzungenResponse(
        zeitmodelle_count=int(zm_count),
        qualifikationen_count=int(qual_count),
        kolonnen_count=int(kol_count),
        abteilungen=sorted(abteilungen_set),
        bereit=int(zm_count) > 0,
    )


@router.get("", response_model=List[MitarbeiterSummaryResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_mitarbeiter(
    request: Request,
    include_inactive: bool = Query(False),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet Mitarbeiter des Mandanten (Rollen-/Abteilungs-/Berechtigungs-gescoped)."""
    actor = current_user.mitarbeiter
    actor_role = actor.rolle if actor else None
    perms = resolve_berechtigungen(actor)
    if actor is None or not actor.is_active or (
        actor_role not in _READ_ROLES and perms.mitarbeiter_lesen == "keine"
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Zugriff auf Mitarbeiterliste erfordert eine Fuehrungs- oder Verwaltungsrolle",
        )
    if perms.mitarbeiter_lesen == "keine":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Berechtigung mitarbeiter_lesen verweigert Zugriff",
        )

    stmt = select(Mitarbeiter).where(Mitarbeiter.tenant_id == tenant_id)
    if not include_inactive:
        stmt = stmt.where(Mitarbeiter.is_active.is_(True))

    scope = await resolve_department_scope(db, current_user)
    if perms.mitarbeiter_lesen == "alle":
        pass
    elif perms.mitarbeiter_lesen == "kolonne":
        allowed_kols = await load_allowed_kolonne_ids(db, scope, actor.kolonne_id)
        if allowed_kols is not None:
            stmt = stmt.where(
                or_(
                    Mitarbeiter.kolonne_id.in_(allowed_kols),
                    Mitarbeiter.id == current_user.user_id,
                )
            )
    elif perms.mitarbeiter_lesen == "abteilung" and not scope.is_tenant_wide:
        allowed_ids = await load_scoped_user_ids(db, scope)
        if allowed_ids is not None:
            stmt = stmt.where(
                Mitarbeiter.id.in_(list(allowed_ids | {current_user.user_id}))
            )

    rows = (await db.execute(stmt.order_by(Mitarbeiter.name.asc()))).scalars().all()
    return [_to_response(m, actor_role=actor_role) for m in rows]


@router.post("", response_model=MitarbeiterSummaryResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_mitarbeiter(
    request: Request,
    data: MitarbeiterCreateRequest,
    current_user: TokenPayload = Depends(_require_mitarbeiter_bearbeiter),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Legt einen neuen Mitarbeiter samt Rolle, Stammdaten, optionaler Kolonne & Zeitmodell an."""
    _assert_admin_fuer_rolle_und_rechte(
        current_user,
        hat_rolle_oder_rechte=(
            data.rolle != "mitarbeiter"
            or (
                "berechtigungen_json" in data.model_fields_set
                and data.berechtigungen_json is not None
            )
        ),
    )
    email_norm = str(data.email).strip().lower()
    duplicate = (
        await db.execute(select(Mitarbeiter.id).where(Mitarbeiter.email == email_norm))
    ).scalar_one_or_none()
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Ein Konto mit dieser E-Mail-Adresse existiert bereits.",
        )

    # The row is flushed before the membership sync looks at the crew: an
    # unknown or nil id would fail at the foreign key, with a 500.
    if data.kolonne_id is not None:
        await assert_kolonne_im_mandanten(db, tenant_id=tenant_id, kolonne_id=data.kolonne_id)

    if data.qualifikation_id is not None:
        qual = (
            await db.execute(
                select(Qualifikation.id).where(
                    Qualifikation.tenant_id == tenant_id,
                    Qualifikation.id == data.qualifikation_id,
                )
            )
        ).scalar_one_or_none()
        if qual is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Qualifikation gehoert nicht zum eigenen Mandanten",
            )

    if data.zeitmodell_id is not None:
        zm = (
            await db.execute(
                select(Zeitmodell).where(
                    Zeitmodell.tenant_id == tenant_id,
                    Zeitmodell.id == data.zeitmodell_id,
                    Zeitmodell.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if zm is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Aktives Zeitmodell gehoert nicht zum eigenen Mandanten",
            )

    darf_selbst = False if ist_backoffice_rolle(data.rolle) else bool(data.erfasst_eigene_zeit)
    gewuenschter_modus = data.erfassungsmodus or (
        "kolonne" if data.rolle == "kolonnenführer" else "kommen_gehen"
    )
    if gewuenschter_modus in ("kolonne", "multikolonne") and data.rolle not in (
        "kolonnenführer",
        "admin",
        "disponent",
        "projektleiter",
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kolonne oder Multikolonne erfordert die Rolle Kolonnenführer.",
        )
    full_name = f"{data.vorname.strip()} {data.nachname.strip()}".strip()
    emp = Mitarbeiter(
        tenant_id=tenant_id,
        kolonne_id=data.kolonne_id,
        qualifikation_id=data.qualifikation_id,
        email=email_norm,
        email_privat=str(data.email_privat).strip().lower() if data.email_privat else None,
        telefon=_clean_opt(data.telefon),
        telefon_privat=_clean_opt(data.telefon_privat),
        name=full_name,
        vorname=data.vorname.strip(),
        nachname=data.nachname.strip(),
        namenskuerzel=_clean_opt(data.namenskuerzel),
        personalnummer=_clean_opt(data.personalnummer),
        abteilung=_clean_opt(data.abteilung),
        stammabteilung=_clean_opt(data.stammabteilung) or _clean_opt(data.abteilung),
        eintrittsdatum=data.eintrittsdatum,
        austrittsdatum=data.austrittsdatum,
        rolle=data.rolle,
        erfasst_eigene_zeit=darf_selbst,
        erfassungsmodus=gewuenschter_modus,
        berechtigungen_json=data.berechtigungen_json,
        is_active=True,
        password_hash=hash_password(data.password),
    )
    db.add(emp)
    await db.flush()

    await sync_kolonne_membership(
        db, tenant_id=tenant_id, mitarbeiter=emp, target_kolonne_id=data.kolonne_id
    )

    if data.zeitmodell_id is not None:
        gueltig_ab = data.zeitmodell_gueltig_ab or data.eintrittsdatum or date.today()
        db.add(
            MitarbeiterZeitmodell(
                tenant_id=tenant_id,
                mitarbeiter_id=emp.id,
                zeitmodell_id=data.zeitmodell_id,
                gueltig_von=gueltig_ab,
                gueltig_bis=None,
                grund="Anlage Mitarbeiter",
                angelegt_von=current_user.user_id,
            )
        )

    db.add(
        MitarbeiterHistorie(
            tenant_id=tenant_id,
            mitarbeiter_id=emp.id,
            kategorie="beschaeftigung",
            aktion="eintritt",
            alter_wert=None,
            neuer_wert=emp.name,
            gueltig_ab=emp.eintrittsdatum or date.today(),
            grund="Mitarbeiter in Verwaltung angelegt",
            actor_user_id=current_user.user_id,
        )
    )
    await db.flush()

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="create_mitarbeiter",
        entitaet_typ="mitarbeiter",
        entitaet_id=emp.id,
        neuer_wert={
            "email": emp.email,
            "name": emp.name,
            "rolle": emp.rolle,
            "kolonne_id": str(emp.kolonne_id) if emp.kolonne_id else None,
            "erfasst_eigene_zeit": emp.erfasst_eigene_zeit,
            "erfassungsmodus": emp.erfassungsmodus,
            "zeitmodell_id": str(data.zeitmodell_id) if data.zeitmodell_id else None,
        },
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="mitarbeiter",
        entity_id=emp.id,
        action="CREATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        reason="Mitarbeiter in Verwaltung angelegt",
        after_dict={"name": emp.name, "rolle": emp.rolle},
    )
    await db.commit()
    actor_role = getattr(current_user.mitarbeiter, "rolle", None)
    return _to_response(emp, actor_role=actor_role)


@router.patch("/{mitarbeiter_id}", response_model=MitarbeiterSummaryResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_mitarbeiter(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    data: MitarbeiterUpdateRequest,
    current_user: TokenPayload = Depends(_require_mitarbeiter_bearbeiter),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktualisiert Stammdaten, Rolle, Kolonne, Aktivstatus & protokolliert Lebenszyklus-Historie."""
    _assert_admin_fuer_rolle_und_rechte(
        current_user,
        hat_rolle_oder_rechte=(
            "rolle" in data.model_fields_set
            or "berechtigungen_json" in data.model_fields_set
        ),
    )
    emp = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == mitarbeiter_id,
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiter nicht gefunden")

    alt = {
        "rolle": emp.rolle,
        "kolonne_id": str(emp.kolonne_id) if emp.kolonne_id else None,
        "qualifikation_id": str(getattr(emp, "qualifikation_id", None)) if getattr(emp, "qualifikation_id", None) else None,
        "abteilung": emp.abteilung,
        "stammabteilung": getattr(emp, "stammabteilung", None),
        "erfasst_eigene_zeit": emp.erfasst_eigene_zeit,
        "erfassungsmodus": getattr(emp, "erfassungsmodus", "kommen_gehen"),
        "is_active": emp.is_active,
        **audit_werte({"eintrittsdatum": emp.eintrittsdatum, "austrittsdatum": emp.austrittsdatum}),
    }
    old_qual = getattr(emp, "qualifikation_id", None)
    old_abt = emp.abteilung
    old_stammabt = getattr(emp, "stammabteilung", None)
    old_rolle = emp.rolle
    old_modus = getattr(emp, "erfassungsmodus", "kommen_gehen")
    old_active = bool(emp.is_active)
    alt_fenster = (emp.eintrittsdatum, emp.austrittsdatum)

    if data.qualifikation_id is not None:
        qual = (
            await db.execute(
                select(Qualifikation.id).where(
                    Qualifikation.tenant_id == tenant_id,
                    Qualifikation.id == data.qualifikation_id,
                )
            )
        ).scalar_one_or_none()
        if qual is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Qualifikation gehoert nicht zum eigenen Mandanten",
            )

    if data.vorname is not None:
        emp.vorname = data.vorname.strip()
    if data.nachname is not None:
        emp.nachname = data.nachname.strip()
    if data.vorname is not None or data.nachname is not None:
        emp.name = f"{emp.vorname or ''} {emp.nachname or ''}".strip() or emp.name
    if data.namenskuerzel is not None:
        emp.namenskuerzel = _clean_opt(data.namenskuerzel)
    if data.personalnummer is not None:
        emp.personalnummer = _clean_opt(data.personalnummer)
    if data.abteilung is not None:
        emp.abteilung = _clean_opt(data.abteilung)
    if data.stammabteilung is not None:
        emp.stammabteilung = _clean_opt(data.stammabteilung)
    if data.telefon is not None:
        emp.telefon = _clean_opt(data.telefon)
    if data.eintrittsdatum is not None:
        emp.eintrittsdatum = data.eintrittsdatum
    if data.austrittsdatum is not None:
        emp.austrittsdatum = data.austrittsdatum
    if data.email_privat is not None:
        emp.email_privat = str(data.email_privat).strip().lower()
    if data.telefon_privat is not None:
        emp.telefon_privat = _clean_opt(data.telefon_privat)
    if "berechtigungen_json" in data.model_fields_set:
        emp.berechtigungen_json = data.berechtigungen_json

    if data.clear_qualifikation:
        emp.qualifikation_id = None
    elif data.qualifikation_id is not None:
        emp.qualifikation_id = data.qualifikation_id

    if data.rolle is not None:
        emp.rolle = data.rolle
        if ist_backoffice_rolle(data.rolle):
            emp.erfasst_eigene_zeit = False
    if data.erfasst_eigene_zeit is not None:
        emp.erfasst_eigene_zeit = (
            False if ist_backoffice_rolle(emp.rolle) else bool(data.erfasst_eigene_zeit)
        )
    if data.erfassungsmodus is not None:
        if data.erfassungsmodus in ("kolonne", "multikolonne") and emp.rolle not in (
            "kolonnenführer",
            "admin",
            "disponent",
            "projektleiter",
        ):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Kolonne oder Multikolonne erfordert zuerst die Rolle Kolonnenführer.",
            )
        emp.erfassungsmodus = data.erfassungsmodus
    elif data.rolle == "kolonnenführer" and getattr(emp, "erfassungsmodus", "kommen_gehen") == "kommen_gehen":
        emp.erfassungsmodus = "kolonne"

    if data.is_active is not None:
        if emp.id == current_user.user_id and data.is_active is False:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail="Eigenes Admin-Konto kann nicht deaktiviert werden.",
            )
        emp.is_active = data.is_active

    if data.clear_kolonne:
        # auch die Mitgliedschaftszeile der bisherigen Haupt-Kolonne: sonst zaehlte
        # die Person in Matrix und Kollisionsprüfung weiter zur Kolonne (#216)
        await KolonneRepo(db).haupt_kolonne_aufheben(tenant_id=tenant_id, mitarbeiter=emp)
    elif data.kolonne_id is not None:
        await sync_kolonne_membership(
            db, tenant_id=tenant_id, mitarbeiter=emp, target_kolonne_id=data.kolonne_id
        )

    heute = date.today()
    # Historie-Eintraege fuer Feldwechsel
    wechsel_checks = [
        ("qualifikation", str(old_qual) if old_qual else None, str(emp.qualifikation_id) if emp.qualifikation_id else None),
        ("abteilung", old_abt, emp.abteilung),
        ("stammabteilung", old_stammabt, getattr(emp, "stammabteilung", None)),
        ("rolle", old_rolle, emp.rolle),
        ("erfassungsmodus", old_modus, getattr(emp, "erfassungsmodus", "kommen_gehen")),
    ]
    for kategorie, alt_w, neu_w in wechsel_checks:
        if alt_w != neu_w:
            db.add(
                MitarbeiterHistorie(
                    tenant_id=tenant_id,
                    mitarbeiter_id=emp.id,
                    kategorie=kategorie,
                    aktion="wechsel",
                    alter_wert=alt_w,
                    neuer_wert=neu_w,
                    gueltig_ab=heute,
                    actor_user_id=current_user.user_id,
                )
            )

    # Austritt / Wiedereintritt
    neues_verhaeltnis = False
    if (
        old_active
        and alt_fenster[1] is not None
        and alt_fenster[1] < heute
        and data.austrittsdatum in (None, alt_fenster[1])
    ):
        # An active employee whose exit lies before the last return still
        # carries the exit of the former employment (state before #117).
        rueckkehr = await letzte_rueckkehr(db, tenant_id, emp.id)
        if rueckkehr is not None and alt_fenster[1] <= rueckkehr:
            emp.austrittsdatum = None
            if data.eintrittsdatum is None:
                emp.eintrittsdatum = rueckkehr
            neues_verhaeltnis = True
    if old_active and not emp.is_active:
        austritt_dt = emp.austrittsdatum or heute
        emp.austrittsdatum = austritt_dt
        emp.token_version = int(getattr(emp, "token_version", 0) or 0) + 1
        db.add(
            MitarbeiterHistorie(
                tenant_id=tenant_id,
                mitarbeiter_id=emp.id,
                kategorie="beschaeftigung",
                aktion="austritt",
                alter_wert="aktiv",
                neuer_wert="inaktiv",
                gueltig_bis=austritt_dt,
                actor_user_id=current_user.user_id,
            )
        )
        open_zms = (
            await db.execute(
                select(MitarbeiterZeitmodell).where(
                    MitarbeiterZeitmodell.tenant_id == tenant_id,
                    MitarbeiterZeitmodell.mitarbeiter_id == emp.id,
                    or_(
                        MitarbeiterZeitmodell.gueltig_bis.is_(None),
                        MitarbeiterZeitmodell.gueltig_bis > austritt_dt,
                    ),
                )
            )
        ).scalars().all()
        for zm in open_zms:
            zm.gueltig_bis = max(austritt_dt, zm.gueltig_von)
    elif not old_active and emp.is_active:
        # The master describes the current employment: it begins on the day
        # of return and has no end, unless the request says otherwise.
        if data.eintrittsdatum is None:
            emp.eintrittsdatum = heute
        emp.austrittsdatum = data.austrittsdatum
        neues_verhaeltnis = True
        db.add(
            MitarbeiterHistorie(
                tenant_id=tenant_id,
                mitarbeiter_id=emp.id,
                kategorie="beschaeftigung",
                aktion="wiedereintritt",
                alter_wert="inaktiv",
                neuer_wert="aktiv",
                gueltig_ab=heute,
                actor_user_id=current_user.user_id,
            )
        )

    # The employment window of the Urlaubskonten follows the master (#117).
    neu_fenster = (emp.eintrittsdatum, emp.austrittsdatum)
    if neu_fenster != alt_fenster and fenster_ist_umgekehrt(neu_fenster):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="austrittsdatum liegt vor eintrittsdatum",
        )
    if neu_fenster != alt_fenster or emp.is_active != old_active:
        await fenster_aus_stammsatz_uebernehmen(
            db,
            tenant_id,
            emp.id,
            alt=alt_fenster,
            neu=neu_fenster,
            neues_verhaeltnis=neues_verhaeltnis,
            actor_id=current_user.user_id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

    await db.flush()
    neu = {
        "rolle": emp.rolle,
        "kolonne_id": str(emp.kolonne_id) if emp.kolonne_id else None,
        "qualifikation_id": str(emp.qualifikation_id) if emp.qualifikation_id else None,
        "abteilung": emp.abteilung,
        "stammabteilung": getattr(emp, "stammabteilung", None),
        "erfasst_eigene_zeit": emp.erfasst_eigene_zeit,
        "erfassungsmodus": getattr(emp, "erfassungsmodus", "kommen_gehen"),
        "is_active": emp.is_active,
        **audit_werte({"eintrittsdatum": emp.eintrittsdatum, "austrittsdatum": emp.austrittsdatum}),
    }
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="update_mitarbeiter",
        entitaet_typ="mitarbeiter",
        entitaet_id=emp.id,
        alt_wert=alt,
        neuer_wert=neu,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="mitarbeiter",
        entity_id=emp.id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        reason="Mitarbeiterdaten/Rolle geaendert",
        before_dict=alt,
        after_dict=neu,
    )
    await db.commit()
    actor_role = getattr(current_user.mitarbeiter, "rolle", None)
    return _to_response(emp, actor_role=actor_role)


@router.get("/{mitarbeiter_id}/historie", response_model=List[MitarbeiterHistorieResponse])
@limiter.limit(RATE_LIMITS["history"])
async def get_mitarbeiter_historie(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liest die Lebenszyklus- & Wechsel-Historie eines Mitarbeiters."""
    actor = current_user.mitarbeiter
    actor_role = getattr(actor, "rolle", None) if actor else None
    perms = resolve_berechtigungen(actor)

    if mitarbeiter_id != current_user.user_id:
        if actor_role not in ("admin", "sachbearbeiter_lohn", "pruefer_readonly") and perms.mitarbeiter_lesen == "keine":
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Kein Zugriff auf Mitarbeiter-Historie")
        scope = await resolve_department_scope(db, current_user)
        if not scope.is_tenant_wide and perms.mitarbeiter_lesen != "alle":
            allowed_ids = await load_scoped_user_ids(db, scope)
            if allowed_ids is not None and mitarbeiter_id not in allowed_ids:
                raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Zugriff ausserhalb des eigenen Bereichs")

    emp_exists = (
        await db.execute(
            select(Mitarbeiter.id).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == mitarbeiter_id,
            )
        )
    ).scalar_one_or_none()
    if emp_exists is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiter nicht gefunden")

    rows = (
        await db.execute(
            select(MitarbeiterHistorie)
            .where(
                MitarbeiterHistorie.tenant_id == tenant_id,
                MitarbeiterHistorie.mitarbeiter_id == mitarbeiter_id,
            )
            .order_by(MitarbeiterHistorie.created_at.desc())
        )
    ).scalars().all()
    return [_historie_response(h) for h in rows]


@router.put("/{mitarbeiter_id}/berechtigungen", response_model=MitarbeiterSummaryResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_mitarbeiter_berechtigungen(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    data: BerechtigungenUpdateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktualisiert die granularen Berechtigungs-Ueberschreibungen eines Mitarbeiters (nur Admin)."""
    emp = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == mitarbeiter_id,
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiter nicht gefunden")

    alt = {"berechtigungen_json": getattr(emp, "berechtigungen_json", None)}
    emp.berechtigungen_json = data.berechtigungen_json
    await db.flush()
    neu = {"berechtigungen_json": emp.berechtigungen_json}

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="update_mitarbeiter_berechtigungen",
        entitaet_typ="mitarbeiter",
        entitaet_id=emp.id,
        alt_wert=alt,
        neuer_wert=neu,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="mitarbeiter",
        entity_id=emp.id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        reason="Granulare Berechtigungen geaendert",
        before_dict=alt,
        after_dict=neu,
    )
    await db.commit()
    actor_role = getattr(current_user.mitarbeiter, "rolle", None)
    return _to_response(emp, actor_role=actor_role)


async def _load_readable_mitarbeiter_or_403(
    db: AsyncSession,
    *,
    current_user: TokenPayload,
    tenant_id: uuid.UUID,
    mitarbeiter_id: uuid.UUID,
) -> Mitarbeiter:
    actor = current_user.mitarbeiter
    actor_role = getattr(actor, "rolle", None) if actor else None
    perms = resolve_berechtigungen(actor)

    if mitarbeiter_id != current_user.user_id:
        if (
            actor_role not in ("admin", "sachbearbeiter_lohn", "pruefer_readonly")
            and perms.mitarbeiter_lesen == "keine"
        ):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Kein Zugriff auf Mitarbeiter-Profilfoto",
            )
        scope = await resolve_department_scope(db, current_user)
        if not scope.is_tenant_wide and perms.mitarbeiter_lesen != "alle":
            allowed_ids = await load_scoped_user_ids(db, scope)
            if allowed_ids is not None and mitarbeiter_id not in allowed_ids:
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    detail="Zugriff ausserhalb des eigenen Bereichs",
                )

    emp = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == mitarbeiter_id,
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiter nicht gefunden")
    return emp


@router.post("/{mitarbeiter_id}/foto", response_model=MitarbeiterSummaryResponse)
@limiter.limit(RATE_LIMITS["update"])
async def upload_mitarbeiter_foto(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    file: UploadFile = File(...),
    einwilligung_bestaetigt: bool = Form(True),
    current_user: TokenPayload = Depends(_require_mitarbeiter_bearbeiter),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Lädt ein optionales Profilfoto hoch (JPEG/PNG/WebP, EXIF-frei, DSGVO Art. 6 Abs. 1 lit. a)."""
    if not einwilligung_bestaetigt:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Freiwillige Einwilligung (Art. 6 Abs. 1 lit. a DSGVO) ist für das Profilfoto erforderlich.",
        )

    emp = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == mitarbeiter_id,
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiter nicht gefunden")

    raw_bytes = await file.read()
    storage_key = save_mitarbeiter_foto(
        tenant_id=tenant_id,
        mitarbeiter_id=mitarbeiter_id,
        raw_bytes=raw_bytes,
    )
    jetzt = datetime.now(timezone.utc)
    hatte_foto = bool(getattr(emp, "foto_storage_key", None))
    emp.foto_storage_key = storage_key
    emp.foto_einwilligung_am = jetzt
    await db.flush()

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="upload_mitarbeiter_foto",
        entitaet_typ="mitarbeiter",
        entitaet_id=emp.id,
        alt_wert={"hat_foto": hatte_foto},
        neuer_wert={"hat_foto": True, "einwilligung_bestaetigt": True},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="mitarbeiter",
        entity_id=emp.id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        reason="Optionales Mitarbeiterfoto hinterlegt (DSGVO-Einwilligung)",
        before_dict={"hat_foto": hatte_foto},
        after_dict={"hat_foto": True},
    )
    await db.commit()
    actor_role = getattr(current_user.mitarbeiter, "rolle", None)
    return _to_response(emp, actor_role=actor_role)


@router.get("/{mitarbeiter_id}/foto")
@limiter.limit(RATE_LIMITS["history"])
async def get_mitarbeiter_foto(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liefert das EXIF-freie WebP-Profilfoto innerhalb des Mandanten-/Bereichs-Scopes."""
    emp = await _load_readable_mitarbeiter_or_403(
        db,
        current_user=current_user,
        tenant_id=tenant_id,
        mitarbeiter_id=mitarbeiter_id,
    )
    raw = load_mitarbeiter_foto(getattr(emp, "foto_storage_key", None))
    if not raw:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Kein Profilfoto hinterlegt")
    return Response(
        content=raw,
        media_type="image/webp",
        headers={
            "Cache-Control": "private, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{mitarbeiter_id}/foto", response_model=MitarbeiterSummaryResponse)
@limiter.limit(RATE_LIMITS["update"])
async def delete_mitarbeiter_foto(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(_require_mitarbeiter_bearbeiter),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Entfernt das Mitarbeiterfoto spurlos (z. B. bei Widerruf der Einwilligung)."""
    emp = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == mitarbeiter_id,
            )
        )
    ).scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiter nicht gefunden")

    old_key = getattr(emp, "foto_storage_key", None)
    hatte_foto = bool(old_key)
    delete_mitarbeiter_foto_file(old_key)
    emp.foto_storage_key = None
    emp.foto_einwilligung_am = None
    await db.flush()

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="delete_mitarbeiter_foto",
        entitaet_typ="mitarbeiter",
        entitaet_id=emp.id,
        alt_wert={"hat_foto": hatte_foto},
        neuer_wert={"hat_foto": False},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="mitarbeiter",
        entity_id=emp.id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        reason="Mitarbeiterfoto entfernt (Widerruf/Loeschung)",
        before_dict={"hat_foto": hatte_foto},
        after_dict={"hat_foto": False},
    )
    await db.commit()
    actor_role = getattr(current_user.mitarbeiter, "rolle", None)
    return _to_response(emp, actor_role=actor_role)
