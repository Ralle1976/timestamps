"""
TimeStamps Backend - Auth Service (self-hosted login)

DB access + token issuance for the /auth router. Login verifies bcrypt
hashes stored on mitarbeiter and issues self-hosted JWTs (sub=mitarbeiter.id,
compatible with core/identity.py). HTTP status mapping lives in the
router, this module stays transport-agnostic.
"""
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.identity import resolve_mitarbeiter
from app.core.security import create_tokens_for_user, hash_password
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant


async def find_by_email(
    db: AsyncSession, email: str, tenant_slug: Optional[str] = None
) -> List[Mitarbeiter]:
    """Search employees by email (case-insensitive). Emails are only
    unique per tenant, so without tenant_slug this may return multiple
    rows — the router then demands a tenant_slug. With tenant_slug the
    query joins tenants.slug so only employees of that tenant match."""
    # selectinload: login/demo-login antworten mit der kolonnen-Liste
    # (_user_response), Membership-Rows müssen deshalb eager da sein.
    stmt = (
        select(Mitarbeiter)
        .where(func.lower(Mitarbeiter.email) == email.lower())
        .options(selectinload(Mitarbeiter.kolonne_mitgliedschaften))
    )
    if tenant_slug is not None:
        stmt = stmt.join(Tenant, Mitarbeiter.tenant_id == Tenant.id).where(
            Tenant.slug == tenant_slug
        )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_tenant_scoped(
    db: AsyncSession, tenant_id: UUID, mitarbeiter_id: UUID
) -> Optional[Mitarbeiter]:
    """Load an employee strictly within one tenant (no cross-tenant
    access by ID)."""
    stmt = select(Mitarbeiter).where(
        Mitarbeiter.id == mitarbeiter_id,
        Mitarbeiter.tenant_id == tenant_id,
    )
    result = await db.execute(stmt)
    return result.scalars().first()


async def load_by_sub(db: AsyncSession, sub: UUID) -> Optional[Mitarbeiter]:
    """Resolve a token subject (mitarbeiter.id or legacy auth_user_id)
    to an employee row via the central identity mapping."""
    return await resolve_mitarbeiter(db, sub, claim_tenant_id=None)


def build_token_pair(
    mitarbeiter: Mitarbeiter,
    *,
    max_expires_at: Optional[datetime] = None,
) -> dict:
    """Access+refresh pair for a mitarbeiter. sub=mitarbeiter.id keeps
    the tokens compatible with resolve_mitarbeiter (id fallback); the
    refresh token embeds the current token_version for revocation.

    When ``max_expires_at`` is provided (e.g. demo sandboxes), both access
    and refresh token lifetimes are capped to that deadline.
    """
    access_delta: Optional[timedelta] = None
    refresh_delta: Optional[timedelta] = None
    if max_expires_at is not None:
        deadline = (
            max_expires_at.replace(tzinfo=timezone.utc)
            if max_expires_at.tzinfo is None
            else max_expires_at
        )
        remaining = deadline - datetime.now(timezone.utc)
        if remaining.total_seconds() <= 0:
            raise ValueError("Token lifetime deadline has already passed")
        access_delta = min(timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES), remaining)
        refresh_delta = min(timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS), remaining)
    return create_tokens_for_user(
        user_id=str(mitarbeiter.id),
        tenant_id=str(mitarbeiter.tenant_id),
        email=mitarbeiter.email,
        role=mitarbeiter.rolle or "mitarbeiter",
        token_version=mitarbeiter.token_version or 0,
        access_expires_delta=access_delta,
        refresh_expires_delta=refresh_delta,
    )


async def set_password(db: AsyncSession, mitarbeiter: Mitarbeiter, password: str) -> None:
    """Set a new bcrypt hash and bump token_version in the same step —
    a password change must always revoke outstanding refresh tokens."""
    mitarbeiter.password_hash = hash_password(password)
    mitarbeiter.token_version = (mitarbeiter.token_version or 0) + 1
    await db.flush()


async def bump_token_version(db: AsyncSession, mitarbeiter: Mitarbeiter) -> None:
    """Invalidate all outstanding refresh tokens (logout)."""
    mitarbeiter.token_version = (mitarbeiter.token_version or 0) + 1
    await db.flush()
