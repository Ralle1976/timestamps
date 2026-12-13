"""ZeitRalle Backend - Mitarbeiter- & Rollenverwaltung Router.

Ermoeglicht Administratoren die vollstaendige Verwaltung von Mitarbeitern,
Rollen (`admin`, `kolonnenführer`, `mitarbeiter`, `disponent`, `projektleiter`,
`sachbearbeiter_lohn`, `pruefer_readonly`) sowie der Kolonnen-Zuweisung direkt
ueber die UI — strikt DSGVO-/GoBD-konform ohne Rueckgabe von Secrets oder
sensiblen Steuer-/SV-Nummern in Listenansichten.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import load_allowed_kolonne_ids, resolve_department_scope
from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_tenant_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.security import hash_password
from app.db.database import get_db
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.rollen import ist_backoffice_rolle
from app.repositories.audit_repo import AuditRepo
from app.services.audit_history_helper import actor_role_for, record_change_history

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


_ERLAUBTE_ERFASSUNGSMODI = {
    "kommen_gehen",
    "auftragsbezogen",
    "kolonne",
    "multikolonne",
}


class MitarbeiterSummaryResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    vorname: Optional[str] = None
    nachname: Optional[str] = None
    personalnummer: Optional[str] = None
    abteilung: Optional[str] = None
    rolle: str
    kolonne_id: Optional[uuid.UUID] = None
    erfasst_eigene_zeit: bool
    erfassungsmodus: str = "kommen_gehen"
    is_active: bool
    created_at: Optional[datetime] = None


class MitarbeiterCreateRequest(BaseModel):
    vorname: str = Field(..., min_length=1, max_length=80)
    nachname: str = Field(..., min_length=1, max_length=80)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    rolle: str = Field("mitarbeiter")
    kolonne_id: Optional[uuid.UUID] = None
    personalnummer: Optional[str] = Field(None, max_length=40)
    abteilung: Optional[str] = Field(None, max_length=80)
    erfasst_eigene_zeit: bool = True
    erfassungsmodus: Optional[str] = None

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


class MitarbeiterUpdateRequest(BaseModel):
    vorname: Optional[str] = Field(None, min_length=1, max_length=80)
    nachname: Optional[str] = Field(None, min_length=1, max_length=80)
    rolle: Optional[str] = None
    kolonne_id: Optional[uuid.UUID] = None
    clear_kolonne: bool = False
    personalnummer: Optional[str] = Field(None, max_length=40)
    abteilung: Optional[str] = Field(None, max_length=80)
    erfasst_eigene_zeit: Optional[bool] = None
    erfassungsmodus: Optional[str] = None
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


def _to_response(m: Mitarbeiter) -> MitarbeiterSummaryResponse:
    return MitarbeiterSummaryResponse(
        id=m.id,
        email=m.email,
        name=m.name,
        vorname=m.vorname,
        nachname=m.nachname,
        personalnummer=m.personalnummer,
        abteilung=m.abteilung,
        rolle=m.rolle or "mitarbeiter",
        kolonne_id=m.kolonne_id,
        erfasst_eigene_zeit=bool(m.erfasst_eigene_zeit),
        erfassungsmodus=getattr(m, "erfassungsmodus", "kommen_gehen") or "kommen_gehen",
        is_active=bool(m.is_active),
        created_at=m.created_at,
    )


async def _sync_kolonne_membership(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    mitarbeiter: Mitarbeiter,
    target_kolonne_id: Optional[uuid.UUID],
) -> None:
    """Haelt mitarbeiter.kolonne_id und kolonne_mitglied konsistent."""
    if target_kolonne_id is None:
        return
    kol = (
        await db.execute(
            select(Kolonne).where(Kolonne.tenant_id == tenant_id, Kolonne.id == target_kolonne_id)
        )
    ).scalar_one_or_none()
    if kol is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kolonne gehoert nicht zum eigenen Mandanten",
        )
    existing = (
        await db.execute(
            select(KolonneMitglied).where(
                KolonneMitglied.tenant_id == tenant_id,
                KolonneMitglied.kolonne_id == target_kolonne_id,
                KolonneMitglied.user_id == mitarbeiter.id,
            )
        )
    ).scalar_one_or_none()
    desired_member_role = (
        "fuehrer"
        if kol.kolonnenfuehrer_id == mitarbeiter.id or mitarbeiter.rolle == "kolonnenführer"
        else "mitglied"
    )
    if existing is None:
        db.add(
            KolonneMitglied(
                tenant_id=tenant_id,
                kolonne_id=target_kolonne_id,
                user_id=mitarbeiter.id,
                rolle=desired_member_role,
                ist_haupt=True,
            )
        )
    else:
        existing.rolle = desired_member_role
        existing.ist_haupt = True
    if mitarbeiter.rolle == "kolonnenführer" and kol.kolonnenfuehrer_id is None:
        kol.kolonnenfuehrer_id = mitarbeiter.id


@router.get("", response_model=List[MitarbeiterSummaryResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_mitarbeiter(
    request: Request,
    include_inactive: bool = Query(False),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet Mitarbeiter des Mandanten (Rollen-/Abteilungs-gescoped)."""
    actor = current_user.mitarbeiter
    actor_role = actor.rolle if actor else None
    if actor is None or not actor.is_active or actor_role not in _READ_ROLES:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Zugriff auf Mitarbeiterliste erfordert eine Fuehrungs- oder Verwaltungsrolle",
        )

    stmt = select(Mitarbeiter).where(Mitarbeiter.tenant_id == tenant_id)
    if not include_inactive:
        stmt = stmt.where(Mitarbeiter.is_active.is_(True))

    scope = await resolve_department_scope(db, current_user)
    if actor_role == "kolonnenführer":
        allowed_kols = await load_allowed_kolonne_ids(db, scope, actor.kolonne_id)
        if allowed_kols is not None:
            stmt = stmt.where(
                (Mitarbeiter.kolonne_id.in_(allowed_kols)) | (Mitarbeiter.id == current_user.user_id)
            )

    rows = (await db.execute(stmt.order_by(Mitarbeiter.name.asc()))).scalars().all()
    return [_to_response(m) for m in rows]


