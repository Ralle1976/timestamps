"""
TimeStamps Backend - Hilfe-Szenarien & Interaktive Wizard-Schritte Router (Pillar 4)

Liest globale Built-in-Szenarien (`tenant_id IS NULL`) sowie mandanteneigene
Szenarien (`tenant_id == current_tenant_id`). Schreibende Operationen (POST,
PATCH, PUT /steps, DELETE) erfordern strikt `require_tenant_admin`, sind auf
mandanteneigene Datensaetze begrenzt und schreiben `AuditLog` +
`AuditChangeHistory` in derselben Transaktion.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_tenant_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.help_scenario import HelpScenario, HelpWizardStep
from app.repositories.audit_repo import AuditRepo
from app.schemas.help_scenarios import (
    HelpScenarioCreateRequest,
    HelpScenarioDeleteResponse,
    HelpScenarioDetailResponse,
    HelpScenarioSummaryResponse,
    HelpScenarioUpdateRequest,
    HelpWizardStepResponse,
    HelpWizardStepsReplaceRequest,
    slugify_scenario_title,
)
from app.services.audit_history_helper import actor_role_for, record_change_history

router = APIRouter(prefix="/help/scenarios", tags=["Hilfe-Szenarien"])


def _step_response(step: HelpWizardStep) -> HelpWizardStepResponse:
    return HelpWizardStepResponse(
        id=step.id,
        scenario_id=step.scenario_id,
        step_order=int(step.step_order),
        title=step.title,
        body=step.body,
        route=step.route,
        target_selectors=list(step.target_selectors or []),
        action_type=step.action_type,  # type: ignore[arg-type]
        action_payload=dict(step.action_payload) if step.action_payload is not None else None,
        arrow_placement=step.arrow_placement,  # type: ignore[arg-type]
        mobile_hint=step.mobile_hint,
    )


def _summary_response(scenario: HelpScenario) -> HelpScenarioSummaryResponse:
    steps = list(getattr(scenario, "steps", None) or [])
    return HelpScenarioSummaryResponse(
        id=scenario.id,
        slug=scenario.slug,
        tenant_id=scenario.tenant_id,
        title=scenario.title,
        category=scenario.category,
        role_scope=list(scenario.role_scope or []),
        module_flag=scenario.module_flag,
        description=scenario.description,
        estimated_sec=int(scenario.estimated_sec),
        sort_order=int(scenario.sort_order),
        is_active=bool(scenario.is_active),
        version=int(scenario.version),
        step_count=len(steps),
        created_at=scenario.created_at,
        updated_at=scenario.updated_at,
    )


def _detail_response(scenario: HelpScenario) -> HelpScenarioDetailResponse:
    ordered_steps = sorted(
        list(getattr(scenario, "steps", None) or []),
        key=lambda s: int(s.step_order),
    )
    return HelpScenarioDetailResponse(
        id=scenario.id,
        slug=scenario.slug,
        tenant_id=scenario.tenant_id,
        title=scenario.title,
        category=scenario.category,
        role_scope=list(scenario.role_scope or []),
        module_flag=scenario.module_flag,
        description=scenario.description,
        estimated_sec=int(scenario.estimated_sec),
        sort_order=int(scenario.sort_order),
        is_active=bool(scenario.is_active),
        version=int(scenario.version),
        step_count=len(ordered_steps),
        created_at=scenario.created_at,
        updated_at=scenario.updated_at,
        steps=[_step_response(s) for s in ordered_steps],
    )


def _scenario_audit_dict(scenario: HelpScenario) -> Dict[str, Any]:
    return {
        "slug": scenario.slug,
        "tenant_id": str(scenario.tenant_id) if scenario.tenant_id else None,
        "title": scenario.title,
        "category": scenario.category,
        "role_scope": list(scenario.role_scope or []),
        "module_flag": scenario.module_flag,
        "description": scenario.description,
        "estimated_sec": int(scenario.estimated_sec),
        "sort_order": int(scenario.sort_order),
        "is_active": bool(scenario.is_active),
        "version": int(scenario.version),
    }


async def _load_visible_scenario(
    db: AsyncSession,
    *,
    id_or_slug: str,
    tenant_id: uuid.UUID,
) -> Optional[HelpScenario]:
    raw = (id_or_slug or "").strip()
    if not raw:
        return None
    try:
        parsed_id = uuid.UUID(raw)
        cond = HelpScenario.id == parsed_id
    except ValueError:
        cond = HelpScenario.slug == raw.lower()

    stmt = (
        select(HelpScenario)
        .options(selectinload(HelpScenario.steps))
        .where(
            cond,
            or_(HelpScenario.tenant_id == tenant_id, HelpScenario.tenant_id.is_(None)),
        )
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def _require_owned_scenario(
    db: AsyncSession,
    *,
    scenario_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> HelpScenario:
    stmt = (
        select(HelpScenario)
        .options(selectinload(HelpScenario.steps))
        .where(
            HelpScenario.id == scenario_id,
            or_(HelpScenario.tenant_id == tenant_id, HelpScenario.tenant_id.is_(None)),
        )
    )
    scenario = (await db.execute(stmt)).scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Hilfe-Szenario nicht gefunden",
        )
    if scenario.tenant_id is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail=(
                "Globale Standard-Szenarien sind mandantenübergreifend schreibgeschützt. "
                "Legen Sie ein eigenes Mandanten-Szenario an."
            ),
        )
    return scenario


@router.get("", response_model=List[HelpScenarioSummaryResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_help_scenarios(
    request: Request,
    module_flag: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    include_inactive: bool = Query(False),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet sichtbare Hilfe-Szenarien (global + mandanteneigen) mit optionalen Filtern."""
    stmt = (
        select(HelpScenario)
        .options(selectinload(HelpScenario.steps))
        .where(or_(HelpScenario.tenant_id == tenant_id, HelpScenario.tenant_id.is_(None)))
    )
    if not include_inactive:
        stmt = stmt.where(HelpScenario.is_active.is_(True))
    if module_flag is not None and module_flag.strip():
        stmt = stmt.where(HelpScenario.module_flag == module_flag.strip().lower())
    if category is not None and category.strip():
        stmt = stmt.where(HelpScenario.category == category.strip().lower())

    stmt = stmt.order_by(HelpScenario.sort_order.asc(), HelpScenario.title.asc())
    rows = list((await db.execute(stmt)).scalars().all())

    if role is not None and role.strip():
        wanted_role = role.strip()
        rows = [
            row
            for row in rows
            if not row.role_scope or wanted_role in list(row.role_scope)
        ]

    return [_summary_response(row) for row in rows]


