"""TimeStamps Backend - Zeitmodell-Router (MS 7).

CRUD fuer Zeitmodelle + zeitliche Zuweisungen pro Mitarbeiter
(gueltig_von/bis, DB-Trigger verhindert Ueberschneidungen -> 400) und
Soll-Prognose. CRUD requires tenant-admin (konfigurative Hoheit).
"""
import structlog
from datetime import date
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    assert_target_user_access,
    resolve_department_scope,
)
from app.core.auth import (
    get_current_user,
    require_admin_oder_pruefer,
    require_tenant_admin,
    TokenPayload,
)
from app.core.berechtigungen import resolve_berechtigungen
from app.core.identity import assert_mitarbeiter_im_mandanten
from app.db.database import get_db
from app.models.zeitmodell import Zeitmodell, MitarbeiterZeitmodell
from app.schemas.zeitmodell import (
    PrognoseResponse,
    ZeitmodellCreate,
    ZeitmodellResponse,
    ZeitmodellUpdate,
    ZuweisungCreate,
    ZuweisungResponse,
    ZuweisungUpdate,
)
from app.services import auth_service, zeitmodell_service
from app.services.audit_history_helper import actor_role_for, record_change_history

logger = structlog.get_logger()

router = APIRouter(prefix="/zeitmodelle", tags=["Zeitmodelle"])


async def _require_zeitmodelle_leser(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if actor is None or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin- oder Prüfer-Berechtigung erforderlich")
    rolle = getattr(actor, "rolle", None)
    if rolle in ("admin", "pruefer_readonly") or resolve_berechtigungen(actor).zeitmodelle_bearbeiten:
        return current_user
    return await require_admin_oder_pruefer(current_user=current_user)


async def _require_zeitmodelle_bearbeiter(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if actor is None or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin privileges required")
    rolle = getattr(actor, "rolle", None)
    if rolle == "pruefer_readonly":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Read-only role: writes are not permitted")
    if rolle == "admin" or resolve_berechtigungen(actor).zeitmodelle_bearbeiten:
        return current_user
    return await require_tenant_admin(current_user=current_user)


def _antwort(m: Zeitmodell) -> ZeitmodellResponse:
    return ZeitmodellResponse(
        id=m.id, tenant_id=m.tenant_id, name=m.name, typ=m.typ,
        konfiguration=dict(m.konfiguration or {}), is_active=m.is_active,
    )


def _zuweisung_antwort(z: MitarbeiterZeitmodell) -> ZuweisungResponse:
    return ZuweisungResponse(
        id=z.id, mitarbeiter_id=z.mitarbeiter_id, zeitmodell_id=z.zeitmodell_id,
        gueltig_von=z.gueltig_von, gueltig_bis=z.gueltig_bis, grund=z.grund,
    )


def _modell_audit(m: Zeitmodell) -> dict:
    return {
        "name": m.name,
        "typ": m.typ,
        "konfiguration": dict(m.konfiguration or {}),
        "is_active": m.is_active,
    }


def _zuweisung_audit(z: MitarbeiterZeitmodell) -> dict:
    return {
        "mitarbeiter_id": z.mitarbeiter_id,
        "zeitmodell_id": z.zeitmodell_id,
        "gueltig_von": z.gueltig_von,
        "gueltig_bis": z.gueltig_bis,
        "grund": z.grund,
    }


async def _modell_scoped(db, tenant_id, modell_id):
    erg = await db.execute(
        select(Zeitmodell).where(
            Zeitmodell.id == modell_id, Zeitmodell.tenant_id == tenant_id
        )
    )
    modell = erg.scalar_one_or_none()
    if modell is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Zeitmodell nicht gefunden")
    return modell


@router.get("", response_model=list[ZeitmodellResponse])
async def zeitmodelle_lesen(
    include_inactive: bool = False,
    db: AsyncSession = Depends(get_db),
    tenant: TokenPayload = Depends(_require_zeitmodelle_leser),
):
    """Alle aktiven Zeitmodelle des Mandanten (optional inkl. deaktivierter)."""
    stmt = select(Zeitmodell).where(Zeitmodell.tenant_id == tenant.tenant_id)
    if not include_inactive:
        stmt = stmt.where(Zeitmodell.is_active.is_(True))
    erg = await db.execute(stmt.order_by(Zeitmodell.name))
    return [_antwort(m) for m in erg.scalars().all()]


@router.post("", response_model=ZeitmodellResponse,
             status_code=status.HTTP_201_CREATED)
async def zeitmodell_anlegen(
    data: ZeitmodellCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TokenPayload = Depends(_require_zeitmodelle_bearbeiter),
):
    """Zeitmodell anlegen (Konfig validiert; 400 bei Validierungsfehler)."""
    fehler = zeitmodell_service.pruefe_konfiguration(data.typ, data.konfiguration)
    if fehler:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=fehler)
    modell = Zeitmodell(
        id=uuid4(),
        tenant_id=tenant.tenant_id,
        name=data.name,
        typ=data.typ,
        konfiguration=data.konfiguration,
        is_active=data.is_active,
    )
    db.add(modell)
    await record_change_history(
        db,
        tenant_id=tenant.tenant_id,
        entity_type="zeitmodell",
        entity_id=modell.id,
        action="CREATE",
        actor_user_id=tenant.user_id,
        actor_role=actor_role_for(tenant),
        before_dict=None,
        after_dict=_modell_audit(modell),
    )
    await db.commit()
    return _antwort(modell)


@router.put("/{modell_id}", response_model=ZeitmodellResponse)
async def zeitmodell_aktualisieren(
    modell_id: UUID,
    data: ZeitmodellUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TokenPayload = Depends(_require_zeitmodelle_bearbeiter),
):
    """Zeitmodell aktualisieren (Revalidierung der Konfiguration)."""
    modell = await _modell_scoped(db, tenant.tenant_id, modell_id)
    before_dict = _modell_audit(modell)
    if data.name is not None:
        modell.name = data.name
    if data.is_active is not None:
        modell.is_active = data.is_active
    if data.typ is not None:
        modell.typ = data.typ
    if data.konfiguration is not None:
        modell.konfiguration = data.konfiguration
    fehler = zeitmodell_service.pruefe_konfiguration(modell.typ, modell.konfiguration)
    if fehler:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=fehler)
    action = "DEACTIVATE" if (before_dict["is_active"] and not modell.is_active) else "UPDATE"
    await record_change_history(
        db,
        tenant_id=tenant.tenant_id,
        entity_type="zeitmodell",
        entity_id=modell.id,
        action=action,
        actor_user_id=tenant.user_id,
        actor_role=actor_role_for(tenant),
        before_dict=before_dict,
        after_dict=_modell_audit(modell),
    )
    await db.commit()
    return _antwort(modell)


