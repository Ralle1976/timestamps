"""
TimeStamps Backend - Auftrags-Helper (Response-Mapping, Berechtigungs-Gates,
Kolonnen-Sichtbarkeit). Aus auftraege.py ausgelagert (File-Size-Regel);
auftraege.py importiert diese Namen zurueck.
"""
from typing import List, Optional
import uuid

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.zeitbuchung import Zeitbuchung
from app.models.schemas import AuftragResponse
from app.schemas.gps import AuftragStandortResponse
from app.core.auth import get_current_user, require_tenant_admin, TokenPayload
from app.repositories.auftrag_repo import AuftragRepo
from app.core.abteilung_rbac import load_allowed_kolonne_ids, load_user_kolonne_ids, resolve_department_scope
from app.core.berechtigungen import has_override, resolve_berechtigungen


def _standort_to_schema(s) -> AuftragStandortResponse:
    return AuftragStandortResponse(
        id=s.id,
        tenant_id=s.tenant_id,
        auftrag_id=s.auftrag_id,
        name=s.name,
        adresse=s.adresse,
        lat=float(s.lat),
        lng=float(s.lng),
        radius_green_m=s.radius_green_m,
        radius_yellow_m=s.radius_yellow_m,
        is_primary=bool(s.is_primary),
        is_active=bool(s.is_active),
        created_at=s.created_at,
    )


def _auftrag_response(auftrag: Auftrag, standorte: Optional[list] = None) -> AuftragResponse:
    """Map an ORM Auftrag to its API response schema."""
    sites = standorte if standorte is not None else (getattr(auftrag, "standorte", None) or [])
    return AuftragResponse(
        id=auftrag.id,
        name=auftrag.name,
        nummer=auftrag.nummer,
        beschreibung=auftrag.beschreibung,
        kunde=auftrag.kunde,
        adresse=auftrag.adresse,
        start_datum=auftrag.start_datum,
        ende_datum=auftrag.ende_datum,
        status=auftrag.status,
        budget_stunden=(
            float(auftrag.budget_stunden)
            if auftrag.budget_stunden is not None
            else None
        ),
        is_active=auftrag.is_active,
        created_at=auftrag.created_at,
        kolonne_id=auftrag.kolonne_id,
        arbzg_zeitzone=getattr(auftrag, "arbzg_zeitzone", None),
        typ=auftrag.typ,
        standorte=[_standort_to_schema(s) for s in sites if getattr(s, "is_active", True)],
    )


async def _validate_kolonne(repo: AuftragRepo, tenant_id: uuid.UUID, kolonne_id: uuid.UUID):
    """Zugewiesene Kolonne muss im eigenen Mandanten existieren."""
    kolonne = await repo.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if kolonne is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="kolonne_id references no kolonne in this tenant",
        )


async def _require_auftraege_bearbeiter(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = getattr(current_user, "mitarbeiter", None)
    if actor is None or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    rolle = getattr(actor, "rolle", None)
    if rolle == "pruefer_readonly":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Read-only role: writes are not permitted")
    if rolle == "admin" or resolve_berechtigungen(actor).auftraege_bearbeiten:
        return current_user
    return await require_tenant_admin(current_user=current_user)


async def _resolve_allowed_kolonnen(
    db: AsyncSession,
    current_user: TokenPayload,
) -> Optional[set[uuid.UUID]]:
    """Return allowed kolonne IDs for non-tenant-wide roles, or None if tenant-wide."""
    if not (
        isinstance(current_user, TokenPayload)
        or getattr(current_user, "mitarbeiter", None) is not None
    ):
        return None
    actor = getattr(current_user, "mitarbeiter", None)
    if actor is not None and has_override(actor, "auftraege_sichtbarkeit"):
        sicht = resolve_berechtigungen(actor).auftraege_sichtbarkeit
        if sicht == "alle":
            return None
        if sicht == "kolonne":
            tenant_id = getattr(current_user, "tenant_id", None) or getattr(actor, "tenant_id", None)
            primary_kol = getattr(actor, "kolonne_id", None)
            kols = await load_user_kolonne_ids(
                db,
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                primary_kolonne_id=primary_kol,
            )
            return set(kols)
    scope = await resolve_department_scope(db, current_user)
    primary_kol = getattr(getattr(current_user, "mitarbeiter", None), "kolonne_id", None)
    return await load_allowed_kolonne_ids(db, scope, primary_kol)


async def _filter_auftraege_by_sichtbarkeit(
    db: AsyncSession,
    current_user: TokenPayload,
    tenant_id: uuid.UUID,
    auftraege: List[Auftrag],
) -> List[Auftrag]:
    actor = getattr(current_user, "mitarbeiter", None)
    if actor is not None and has_override(actor, "auftraege_sichtbarkeit"):
        sicht = resolve_berechtigungen(actor).auftraege_sichtbarkeit
        if sicht == "alle":
            return auftraege
        if sicht == "eigene":
            own_kols = await load_user_kolonne_ids(
                db,
                tenant_id=tenant_id,
                user_id=current_user.user_id,
                primary_kolonne_id=getattr(actor, "kolonne_id", None),
            )
            booked_rows = (
                await db.execute(
                    select(Zeitbuchung.auftrag_id).where(
                        Zeitbuchung.tenant_id == tenant_id,
                        Zeitbuchung.user_id == current_user.user_id,
                        Zeitbuchung.is_storniert.is_(False),
                    )
                )
            ).scalars().all()
            booked_ids = {aid for aid in booked_rows if aid is not None}
            return [
                a
                for a in auftraege
                if a.typ == "intern"
                or getattr(a, "created_by", None) == current_user.user_id
                or (a.kolonne_id is not None and a.kolonne_id in own_kols)
                or a.id in booked_ids
            ]

    allowed_kols = await _resolve_allowed_kolonnen(db, current_user)
    if allowed_kols is not None:
        return [
            a for a in auftraege if a.kolonne_id is None or a.kolonne_id in allowed_kols
        ]
    return auftraege


async def assert_auftrag_sichtbar(
    db: AsyncSession,
    *,
    current_user: TokenPayload,
    tenant_id: uuid.UUID,
    auftrag: Auftrag,
) -> Auftrag:
    """Enforce order visibility scope (403) matching GET /auftraege/{id}."""
    filtered = await _filter_auftraege_by_sichtbarkeit(
        db, current_user, tenant_id, [auftrag]
    )
    if not filtered:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Zugriff außerhalb der eigenen Abteilung oder Kolonne nicht erlaubt",
        )
    return auftrag


async def pruefe_auftrag_sichtbar(
    db: AsyncSession,
    *,
    current_user: TokenPayload,
    tenant_id: uuid.UUID,
    auftrag_id: uuid.UUID,
) -> Auftrag:
    """Load tenant order (404) and enforce visibility scope (403)."""
    auftrag = await AuftragRepo(db).get(tenant_id=tenant_id, auftrag_id=auftrag_id)
    if auftrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag not found")
    return await assert_auftrag_sichtbar(
        db, current_user=current_user, tenant_id=tenant_id, auftrag=auftrag
    )
