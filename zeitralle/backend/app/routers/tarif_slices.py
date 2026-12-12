"""§12.3 Tarif Rate Slices (valid_from future scheduling) & Generic Audit Change History API."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import normalize_abteilung, resolve_department_scope
from app.core.auth import TokenPayload, get_current_user, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.domain.calc_engine import TarifRateSlice, build_audit_change_record, partition_slices
from app.models.audit_change_history import AuditChangeHistory, TarifRateSliceModel
from app.repositories.audit_repo import AuditRepo

router = APIRouter(tags=["Historie & Stichtag (§12.3)"])

_HR_ADMIN_READ_ROLES = frozenset({"admin", "sachbearbeiter_lohn", "pruefer_readonly"})


async def _require_hr_or_admin_scope(
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TokenPayload:
    """Tenant-wide Tarif/Audit-Einsicht nur fuer Admin oder zentrale Lohn-Sachbearbeitung."""
    mitarbeiter = getattr(current_user, "mitarbeiter", None)
    role = getattr(mitarbeiter, "rolle", None) if mitarbeiter else None
    if not mitarbeiter or not getattr(mitarbeiter, "is_active", True) or role not in _HR_ADMIN_READ_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Zugriff auf Tarifsaetze und Aenderungshistorie nur fuer Admin oder zentrale HR/Lohn-Rolle",
        )
    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide or (
        role == "sachbearbeiter_lohn" and normalize_abteilung(getattr(mitarbeiter, "abteilung", None)) is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operative oder abteilungsgebundene Rollen haben keinen tenant-weiten Tarif-/Audit-Zugriff",
        )
    return current_user


class TarifSliceCreateRequest(BaseModel):
    entity_type: str = Field(pattern=r"^(tarif_rate|leistung_rate|qualifikation_rate)$")
    entity_id: UUID
    code: str = Field(..., min_length=1, max_length=64)
    label: str = Field(..., min_length=1, max_length=160)
    hourly_rate_eur: Decimal = Field(..., gt=0, le=9999)
    valid_from: date
    valid_to: Optional[date] = None
    reason: str = Field(..., min_length=5, max_length=500)


def _serialize_slice(row: TarifRateSliceModel) -> Dict[str, Any]:
    return {
        "id": str(row.id),
        "entity_type": row.entity_type,
        "entity_id": str(row.entity_id),
        "code": row.code,
        "label": row.label,
        "hourly_rate_eur": str(Decimal(row.hourly_rate_eur).quantize(Decimal("0.01"))),
        "valid_from": row.valid_from.isoformat(),
        "valid_to": row.valid_to.isoformat() if row.valid_to else None,
        "reason": row.reason,
        "created_at_utc": row.created_at_utc.isoformat() if row.created_at_utc else None,
    }


@router.get("/tarif-slices")
@limiter.limit(RATE_LIMITS["history"])
async def list_tarif_slices(
    request: Request,
    entity_type: Optional[str] = Query(None),
    entity_id: Optional[UUID] = Query(None),
    reference_date: Optional[date] = Query(None),
    current_user: TokenPayload = Depends(_require_hr_or_admin_scope),
    db: AsyncSession = Depends(get_db),
):
    """List valid_from rate slices partitioned into current, scheduled (future) and historical."""
    stmt = (
        select(TarifRateSliceModel)
        .where(
            TarifRateSliceModel.tenant_id == current_user.tenant_id,
            TarifRateSliceModel.is_active.is_(True),
        )
        .order_by(TarifRateSliceModel.valid_from.asc())
    )
    if entity_type:
        stmt = stmt.where(TarifRateSliceModel.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(TarifRateSliceModel.entity_id == entity_id)

    rows = list((await db.execute(stmt)).scalars().all())
    ref = reference_date or date.today()
    by_entity: Dict[tuple, List[TarifRateSliceModel]] = {}
    for r in rows:
        by_entity.setdefault((r.entity_type, str(r.entity_id)), []).append(r)

    current_list: List[Dict[str, Any]] = []
    scheduled_list: List[Dict[str, Any]] = []
    historical_list: List[Dict[str, Any]] = []

    for group_rows in by_entity.values():
        domain_slices = [
            TarifRateSlice(
                slice_id=str(r.id),
                entity_type=r.entity_type,
                entity_id=str(r.entity_id),
                code=r.code,
                label=r.label,
                hourly_rate_eur=Decimal(r.hourly_rate_eur),
                valid_from=r.valid_from,
                valid_to=r.valid_to,
                reason=r.reason,
            )
            for r in group_rows
        ]
        by_id = {str(r.id): r for r in group_rows}
        buckets = partition_slices(domain_slices, ref)
        if buckets["current"] is not None:
            current_list.append(_serialize_slice(by_id[buckets["current"].slice_id]))
        for s in buckets["scheduled"]:
            scheduled_list.append(_serialize_slice(by_id[s.slice_id]))
        for h in buckets["historical"]:
            historical_list.append(_serialize_slice(by_id[h.slice_id]))

    return {
        "reference_date": ref.isoformat(),
        "current": current_list,
        "scheduled": scheduled_list,
        "historical": historical_list,
        "all": [_serialize_slice(r) for r in rows],
    }


@router.post("/tarif-slices", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_tarif_slice(
    request: Request,
    data: TarifSliceCreateRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    """Schedule a current or future effective-dated rate slice without mutating past dates."""
    if data.valid_to is not None and data.valid_to < data.valid_from:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "VALID_TO_BEFORE_VALID_FROM")

    existing_rows = list(
        (
            await db.execute(
                select(TarifRateSliceModel)
                .where(
                    TarifRateSliceModel.tenant_id == current_user.tenant_id,
                    TarifRateSliceModel.entity_type == data.entity_type,
                    TarifRateSliceModel.entity_id == data.entity_id,
                    TarifRateSliceModel.is_active.is_(True),
                )
                .order_by(TarifRateSliceModel.valid_from.desc())
            )
        )
        .scalars()
        .all()
    )

    for ex in existing_rows:
        if ex.valid_from == data.valid_from:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "SLICE_OVERLAP: Stichtag existiert bereits fuer diese Entitaet",
            )
        if ex.valid_to is not None:
            new_end = data.valid_to or date.max
            if ex.valid_from <= new_end and data.valid_from <= ex.valid_to:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    "SLICE_OVERLAP: Gueltigkeitszeitraum ueberschneidet einen bestehenden Slice",
                )
        elif ex.valid_from > data.valid_from:
            if data.valid_to is None or data.valid_to >= ex.valid_from:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    "SLICE_OVERLAP: Zeitraum ueberschneidet eine nachfolgende offene Tarifstufe",
                )

    for ex in existing_rows:
        if ex.valid_to is None and ex.valid_from < data.valid_from:
            ex.valid_to = data.valid_from - timedelta(days=1)

    prev = existing_rows[0] if existing_rows else None
    before_json = (
        {
            "hourly_rate_eur": str(Decimal(prev.hourly_rate_eur).quantize(Decimal("0.01"))),
            "valid_from": prev.valid_from.isoformat(),
            "label": prev.label,
        }
        if prev is not None
        else None
    )

    now = datetime.now(timezone.utc)
    row = TarifRateSliceModel(
        id=uuid4(),
        tenant_id=current_user.tenant_id,
        entity_type=data.entity_type,
        entity_id=data.entity_id,
        code=data.code.strip(),
        label=data.label.strip(),
        hourly_rate_eur=data.hourly_rate_eur,
        valid_from=data.valid_from,
        valid_to=data.valid_to,
        reason=data.reason.strip(),
        is_active=True,
        created_by=current_user.user_id,
        created_at_utc=now,
    )
    db.add(row)
    await db.flush()
    after_json = {
        "hourly_rate_eur": str(Decimal(data.hourly_rate_eur).quantize(Decimal("0.01"))),
        "valid_from": data.valid_from.isoformat(),
        "label": row.label,
    }
    rec = build_audit_change_record(
        tenant_id=current_user.tenant_id,
        entity_type=data.entity_type,
        entity_id=str(data.entity_id),
        action="SCHEDULE_RATE_SLICE",
        actor_user_id=current_user.user_id,
        actor_role=current_user.mitarbeiter.rolle if current_user.mitarbeiter else "admin",
        changed_at_utc=now,
        valid_from_date=data.valid_from,
        reason=data.reason,
        before_json=before_json,
        after_json=after_json,
    )
    db.add(
        AuditChangeHistory(
            tenant_id=rec.tenant_id,
            entity_type=rec.entity_type,
            entity_id=rec.entity_id,
            action=rec.action,
            actor_user_id=rec.actor_user_id,
            actor_role=rec.actor_role,
            changed_at_utc=rec.changed_at_utc,
            valid_from_date=rec.valid_from_date,
            reason=rec.reason,
            before_json=rec.before_json,
            after_json=rec.after_json,
            changed_fields=list(rec.changed_fields),
        )
    )
    await AuditRepo(db).log(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        aktion="tarif_slice_erstellt",
        entitaet_typ=data.entity_type,
        entitaet_id=data.entity_id,
        alt_wert=before_json,
        neuer_wert={**after_json, "valid_to": data.valid_to.isoformat() if data.valid_to else None, "reason": data.reason.strip()},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return _serialize_slice(row)


@router.get("/audit-history")
@limiter.limit(RATE_LIMITS["history"])
async def list_audit_change_history(
    request: Request,
    entity_type: Optional[str] = Query(None),
    entity_id: Optional[str] = Query(None),
    actor_user_id: Optional[UUID] = Query(None),
    feld: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    current_user: TokenPayload = Depends(_require_hr_or_admin_scope),
    db: AsyncSession = Depends(get_db),
):
    """Generic append-only §12.3 change history viewer with field/actor filters."""
    stmt = (
        select(AuditChangeHistory)
        .where(AuditChangeHistory.tenant_id == current_user.tenant_id)
        .order_by(AuditChangeHistory.changed_at_utc.desc())
        .limit(limit)
    )
    if entity_type:
        stmt = stmt.where(AuditChangeHistory.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditChangeHistory.entity_id == entity_id)
    if actor_user_id:
        stmt = stmt.where(AuditChangeHistory.actor_user_id == actor_user_id)
    if feld:
        stmt = stmt.where(AuditChangeHistory.changed_fields.contains([feld]))

    rows = list((await db.execute(stmt)).scalars().all())
    return {
        "total": len(rows),
        "items": [
            {
                "id": str(r.id),
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "action": r.action,
                "actor_user_id": str(r.actor_user_id) if r.actor_user_id else None,
                "actor_role": r.actor_role,
                "changed_at_utc": r.changed_at_utc.isoformat(),
                "valid_from_date": r.valid_from_date.isoformat() if r.valid_from_date else None,
                "reason": r.reason,
                "before_json": r.before_json,
                "after_json": r.after_json,
                "changed_fields": list(r.changed_fields or []),
            }
            for r in rows
        ],
    }
