"""
TimeStamps Backend - Kolonnen Router
CRUD for crews/teams incl. memberships (kolonne_mitglied, ORG-014)

Persistenz (D3): Repo-Pattern wie antraege.py — Schreiboperationen
flushen im Router-Kontext, AuditLog atomar in derselben Transaktion,
ein Commit am Ende (GoBD). Umlaut-Mapping: API-Feld `kolonnenführer_id`
(Schema) <-> ORM-Spalte `kolonnenfuehrer_id` — explizit in
_kolonne_response aufgelöst.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from app.core.limiter import limiter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from app.models.schemas import (
    KolonneCreateRequest,
    KolonneMitgliedAddRequest,
    KolonneMitgliedResponse,
    KolonneResponse,
)
from app.core.auth import get_current_user, get_current_tenant_id, require_admin, TokenPayload
from app.core.abteilung_rbac import load_allowed_kolonne_ids, resolve_department_scope
from app.db.database import get_db
from app.repositories.kolonne_repo import KolonneRepo, MitgliedschaftExistiertError
from app.repositories.audit_repo import AuditRepo
from app.routers.kolonnen_mapping import kolonne_response, mitglied_response
from app.core.rate_limits import RATE_LIMITS
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/kolonnen", tags=["Kolonnen"])


async def _validate_fuehrer(repo: KolonneRepo, tenant_id: uuid.UUID, fuehrer_id: uuid.UUID):
    """Kolonnenführer muss ein Mitarbeiter des eigenen Mandanten sein."""
    mitarbeiter = await repo.get_mitarbeiter(tenant_id=tenant_id, user_id=fuehrer_id)
    if mitarbeiter is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="kolonnenführer_id references no employee in this tenant",
        )


async def _enforce_kolonne_read_scope(
    db: AsyncSession,
    current_user: TokenPayload,
    kolonne_id: Optional[uuid.UUID] = None,
) -> Optional[set[uuid.UUID]]:
    """Resolve allowed kolonne IDs and optionally enforce access to a specific kolonne."""
    if not (
        isinstance(current_user, TokenPayload)
        or getattr(current_user, "mitarbeiter", None) is not None
    ):
        return None

    scope = await resolve_department_scope(db, current_user)
    primary_kol = getattr(getattr(current_user, "mitarbeiter", None), "kolonne_id", None)
    allowed_kols = await load_allowed_kolonne_ids(db, scope, primary_kol)
    if kolonne_id is not None and allowed_kols is not None and kolonne_id not in allowed_kols:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Zugriff außerhalb der eigenen Abteilung oder Kolonne nicht erlaubt",
        )
    return allowed_kols


# =============================================================================
# LIST KOLONNEN
# =============================================================================


@router.get("", response_model=List[KolonneResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_kolonnen(
    request: Request,
    is_active: Optional[bool] = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """List kolonnen of the tenant (optional is_active filter), scoped by department/crew RBAC."""
    allowed_kols = await _enforce_kolonne_read_scope(db, current_user)
    kolonnen = await KolonneRepo(db).list(tenant_id=tenant_id, is_active=is_active)
    if allowed_kols is not None:
        kolonnen = [k for k in kolonnen if k.id in allowed_kols]
    return [kolonne_response(k) for k in kolonnen]


# =============================================================================
# CREATE KOLONNE (ADMIN ONLY)
# =============================================================================


@router.post("", response_model=KolonneResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_kolonne(
    request: Request,
    data: KolonneCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Create a kolonne — admin only. kolonnenführer_id (Umlaut im Schema)
    wird gegen den Mandanten validiert. Der Führer erhält automatisch eine
    Mitgliedschaft (rolle='fuehrer', ist_haupt=True) inkl. Sync der
    Legacy-Spalte mitarbeiter.kolonne_id."""
    logger.info(
        "create_kolonne",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        name=data.name,
    )

    repo = KolonneRepo(db)

    if data.kolonnenführer_id is not None:
        await _validate_fuehrer(repo, tenant_id, data.kolonnenführer_id)

    try:
        kolonne = await repo.create(
            tenant_id=tenant_id,
            name=data.name,
            beschreibung=data.beschreibung,
            kolonnenfuehrer_id=data.kolonnenführer_id,
        )

        if data.kolonnenführer_id is not None:
            await repo.add_mitglied(
                tenant_id=tenant_id,
                kolonne_id=kolonne.id,
                user_id=data.kolonnenführer_id,
                rolle="fuehrer",
                ist_haupt=True,
            )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="create_kolonne",
            entitaet_typ="kolonne",
            entitaet_id=kolonne.id,
            neuer_wert={
                "name": data.name,
                "kolonnenfuehrer_id": str(data.kolonnenführer_id) if data.kolonnenführer_id else None,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except IntegrityError:
        await db.rollback()
        # unique_tenant_kolonne_name
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Kolonne with this name already exists in the tenant",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "create_kolonne_persist_failed",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
        )
        raise

    return kolonne_response(kolonne)