@router.get("/{scenario_id_or_slug}", response_model=HelpScenarioDetailResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_help_scenario(
    request: Request,
    scenario_id_or_slug: str,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liefert ein Hilfe-Szenario inkl. sortierter Wizard-Schritte per UUID oder Slug."""
    scenario = await _load_visible_scenario(
        db,
        id_or_slug=scenario_id_or_slug,
        tenant_id=tenant_id,
    )
    if scenario is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Hilfe-Szenario nicht gefunden",
        )
    return _detail_response(scenario)


@router.post("", response_model=HelpScenarioDetailResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_help_scenario(
    request: Request,
    data: HelpScenarioCreateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Legt ein mandantenspezifisches Hilfe-Szenario (optional inkl. Schritten) an."""
    slug = data.slug or slugify_scenario_title(data.title)
    existing_id = (
        await db.execute(select(HelpScenario.id).where(HelpScenario.slug == slug))
    ).scalar_one_or_none()
    if existing_id is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Ein Hilfe-Szenario mit Slug '{slug}' existiert bereits.",
        )

    scenario = HelpScenario(
        slug=slug,
        tenant_id=tenant_id,
        title=data.title,
        category=data.category,
        role_scope=list(data.role_scope),
        module_flag=data.module_flag,
        description=data.description,
        estimated_sec=data.estimated_sec,
        sort_order=data.sort_order,
        is_active=data.is_active,
        version=1,
    )
    for st in sorted(data.steps, key=lambda x: x.step_order):
        scenario.steps.append(
            HelpWizardStep(
                step_order=st.step_order,
                title=st.title,
                body=st.body,
                route=st.route,
                target_selectors=list(st.target_selectors),
                action_type=st.action_type,
                action_payload=st.action_payload,
                arrow_placement=st.arrow_placement,
                mobile_hint=st.mobile_hint,
            )
        )

    db.add(scenario)
    await db.flush()

    after = _scenario_audit_dict(scenario)
    after["step_count"] = len(data.steps)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="create_help_scenario",
        entitaet_typ="help_scenario",
        entitaet_id=scenario.id,
        neuer_wert=after,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="help_scenario",
        entity_id=scenario.id,
        action="CREATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        after_dict=after,
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Hilfe-Szenario Slug oder Schrittreihenfolge kollidiert",
        ) from exc
    # Reload with selectinload so empty `steps` never triggers a lazy load (MissingGreenlet, #299).
    reloaded = (
        await db.execute(
            select(HelpScenario)
            .options(selectinload(HelpScenario.steps))
            .where(HelpScenario.id == scenario.id)
        )
    ).scalar_one()
    return _detail_response(reloaded)


