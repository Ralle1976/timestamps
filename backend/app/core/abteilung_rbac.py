"""Department & crew scoped RBAC helpers (Wave 4 Slice 2B).

Role scoping matrix:
- admin, sachbearbeiter_lohn, pruefer_readonly -> tenant-wide (pruefer_readonly read-only)
- disponent, projektleiter, kolonnenführer    -> scoped to own abteilung and/or kolonne_id(s),
                                                plus always own user_id (fail-closed if neither
                                                abteilung nor kolonne_id is assigned)
- mitarbeiter                                 -> strictly own user_id only (read-only on plans)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, Optional, Set
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter

TENANT_WIDE_ROLES = frozenset({"admin", "sachbearbeiter_lohn", "pruefer_readonly"})
ALWAYS_TENANT_WIDE_ROLES = frozenset({"admin", "pruefer_readonly"})
SCOPED_MANAGER_ROLES = frozenset({"disponent", "projektleiter", "kolonnenführer"})
READONLY_ROLES = frozenset({"pruefer_readonly"})
CENTRAL_HR_ABTEILUNGEN = frozenset({
    "verwaltung",
    "hr",
    "personal",
    "personalabteilung",
    "personalwesen",
    "zentrale",
    "geschäftsführung",
    "geschaeftsfuehrung",
    "gf",
})


def normalize_abteilung(value: Optional[str]) -> Optional[str]:
    """Normalize free-text department strings; blank strings become None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def is_central_hr_abteilung(abteilung: Optional[str]) -> bool:
    """True when abteilung is unset/blank or belongs to central HR/management."""
    norm = normalize_abteilung(abteilung)
    return norm is None or norm.casefold() in CENTRAL_HR_ABTEILUNGEN


@dataclass(frozen=True)
class DepartmentScope:
    """Resolved tenant, role, department, and crew authorization scope."""

    tenant_id: UUID
    user_id: UUID
    role: str
    is_tenant_wide: bool = False
    is_self_only: bool = False
    abteilung: Optional[str] = None
    kolonne_ids: frozenset[UUID] = frozenset()

    @property
    def has_scope_assignment(self) -> bool:
        return bool(self.abteilung or self.kolonne_ids)


async def load_user_kolonne_ids(
    db: Optional[AsyncSession],
    *,
    tenant_id: UUID,
    user_id: UUID,
    primary_kolonne_id: Optional[UUID] = None,
    stichtag: Optional[date] = None,
) -> frozenset[UUID]:
    """Collect active crew IDs from mitarbeiter.kolonne_id and kolonne_mitglied."""
    ids: set[UUID] = set()
    if primary_kolonne_id is not None:
        ids.add(primary_kolonne_id)
    if db is None:
        return frozenset(ids)

    heute = stichtag or date.today()
    stmt = select(KolonneMitglied.kolonne_id).where(
        KolonneMitglied.tenant_id == tenant_id,
        KolonneMitglied.user_id == user_id,
        or_(KolonneMitglied.gueltig_von.is_(None), KolonneMitglied.gueltig_von <= heute),
        or_(KolonneMitglied.gueltig_bis.is_(None), KolonneMitglied.gueltig_bis >= heute),
    )
    result = await db.execute(stmt)
    for kolonne_id in result.scalars().all():
        if kolonne_id is not None:
            ids.add(kolonne_id)
    return frozenset(ids)


async def resolve_department_scope(
    db: Optional[AsyncSession],
    current_user: TokenPayload,
) -> DepartmentScope:
    """Resolve the caller's department/crew authorization scope from DB state."""
    mitarbeiter = current_user.mitarbeiter
    if mitarbeiter is None or not getattr(mitarbeiter, "is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Aktives Mitarbeiterprofil für Zugriffsprüfung erforderlich",
        )

    role = (mitarbeiter.rolle or "mitarbeiter").strip()
    abteilung = normalize_abteilung(getattr(mitarbeiter, "abteilung", None))
    primary_kolonne = getattr(mitarbeiter, "kolonne_id", None)
    tenant_id = current_user.tenant_id or mitarbeiter.tenant_id
    user_id = current_user.user_id

    is_api_key = getattr(current_user, "api_token_scope", None) in ("read", "read_write", "admin")
    if (
        role in ALWAYS_TENANT_WIDE_ROLES
        or is_api_key
        or (role == "sachbearbeiter_lohn" and is_central_hr_abteilung(abteilung))
    ):
        kolonnen = frozenset({primary_kolonne}) if primary_kolonne is not None else frozenset()
        return DepartmentScope(
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
            is_tenant_wide=True,
            is_self_only=False,
            abteilung=abteilung,
            kolonne_ids=kolonnen,
        )

    if role in SCOPED_MANAGER_ROLES or role == "sachbearbeiter_lohn":
        kolonnen = await load_user_kolonne_ids(
            db,
            tenant_id=tenant_id,
            user_id=user_id,
            primary_kolonne_id=primary_kolonne,
        )
        return DepartmentScope(
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
            is_tenant_wide=False,
            is_self_only=False,
            abteilung=abteilung,
            kolonne_ids=kolonnen,
        )

    kolonnen = frozenset({primary_kolonne}) if primary_kolonne is not None else frozenset()
    return DepartmentScope(
        tenant_id=tenant_id,
        user_id=user_id,
        role=role,
        is_tenant_wide=False,
        is_self_only=True,
        abteilung=abteilung,
        kolonne_ids=kolonnen,
    )