# =============================================================================
# GET SINGLE KOLONNE
# =============================================================================


@router.get("/{kolonne_id}", response_model=KolonneResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_kolonne(
    request: Request,
    kolonne_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Get a single kolonne incl. memberships. Cross-tenant access
    returns 404 (no information leak)."""
    repo = KolonneRepo(db)
    kolonne = await repo.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if kolonne is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kolonne not found")

    await _enforce_kolonne_read_scope(db, current_user, kolonne_id=kolonne.id)
    mitglieder = await repo.list_mitglieder(tenant_id=tenant_id, kolonne_id=kolonne_id)
    return kolonne_response(
        kolonne,
        mitglieder=[mitglied_response(m, name) for m, name in mitglieder],
    )


# =============================================================================
# UPDATE KOLONNE (ADMIN ONLY)
# =============================================================================


@router.patch("/{kolonne_id}", response_model=KolonneResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_kolonne(
    request: Request,
    kolonne_id: uuid.UUID,
    data: KolonneCreateRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Update a kolonne — admin only (name/beschreibung/kolonnenführer_id).
    Mitgliedschaften werden bewusst nicht automatisch umgeschrieben —
    dafür gibt es die members-Endpunkte."""
    logger.info(
        "update_kolonne",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        kolonne_id=str(kolonne_id),
    )

    repo = KolonneRepo(db)

    if data.kolonnenführer_id is not None:
        await _validate_fuehrer(repo, tenant_id, data.kolonnenführer_id)

    existing = await repo.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kolonne not found")

    old_values = {
        "name": existing.name,
        "beschreibung": existing.beschreibung,
        "kolonnenfuehrer_id": str(existing.kolonnenfuehrer_id) if existing.kolonnenfuehrer_id else None,
    }

    try:
        old_fuehrer_id = existing.kolonnenfuehrer_id
        updated = await repo.update(
            tenant_id=tenant_id,
            kolonne_id=kolonne_id,
            name=data.name,
            beschreibung=data.beschreibung,
            kolonnenfuehrer_id=data.kolonnenführer_id,
        )

        # Fuehrer-Wechsel direkt in kolonne_mitglied synchronisieren,
        # damit Teams/Kolonnenbuchung/Schichtplan sofort stimmen.
        if data.kolonnenführer_id != old_fuehrer_id:
            if old_fuehrer_id is not None:
                old_memberships = await repo.list_mitglieder(
                    tenant_id=tenant_id, kolonne_id=kolonne_id
                )
                for om in old_memberships:
                    if om.user_id == old_fuehrer_id and om.rolle == "fuehrer":
                        om.rolle = "mitglied"
            if data.kolonnenführer_id is not None:
                existing_memberships = await repo.list_mitglieder(
                    tenant_id=tenant_id, kolonne_id=kolonne_id
                )
                target_member = next(
                    (m for m in existing_memberships if m.user_id == data.kolonnenführer_id),
                    None,
                )
                if target_member is not None:
                    target_member.rolle = "fuehrer"
                    target_member.ist_haupt = True
                else:
                    try:
                        await repo.add_mitglied(
                            tenant_id=tenant_id,
                            kolonne_id=kolonne_id,
                            user_id=data.kolonnenführer_id,
                            rolle="fuehrer",
                            ist_haupt=True,
                        )
                    except MitgliedschaftExistiertError:
                        pass
                emp = await repo.get_mitarbeiter(
                    tenant_id=tenant_id, user_id=data.kolonnenführer_id
                )
                if emp is not None and emp.kolonne_id is None:
                    emp.kolonne_id = kolonne_id
            await db.flush()

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="update_kolonne",
            entitaet_typ="kolonne",
            entitaet_id=kolonne_id,
            alt_wert=old_values,
            neuer_wert={
                "name": data.name,
                "beschreibung": data.beschreibung,
                "kolonnenfuehrer_id": str(data.kolonnenführer_id) if data.kolonnenführer_id else None,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Kolonne with this name already exists in the tenant",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "update_kolonne_persist_failed",
            tenant_id=str(tenant_id),
            kolonne_id=str(kolonne_id),
        )
        raise

    return kolonne_response(updated)


# =============================================================================
# DEACTIVATE KOLONNE (ADMIN ONLY, SOFT DELETE)
# =============================================================================


@router.delete("/{kolonne_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def deactivate_kolonne(
    request: Request,
    kolonne_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Soft delete (is_active=False) — preserves historical data integrity."""
    repo = KolonneRepo(db)
    existing = await repo.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kolonne not found")

    try:
        await repo.soft_delete(tenant_id=tenant_id, kolonne_id=kolonne_id)

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="deactivate_kolonne",
            entitaet_typ="kolonne",
            entitaet_id=kolonne_id,
            alt_wert={"is_active": True},
            neuer_wert={"is_active": False},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "deactivate_kolonne_persist_failed",
            tenant_id=str(tenant_id),
            kolonne_id=str(kolonne_id),
        )
        raise

    return None


# =============================================================================
# LIST KOLONNE MEMBERS
# =============================================================================


@router.get("/{kolonne_id}/members", response_model=List[KolonneMitgliedResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_kolonne_members(
    request: Request,
    kolonne_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """List memberships of a kolonne (kolonne_mitglied, ORG-014)."""
    repo = KolonneRepo(db)
    kolonne = await repo.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if kolonne is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kolonne not found")

    await _enforce_kolonne_read_scope(db, current_user, kolonne_id=kolonne.id)
    mitglieder = await repo.list_mitglieder(tenant_id=tenant_id, kolonne_id=kolonne_id)
    return [mitglied_response(m, name) for m, name in mitglieder]


# =============================================================================
# ADD KOLONNE MEMBER (ADMIN ONLY)
# =============================================================================


@router.post(
    "/{kolonne_id}/members",
    response_model=KolonneMitgliedResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def add_kolonne_member(
    request: Request,
    kolonne_id: uuid.UUID,
    data: KolonneMitgliedAddRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Add a membership — admin only. Validiert user_id gegen den Mandanten.
    ist_haupt=True entfernt die bisherige Haupt-Kolonne des Users und
    synchronisiert mitarbeiter.kolonne_id (Legacy-Spalte)."""
    repo = KolonneRepo(db)

    kolonne = await repo.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if kolonne is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kolonne not found")

    mitarbeiter = await repo.get_mitarbeiter(tenant_id=tenant_id, user_id=data.user_id)
    if mitarbeiter is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="user_id references no employee in this tenant",
        )

    try:
        mitglied = await repo.add_mitglied(
            tenant_id=tenant_id,
            kolonne_id=kolonne_id,
            user_id=data.user_id,
            rolle=data.rolle,
            ist_haupt=data.ist_haupt,
            gueltig_von=data.gueltig_von,
            gueltig_bis=data.gueltig_bis,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="add_kolonne_member",
            entitaet_typ="kolonne_mitglied",
            entitaet_id=mitglied.id,
            neuer_wert={
                "kolonne_id": str(kolonne_id),
                "user_id": str(data.user_id),
                "rolle": data.rolle,
                "ist_haupt": data.ist_haupt,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except MitgliedschaftExistiertError:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="User is already a member of this kolonne",
        )
    except Exception:
        await db.rollback()
        logger.error(
            "add_kolonne_member_persist_failed",
            tenant_id=str(tenant_id),
            kolonne_id=str(kolonne_id),
            user_id=str(data.user_id),
        )
        raise

    return mitglied_response(mitglied, mitarbeiter.name)


# =============================================================================
# REMOVE KOLONNE MEMBER (ADMIN ONLY)
# =============================================================================


@router.delete("/{kolonne_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def remove_kolonne_member(
    request: Request,
    kolonne_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Remove a membership — admin only. Zeigt mitarbeiter.kolonne_id auf diese
    Kolonne, wird sie geleert - sonst bliebe die Person ohne Mitgliedschaftszeile
    im Kolonnenkreis von Matrix und Kollisionsprüfung (#216)."""
    repo = KolonneRepo(db)

    kolonne = await repo.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
    if kolonne is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kolonne not found")

    mitglied = await repo.get_mitgliedschaft(
        tenant_id=tenant_id, kolonne_id=kolonne_id, user_id=user_id
    )
    if mitglied is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")

    try:
        _, haupt_geleert = await repo.remove_mitglied(
            tenant_id=tenant_id, kolonne_id=kolonne_id, user_id=user_id
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="remove_kolonne_member",
            entitaet_typ="kolonne_mitglied",
            entitaet_id=mitglied.id,
            alt_wert={
                "kolonne_id": str(kolonne_id),
                "user_id": str(user_id),
                "rolle": mitglied.rolle,
                "ist_haupt": mitglied.ist_haupt,
                "haupt_kolonne_geleert": haupt_geleert,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "remove_kolonne_member_persist_failed",
            tenant_id=str(tenant_id),
            kolonne_id=str(kolonne_id),
            user_id=str(user_id),
        )
        raise

    return None
