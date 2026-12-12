"""
TimeStamps Backend - Identity Resolution

Central mapping JWT-sub (Supabase auth_user_id) -> Mitarbeiter row.
The database is the authority for identity and tenant membership; the
tenant_id JWT claim is only a hint (the Supabase custom-claims hook is
optional). Used by get_current_user so every router sees FK-safe ids.
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.mitarbeiter import Mitarbeiter
import structlog

logger = structlog.get_logger()


async def resolve_mitarbeiter(
    db: AsyncSession, auth_user_id: UUID, claim_tenant_id: Optional[UUID] = None
) -> Optional[Mitarbeiter]:
    """Resolve a JWT subject to its Mitarbeiter row.

    Lookup order (same semantics as the former require_admin lookup):
    auth_user_id first (Supabase identity), then id (legacy rows that
    share the UUID). With a tenant claim present, lookups are scoped to
    the claimed tenant; if nothing matches there, one unscoped retry
    lets the DB win over a wrong claim (mismatch logged as warning).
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