def assert_department_access(
    scope: DepartmentScope,
    target_abteilung: Optional[str] = None,
    target_kolonne_id: Optional[UUID] = None,
    target_user_id: Optional[UUID] = None,
    *,
    target_kolonne_ids: Optional[Iterable[UUID]] = None,
    for_write: bool = False,
) -> None:
    """Enforce department/crew RBAC; raises HTTP 403 on unauthorized access."""
    if for_write and scope.role in READONLY_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Read-only role: writes are not permitted",
        )

    if scope.is_tenant_wide:
        return

    if scope.is_self_only:
        if for_write:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Keine Berechtigung für schreibenden Zugriff",
            )
        if target_user_id is not None and target_user_id == scope.user_id:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Zugriff nur auf eigene Daten erlaubt",
        )

    # Scoped manager roles (disponent, projektleiter, kolonnenführer):
    # always permitted for their own user_id.
    if target_user_id is not None and target_user_id == scope.user_id:
        return

    # Fail closed if no abteilung or kolonne is assigned to the manager.
    if not scope.has_scope_assignment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Keine Abteilungs- oder Kolonnenzuordnung für bereichsbezogenen Zugriff",
        )

    scope_abt = normalize_abteilung(scope.abteilung)
    target_abt = normalize_abteilung(target_abteilung)
    if scope_abt is not None and target_abt is not None:
        if scope_abt.casefold() == target_abt.casefold():
            return

    candidates: set[UUID] = set()
    if target_kolonne_id is not None:
        candidates.add(target_kolonne_id)
    if target_kolonne_ids is not None:
        for cid in target_kolonne_ids:
            if cid is not None:
                candidates.add(cid)
    if scope.kolonne_ids and (candidates & scope.kolonne_ids):
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Zugriff außerhalb der eigenen Abteilung oder Kolonne nicht erlaubt",
    )


def is_within_department_scope(
    scope: DepartmentScope,
    target_abteilung: Optional[str] = None,
    target_kolonne_id: Optional[UUID] = None,
    target_user_id: Optional[UUID] = None,
    *,
    target_kolonne_ids: Optional[Iterable[UUID]] = None,
    for_write: bool = False,
) -> bool:
    """Boolean wrapper around assert_department_access for collection filtering."""
    try:
        assert_department_access(
            scope,
            target_abteilung=target_abteilung,
            target_kolonne_id=target_kolonne_id,
            target_user_id=target_user_id,
            target_kolonne_ids=target_kolonne_ids,
            for_write=for_write,
        )
        return True
    except HTTPException:
        return False


async def load_scoped_user_ids(
    db: AsyncSession,
    scope: DepartmentScope,
) -> Optional[Set[UUID]]:
    """Return allowed user IDs for a scope, or None if tenant-wide."""
    if scope.is_tenant_wide:
        return None
    if scope.is_self_only:
        return {scope.user_id}

    today = date.today()
    employees = list(
        (
            await db.execute(
                select(Mitarbeiter).where(Mitarbeiter.tenant_id == scope.tenant_id)
            )
        )
        .scalars()
        .all()
    )
    km_rows = (
        await db.execute(
            select(KolonneMitglied.user_id, KolonneMitglied.kolonne_id).where(
                KolonneMitglied.tenant_id == scope.tenant_id,
                or_(KolonneMitglied.gueltig_von.is_(None), KolonneMitglied.gueltig_von <= today),
                or_(KolonneMitglied.gueltig_bis.is_(None), KolonneMitglied.gueltig_bis >= today),
            )
        )
    ).all()
    kol_map: dict[UUID, set[UUID]] = {}
    for uid, kid in km_rows:
        if uid is not None and kid is not None:
            kol_map.setdefault(uid, set()).add(kid)

    led_kols = set(
        (
            await db.execute(
                select(Kolonne.id).where(
                    Kolonne.tenant_id == scope.tenant_id,
                    Kolonne.kolonnenfuehrer_id == scope.user_id,
                )
            )
        )
        .scalars()
        .all()
    )
    eff_scope = (
        DepartmentScope(
            tenant_id=scope.tenant_id,
            user_id=scope.user_id,
            role=scope.role,
            is_tenant_wide=scope.is_tenant_wide,
            is_self_only=scope.is_self_only,
            abteilung=scope.abteilung,
            kolonne_ids=scope.kolonne_ids | led_kols,
        )
        if led_kols
        else scope
    )

    allowed: Set[UUID] = set()
    for emp in employees:
        if is_within_department_scope(
            eff_scope,
            target_abteilung=getattr(emp, "abteilung", None),
            target_kolonne_id=getattr(emp, "kolonne_id", None),
            target_user_id=emp.id,
            target_kolonne_ids=kol_map.get(emp.id),
            for_write=False,
        ):
            allowed.add(emp.id)
    return allowed