@router.delete("/{modell_id}", status_code=status.HTTP_204_NO_CONTENT)
async def zeitmodell_loeschen(
    modell_id: UUID,
    db: AsyncSession = Depends(get_db),
    tenant: TokenPayload = Depends(_require_zeitmodelle_bearbeiter),
):
    """Zeitmodell GoBD-konform deaktivieren (Soft-Delete statt hartem Loeschen)."""
    modell = await _modell_scoped(db, tenant.tenant_id, modell_id)
    before_dict = _modell_audit(modell)
    modell.is_active = False
    await record_change_history(
        db,
        tenant_id=tenant.tenant_id,
        entity_type="zeitmodell",
        entity_id=modell.id,
        action="DEACTIVATE",
        actor_user_id=tenant.user_id,
        actor_role=actor_role_for(tenant),
        before_dict=before_dict,
        after_dict=_modell_audit(modell),
    )
    await db.commit()


@router.get("/{modell_id}/zuweisungen", response_model=list[ZuweisungResponse])
async def zuweisungen_lesen(
    modell_id: UUID,
    db: AsyncSession = Depends(get_db),
    tenant: TokenPayload = Depends(_require_zeitmodelle_leser),
):
    """Zuweisungen eines Zeitmodells."""
    await _modell_scoped(db, tenant.tenant_id, modell_id)
    erg = await db.execute(
        select(MitarbeiterZeitmodell).where(
            MitarbeiterZeitmodell.tenant_id == tenant.tenant_id,
            MitarbeiterZeitmodell.zeitmodell_id == modell_id,
        )
    )
    return [_zuweisung_antwort(z) for z in erg.scalars().all()]


@router.post("/{modell_id}/zuweisungen", response_model=ZuweisungResponse,
             status_code=status.HTTP_201_CREATED)