@router.patch("/{scenario_id}", response_model=HelpScenarioDetailResponse)
@limiter.limit(RATE_LIMITS["update"])
async def update_help_scenario(
    request: Request,
    scenario_id: uuid.UUID,
    data: HelpScenarioUpdateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktualisiert Metadaten eines mandanteneigenen Hilfe-Szenarios."""
    scenario = await _require_owned_scenario(
        db,
        scenario_id=scenario_id,
        tenant_id=tenant_id,
    )
    before = _scenario_audit_dict(scenario)

    if data.title is not None:
        scenario.title = data.title
    if data.category is not None:
        scenario.category = data.category
    if data.role_scope is not None:
        scenario.role_scope = list(data.role_scope)
    if "module_flag" in data.model_fields_set:
        scenario.module_flag = data.module_flag
    if data.description is not None:
        scenario.description = data.description
    if data.estimated_sec is not None:
        scenario.estimated_sec = data.estimated_sec
    if data.sort_order is not None:
        scenario.sort_order = data.sort_order
    if data.is_active is not None:
        scenario.is_active = data.is_active

    scenario.version = int(scenario.version or 1) + 1
    scenario.updated_at = datetime.now(timezone.utc)
    await db.flush()

    after = _scenario_audit_dict(scenario)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="update_help_scenario",
        entitaet_typ="help_scenario",
        entitaet_id=scenario.id,
        alt_wert=before,
        neuer_wert=after,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="help_scenario",
        entity_id=scenario.id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        before_dict=before,
        after_dict=after,
    )
    await db.commit()
    return _detail_response(scenario)


@router.put("/{scenario_id}/steps", response_model=HelpScenarioDetailResponse)
@limiter.limit(RATE_LIMITS["update"])
async def replace_help_scenario_steps(
    request: Request,
    scenario_id: uuid.UUID,
    data: HelpWizardStepsReplaceRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Ersetzt die geordneten Wizard-Schritte eines mandanteneigenen Hilfe-Szenarios."""
    scenario = await _require_owned_scenario(
        db,
        scenario_id=scenario_id,
        tenant_id=tenant_id,
    )
    before_steps = [
        {"step_order": s.step_order, "title": s.title, "route": s.route}
        for s in sorted(list(scenario.steps or []), key=lambda x: int(x.step_order))
    ]

    # Erst alte Schritte per delete-orphan flushen, damit (scenario_id, step_order)
    # beim Neuanlegen auf PostgreSQL nie kollidiert (kein Bulk-DELETE + StaleDataError).
    scenario.steps.clear()
    await db.flush()

    new_steps: List[HelpWizardStep] = []
    for st in sorted(data.steps, key=lambda x: x.step_order):
        step_row = HelpWizardStep(
            scenario_id=scenario.id,
            step_order=st.step_order,
            title=st.title,
            body=st.body,
            route=st.route,
            target_selectors=list(st.target_selectors),
            action_type=st.action_type,
            action_payload=st.action_payload,
            arrow_placement=st.arrow_placement,
            mobile_hint=st.mobile_hint,
        )
        scenario.steps.append(step_row)
        db.add(step_row)
        new_steps.append(step_row)

    scenario.version = int(scenario.version or 1) + 1
    scenario.updated_at = datetime.now(timezone.utc)
    await db.flush()

    after_steps = [
        {"step_order": s.step_order, "title": s.title, "route": s.route}
        for s in new_steps
    ]
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="replace_help_scenario_steps",
        entitaet_typ="help_scenario",
        entitaet_id=scenario.id,
        alt_wert={"steps": before_steps, "version": int(scenario.version) - 1},
        neuer_wert={"steps": after_steps, "version": int(scenario.version)},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="help_scenario",
        entity_id=scenario.id,
        action="UPDATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        before_dict={"steps": before_steps},
        after_dict={"steps": after_steps},
    )
    await db.commit()
    return _detail_response(scenario)


@router.delete("/{scenario_id}", response_model=HelpScenarioDeleteResponse)
@limiter.limit(RATE_LIMITS["delete"])
async def delete_help_scenario(
    request: Request,
    scenario_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Loescht ein mandanteneigenes Hilfe-Szenario inkl. AuditLog in derselben Transaktion."""
    scenario = await _require_owned_scenario(
        db,
        scenario_id=scenario_id,
        tenant_id=tenant_id,
    )
    before = _scenario_audit_dict(scenario)
    before["step_count"] = len(list(scenario.steps or []))

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="delete_help_scenario",
        entitaet_typ="help_scenario",
        entitaet_id=scenario.id,
        alt_wert=before,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="help_scenario",
        entity_id=scenario.id,
        action="DELETE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        before_dict=before,
    )
    await db.delete(scenario)
    await db.commit()
    return HelpScenarioDeleteResponse(deleted=True, id=scenario_id)