async def assert_target_user_access(
    db: AsyncSession,
    scope: DepartmentScope,
    target_user_id: UUID,
    *,
    for_write: bool = False,
    allow_self: bool = True,
) -> Mitarbeiter:
    """Load a tenant employee and enforce department/crew + self-approval guards."""
    target = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == scope.tenant_id,
                Mitarbeiter.id == target_user_id,
            )
        )
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mitarbeiter nicht gefunden")

    if not allow_self and target_user_id == scope.user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={"code": "TWO_ACCOUNT_RULE_NO_SELF_DECISION"},
        )

    if scope.is_tenant_wide:
        if for_write and scope.role in READONLY_ROLES:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Read-only role: writes are not permitted",
            )
        return target

    target_kolonnen = await load_user_kolonne_ids(
        db,
        tenant_id=scope.tenant_id,
        user_id=target.id,
        primary_kolonne_id=getattr(target, "kolonne_id", None),
    )
    eff_scope = scope
    if scope.role in SCOPED_MANAGER_ROLES or scope.role == "sachbearbeiter_lohn":
        led_kols = set(
            (
                await db.execute(
                    select(Kolonne.id).where(
                        Kolonne.tenant_id == scope.tenant_id,
                        Kolonne.kolonnenfuehrer_id == scope.user_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        if led_kols:
            eff_scope = DepartmentScope(
                tenant_id=scope.tenant_id,
                user_id=scope.user_id,
                role=scope.role,
                is_tenant_wide=scope.is_tenant_wide,
                is_self_only=scope.is_self_only,
                abteilung=scope.abteilung,
                kolonne_ids=scope.kolonne_ids | led_kols,
            )
    assert_department_access(
        eff_scope,
        target_abteilung=getattr(target, "abteilung", None),
        target_kolonne_id=getattr(target, "kolonne_id", None),
        target_user_id=target.id,
        target_kolonne_ids=target_kolonnen,
        for_write=for_write,
    )
    return target


async def load_allowed_kolonne_ids(
    db: AsyncSession,
    scope: DepartmentScope,
    primary_kolonne_id: Optional[UUID] = None,
) -> Optional[Set[UUID]]:
    """Return allowed kolonne IDs for a scope, or None if tenant-wide."""
    if scope.is_tenant_wide:
        return None

    allowed_kols: Set[UUID] = set(scope.kolonne_ids)
    user_kols = await load_user_kolonne_ids(
        db,
        tenant_id=scope.tenant_id,
        user_id=scope.user_id,
        primary_kolonne_id=primary_kolonne_id,
    )
    allowed_kols.update(user_kols)

    led_rows = await db.execute(
        select(Kolonne.id).where(
            Kolonne.tenant_id == scope.tenant_id,
            Kolonne.kolonnenfuehrer_id == scope.user_id,
        )
    )
    allowed_kols.update(k for k in led_rows.scalars().all() if k is not None)

    if scope.is_self_only:
        return allowed_kols

    allowed_users = await load_scoped_user_ids(db, scope)
    if allowed_users:
        today = date.today()
        fuehrer_rows = await db.execute(
            select(Kolonne.id).where(
                Kolonne.tenant_id == scope.tenant_id,
                Kolonne.kolonnenfuehrer_id.in_(allowed_users),
            )
        )
        allowed_kols.update(k for k in fuehrer_rows.scalars().all() if k is not None)

        primary_rows = await db.execute(
            select(Mitarbeiter.kolonne_id).where(
                Mitarbeiter.tenant_id == scope.tenant_id,
                Mitarbeiter.id.in_(allowed_users),
                Mitarbeiter.kolonne_id.isnot(None),
            )
        )
        allowed_kols.update(k for k in primary_rows.scalars().all() if k is not None)

        km_rows = await db.execute(
            select(KolonneMitglied.kolonne_id).where(
                KolonneMitglied.tenant_id == scope.tenant_id,
                KolonneMitglied.user_id.in_(allowed_users),
                or_(KolonneMitglied.gueltig_von.is_(None), KolonneMitglied.gueltig_von <= today),
                or_(KolonneMitglied.gueltig_bis.is_(None), KolonneMitglied.gueltig_bis >= today),
            )
        )
        allowed_kols.update(k for k in km_rows.scalars().all() if k is not None)

    return allowed_kols