@router.post("", response_model=MitarbeiterSummaryResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_mitarbeiter(
    request: Request,
    data: MitarbeiterCreateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Legt einen neuen Mitarbeiter samt Rolle & optionaler Kolonne an (nur Admin)."""
    email_norm = str(data.email).strip().lower()
    duplicate = (
        await db.execute(select(Mitarbeiter.id).where(Mitarbeiter.email == email_norm))
    ).scalar_one_or_none()
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Ein Konto mit dieser E-Mail-Adresse existiert bereits.",
        )

    darf_selbst = False if ist_backoffice_rolle(data.rolle) else bool(data.erfasst_eigene_zeit)
    gewuenschter_modus = data.erfassungsmodus or (
        "kolonne" if data.rolle == "kolonnenführer" else "kommen_gehen"
    )
    if gewuenschter_modus in ("kolonne", "multikolonne") and data.rolle not in ("kolonnenführer", "admin", "disponent", "projektleiter"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kolonne oder Multikolonne erfordert die Rolle Kolonnenführer.",
        )
    full_name = f"{data.vorname.strip()} {data.nachname.strip()}".strip()
    emp = Mitarbeiter(
        tenant_id=tenant_id,
        kolonne_id=data.kolonne_id,
        email=email_norm,
        name=full_name,
        vorname=data.vorname.strip(),
        nachname=data.nachname.strip(),
        personalnummer=data.personalnummer.strip() if data.personalnummer else None,
        abteilung=data.abteilung.strip() if data.abteilung else None,
        rolle=data.rolle,
        erfasst_eigene_zeit=darf_selbst,
        erfassungsmodus=gewuenschter_modus,
        is_active=True,
        password_hash=hash_password(data.password),
    )
    db.add(emp)
    await db.flush()

    await _sync_kolonne_membership(
        db, tenant_id=tenant_id, mitarbeiter=emp, target_kolonne_id=data.kolonne_id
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
    return _to_response(emp)


@router.patch("/{mitarbeiter_id}", response_model=MitarbeiterSummaryResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_mitarbeiter(
    request: Request,
    mitarbeiter_id: uuid.UUID,
    data: MitarbeiterUpdateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktualisiert Rolle, Kolonne, Stempelrecht oder Aktivstatus (nur Admin)."""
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
        "erfasst_eigene_zeit": emp.erfasst_eigene_zeit,
        "erfassungsmodus": getattr(emp, "erfassungsmodus", "kommen_gehen"),
        "is_active": emp.is_active,
    }

    if data.vorname is not None:
        emp.vorname = data.vorname.strip()
    if data.nachname is not None:
        emp.nachname = data.nachname.strip()
    if data.vorname is not None or data.nachname is not None:
        emp.name = f"{emp.vorname or ''} {emp.nachname or ''}".strip() or emp.name
    if data.personalnummer is not None:
        emp.personalnummer = data.personalnummer.strip() or None
    if data.abteilung is not None:
        emp.abteilung = data.abteilung.strip() or None

    if data.rolle is not None:
        emp.rolle = data.rolle
        if ist_backoffice_rolle(data.rolle):
            emp.erfasst_eigene_zeit = False
    if data.erfasst_eigene_zeit is not None:
        emp.erfasst_eigene_zeit = (
            False if ist_backoffice_rolle(emp.rolle) else bool(data.erfasst_eigene_zeit)
        )
    if data.erfassungsmodus is not None:
        if data.erfassungsmodus in ("kolonne", "multikolonne") and emp.rolle not in ("kolonnenführer", "admin", "disponent", "projektleiter"):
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
        emp.kolonne_id = None
    elif data.kolonne_id is not None:
        emp.kolonne_id = data.kolonne_id
        await _sync_kolonne_membership(
            db, tenant_id=tenant_id, mitarbeiter=emp, target_kolonne_id=data.kolonne_id
        )

    await db.flush()
    neu = {
        "rolle": emp.rolle,
        "kolonne_id": str(emp.kolonne_id) if emp.kolonne_id else None,
        "erfasst_eigene_zeit": emp.erfasst_eigene_zeit,
        "erfassungsmodus": getattr(emp, "erfassungsmodus", "kommen_gehen"),
        "is_active": emp.is_active,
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
    return _to_response(emp)
