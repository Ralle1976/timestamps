"""
TimeStamps Backend - Identity Resolution

Central mapping JWT-sub (auth_user_id or mitarbeiter.id) -> Mitarbeiter row.
The database is the authority for identity and tenant membership; the
tenant_id JWT claim is only an optional hint. Used by get_current_user
so every router sees FK-safe ids.
"""
from typing import Dict, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.mitarbeiter import Mitarbeiter
import structlog

logger = structlog.get_logger()


async def assert_mitarbeiter_im_mandanten(
    db: AsyncSession, tenant_id: UUID, referenzen: Dict[str, Optional[UUID]]
) -> None:
    """Reject employee references that do not exist in the caller's tenant (404).

    A foreign key to mitarbeiter.id is global: a row of another tenant passes
    it and an unknown id only fails at flush (500). Unknown and foreign answer
    alike, otherwise the id could be probed. `referenzen` maps the role name
    shown in the message to the referenced id.
    """
    ids = list(dict.fromkeys(uid for uid in referenzen.values() if uid is not None))
    if not ids:
        return
    bekannte = set(
        (
            await db.execute(
                select(Mitarbeiter.id).where(
                    Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id.in_(ids)
                )
            )
        )
        .scalars()
        .all()
    )
    for name, uid in referenzen.items():
        if uid is not None and uid not in bekannte:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"{name} nicht gefunden")


async def resolve_mitarbeiter(
    db: AsyncSession, auth_user_id: UUID, claim_tenant_id: Optional[UUID] = None
) -> Optional[Mitarbeiter]:
    """Resolve a JWT subject to its Mitarbeiter row.

    Lookup order:
    auth_user_id first (external/legacy identity), then id (self-hosted rows).
    With a tenant claim present, lookups are scoped to
    the claimed tenant; if nothing matches there, one unscoped retry
    lets the DB win over a wrong claim (mismatch logged as warning).

    Under DB_RLS_TENANT_BINDING the retry finds nothing either: the session
    is bound to the claimed tenant, so the "unscoped" lookup is scoped by the
    database and a wrong claim ends in 401 (ADR-001, addendum 2026-12-21).
    """
    # kolonne_mitgliedschaften eager laden: _user_response braucht sie
    # für die kolonnen-Liste (Multikolonne-Erkennung), ein Async-Lazyload
    # würde sonst brechen.
    for spalte in (Mitarbeiter.auth_user_id, Mitarbeiter.id):
        stmt = (
            select(Mitarbeiter)
            .where(spalte == auth_user_id)
            .options(selectinload(Mitarbeiter.kolonne_mitgliedschaften))
        )
        if claim_tenant_id is not None:
            stmt = stmt.where(Mitarbeiter.tenant_id == claim_tenant_id)
        mitarbeiter = (await db.execute(stmt)).scalars().first()
        if mitarbeiter is not None:
            return mitarbeiter

    if claim_tenant_id is None:
        return None

    # Claim matched no row in the claimed tenant: DB wins over the claim
    mitarbeiter = (
        await db.execute(
            select(Mitarbeiter)
            .where(
                or_(
                    Mitarbeiter.auth_user_id == auth_user_id,
                    Mitarbeiter.id == auth_user_id,
                )
            )
            .options(selectinload(Mitarbeiter.kolonne_mitgliedschaften))
        )
    ).scalars().first()
    if mitarbeiter is not None:
        logger.warning(
            "tenant_claim_mismatch",
            auth_user_id=str(auth_user_id),
            claim_tenant_id=str(claim_tenant_id),
            db_tenant_id=str(mitarbeiter.tenant_id),
        )
    return mitarbeiter
