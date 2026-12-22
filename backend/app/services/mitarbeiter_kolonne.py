"""The crew of an employee on the Stammblatt.

The database holds the crew twice: the column mitarbeiter.kolonne_id, whose
foreign key knows ids but no tenants, and the row in kolonne_mitglied that
marks the main crew, one per employee (uq_kolonne_mitglied_haupt). Both routes
of the Stammblatt go through here: an id from outside the tenant is answered
with a 422 before a row is written (#235), and a move to another crew ends the
membership of the previous one instead of adding a second main row.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.repositories.kolonne_repo import KolonneRepo


async def assert_kolonne_im_mandanten(
    db: AsyncSession, *, tenant_id: uuid.UUID, kolonne_id: uuid.UUID
) -> Kolonne:
    """The crew under that id if it belongs to the tenant. An unknown, a nil and
    a foreign id answer alike, as with the qualification and the time model."""
    kol = (
        await db.execute(
            select(Kolonne).where(Kolonne.tenant_id == tenant_id, Kolonne.id == kolonne_id)
        )
    ).scalar_one_or_none()
    if kol is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kolonne gehoert nicht zum eigenen Mandanten",
        )
    return kol


async def sync_kolonne_membership(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    mitarbeiter: Mitarbeiter,
    target_kolonne_id: uuid.UUID | None,
) -> None:
    """Points the column and the main membership row at the crew.

    A move from another crew ends the membership there, as "ohne Kolonne" does
    (#216): a second main row would hit uq_kolonne_mitglied_haupt, and the
    person would keep counting toward the old crew in matrix and collision
    check.
    """
    if target_kolonne_id is None:
        return
    kol = await assert_kolonne_im_mandanten(db, tenant_id=tenant_id, kolonne_id=target_kolonne_id)
    if mitarbeiter.kolonne_id is not None and mitarbeiter.kolonne_id != target_kolonne_id:
        await KolonneRepo(db).haupt_kolonne_aufheben(tenant_id=tenant_id, mitarbeiter=mitarbeiter)
    mitarbeiter.kolonne_id = target_kolonne_id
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