async def zuweisung_anlegen(
    modell_id: UUID,
    data: ZuweisungCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TokenPayload = Depends(_require_zeitmodelle_bearbeiter),
):
    """Mitarbeiter einem Zeitmodell zeitlich zuweisen. gueltig_bis NULL =
    offen; Ueberschneidungen blockiert der DB-Trigger (23P01 -> 400);
    Mitarbeiter außerhalb des Mandanten -> 404."""
    await _modell_scoped(db, tenant.tenant_id, modell_id)
    await assert_mitarbeiter_im_mandanten(db, tenant.tenant_id, {"Mitarbeiter": data.mitarbeiter_id})
    if data.gueltig_bis is not None and data.gueltig_bis < data.gueltig_von:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "gueltig_bis liegt vor gueltig_von"
        )
    zuweisung = MitarbeiterZeitmodell(
        id=uuid4(),
        tenant_id=tenant.tenant_id,
        mitarbeiter_id=data.mitarbeiter_id,
        zeitmodell_id=modell_id,
        gueltig_von=data.gueltig_von,
        gueltig_bis=data.gueltig_bis,
        grund=data.grund,
    )
    db.add(zuweisung)
    await record_change_history(
        db,
        tenant_id=tenant.tenant_id,
        entity_type="mitarbeiter_zeitmodell",
        entity_id=zuweisung.id,
        action="ASSIGN",
        actor_user_id=tenant.user_id,
        actor_role=actor_role_for(tenant),
        valid_from_date=data.gueltig_von,
        reason=data.grund,
        before_dict=None,
        after_dict=_zuweisung_audit(zuweisung),
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Zeitraum ueberschneidet sich mit einer bestehenden Zuweisung",
        ) from exc
    return _zuweisung_antwort(zuweisung)


@router.patch("/zuweisungen/{zuweisung_id}", response_model=ZuweisungResponse)
async def zuweisung_aktualisieren(
    zuweisung_id: UUID,
    data: ZuweisungUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TokenPayload = Depends(_require_zeitmodelle_bearbeiter),
):
    """Zuweisung befristen oder Zeitraum anpassen (z. B. gueltig_bis setzen fuer Modellwechsel)."""
    zuweisung = (
        await db.execute(
            select(MitarbeiterZeitmodell).where(
                MitarbeiterZeitmodell.tenant_id == tenant.tenant_id,
                MitarbeiterZeitmodell.id == zuweisung_id,
            )
        )
    ).scalar_one_or_none()
    if zuweisung is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Zeitmodell-Zuweisung nicht gefunden")

    before_dict = _zuweisung_audit(zuweisung)
    if data.gueltig_von is not None:
        zuweisung.gueltig_von = data.gueltig_von
    if data.clear_gueltig_bis:
        zuweisung.gueltig_bis = None
    elif "gueltig_bis" in data.model_fields_set:
        zuweisung.gueltig_bis = data.gueltig_bis
    if data.grund is not None:
        zuweisung.grund = data.grund.strip() or None

    if zuweisung.gueltig_bis is not None and zuweisung.gueltig_bis < zuweisung.gueltig_von:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "gueltig_bis liegt vor gueltig_von")

    await record_change_history(
        db,
        tenant_id=tenant.tenant_id,
        entity_type="mitarbeiter_zeitmodell",
        entity_id=zuweisung.id,
        action="UPDATE",
        actor_user_id=tenant.user_id,
        actor_role=actor_role_for(tenant),
        valid_from_date=zuweisung.gueltig_von,
        reason=zuweisung.grund,
        before_dict=before_dict,
        after_dict=_zuweisung_audit(zuweisung),
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Zeitraum ueberschneidet sich mit einer bestehenden Zuweisung",
        ) from exc
    return _zuweisung_antwort(zuweisung)


@router.get("/prognose", response_model=PrognoseResponse)
async def soll_prognose(
    mitarbeiter_id: UUID,
    von: date,
    bis: date,
    db: AsyncSession = Depends(get_db),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Soll-Stunden eines Mitarbeiters fuer einen Zeitraum (Modell oder
    Arbeitszeitkalender-Fallback); Tenant- & Abteilungs-Scope wird geprueft."""
    scope = await resolve_department_scope(db, current_user)
    await assert_target_user_access(db, scope, mitarbeiter_id, for_write=False)
    ziel = await auth_service.get_tenant_scoped(
        db, current_user.tenant_id, mitarbeiter_id
    )
    if ziel is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mitarbeiter nicht gefunden")
    if von > bis:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "von liegt nach bis")
    stunden = await zeitmodell_service.soll_zeitraum(
        db, current_user.tenant_id, mitarbeiter_id, von, bis
    )
    return PrognoseResponse(soll_stunden=stunden)
