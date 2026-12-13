"""D1 Conflict Inbox (3-Button Auto-Pause + 30d counter) & §12.2 M4->D1->R8 Nachbearbeitung Gate."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    assert_target_user_access,
    load_scoped_user_ids,
    resolve_department_scope,
)
from app.core.auth import (
    ADMIN_ROLES,
    TokenPayload,
    get_current_user,
    require_backoffice,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.domain.calc_engine import build_audit_change_record
from app.models.audit_change_history import AuditChangeHistory
from app.models.auftrag import Auftrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag
from app.models.zeiteintrag import Zeiteintrag

router = APIRouter(prefix="/inbox", tags=["Inbox & Nachbearbeitung (D1 / §12.2)"])

OVERRIDE_CODES = {"NOTFALL", "BETONAGE", "KUNDENBETRIEB", "STOERUNGSDIENST"}


class CreateAutoPauseRequest(BaseModel):
    user_id: UUID
    work_date: date
    raw_gross_min: int = Field(..., ge=1, le=1440)
    recorded_break_min: int = Field(0, ge=0, le=300)
    auto_break_min: int = Field(..., ge=1, le=90)
    raw_order_min: int = Field(0, ge=0, le=1440)
    auftrag_id: Optional[UUID] = None


class ResolveRealBreakRequest(BaseModel):
    break_start_utc: datetime
    break_end_utc: datetime
    reason: str = Field(..., min_length=5, max_length=500)


class OverrideWorkedThroughRequest(BaseModel):
    override_reason_code: str = Field(..., min_length=3, max_length=64)
    reason: str = Field(..., min_length=5, max_length=500)


class CreateNachbearbeitungRequest(BaseModel):
    work_date: date
    zeiteintrag_id: Optional[UUID] = None
    edit_kind: str = Field(pattern=r"^(MISSING_BREAK|CLOCK_OUT|CLOCK_IN|WORKED_THROUGH_OVERRIDE)$")
    before_json: Dict[str, Any] = Field(default_factory=dict)
    after_json: Dict[str, Any]
    reason: str = Field(..., min_length=5, max_length=500)


class DecisionReasonRequest(BaseModel):
    decision_reason: Optional[str] = Field(default=None, max_length=500)


def _require_inbox_actor(current_user: TokenPayload) -> str:
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else None
    if rolle not in (*ADMIN_ROLES, "sachbearbeiter_lohn", "disponent", "projektleiter", "kolonnenführer"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "INBOX_DECISION_FORBIDDEN")
    return rolle or "admin"


async def _enforce_inbox_target_scope(
    db: AsyncSession,
    current_user: TokenPayload,
    target_user_id: UUID,
    *,
    allow_self: bool = False,
) -> None:
    if not allow_self and target_user_id == current_user.user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={"code": "TWO_ACCOUNT_RULE_NO_SELF_DECISION"},
        )
    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        await assert_target_user_access(
            db, scope, target_user_id, for_write=True, allow_self=allow_self
        )


async def _ensure_period_not_closed(db: AsyncSession, tenant_id: UUID, work_date: date) -> None:
    hit = (
        await db.execute(
            select(Monatsabschluss).where(
                Monatsabschluss.tenant_id == tenant_id,
                Monatsabschluss.jahr == work_date.year,
                Monatsabschluss.monat == work_date.month,
                Monatsabschluss.stufe == "lohn",
            )
        )
    ).scalars().first()
    if hit is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={"code": "PERIOD_LOCKED_RETRO_REQUIRED", "period": work_date.strftime("%Y-%m")},
        )


def _record_history(
    db: AsyncSession,
    *,
    current_user: TokenPayload,
    entity_type: str,
    entity_id: str,
    action: str,
    reason: str,
    before_json: Optional[Dict[str, Any]],
    after_json: Optional[Dict[str, Any]],
    valid_from: Optional[date] = None,
) -> None:
    rec = build_audit_change_record(
        tenant_id=current_user.tenant_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor_user_id=current_user.user_id,
        actor_role=current_user.mitarbeiter.rolle if current_user.mitarbeiter else "admin",
        changed_at_utc=datetime.now(timezone.utc),
        valid_from_date=valid_from,
        reason=reason,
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


@router.get("/overview")
@limiter.limit(RATE_LIMITS["history"])
async def inbox_overview(
    request: Request,
    current_user: TokenPayload = Depends(require_backoffice),
    db: AsyncSession = Depends(get_db),
):
    """D1 Inbox combining Auto-Pause conflicts (with 30d repeat counter), PENDING_APPROVAL edits & R8 counts."""
    tid = current_user.tenant_id
    scope = await resolve_department_scope(db, current_user)
    allowed_user_ids = await load_scoped_user_ids(db, scope)
    if allowed_user_ids is not None and not allowed_user_ids:
        return {
            "auto_pause_konflikte": [],
            "nachbearbeitungen": [],
            "r8_summary": {
                "red_blockers": 0,
                "auto_break_unreviewed": 0,
                "reminded_employee": 0,
                "pending_approval": 0,
            },
        }

    today = date.today()
    cutoff_30d = today - timedelta(days=30)

    k_stmt = select(AutoPauseKonflikt).where(AutoPauseKonflikt.tenant_id == tid)
    r_stmt = select(AutoPauseKonflikt.user_id, func.count(AutoPauseKonflikt.id)).where(
        AutoPauseKonflikt.tenant_id == tid,
        AutoPauseKonflikt.work_date >= cutoff_30d,
    )
    n_stmt = select(NachbearbeitungAntrag).where(NachbearbeitungAntrag.tenant_id == tid)
    if allowed_user_ids is not None:
        uid_list = list(allowed_user_ids)
        k_stmt = k_stmt.where(AutoPauseKonflikt.user_id.in_(uid_list))
        r_stmt = r_stmt.where(AutoPauseKonflikt.user_id.in_(uid_list))
        n_stmt = n_stmt.where(NachbearbeitungAntrag.user_id.in_(uid_list))

    konflikte = list(
        (
            await db.execute(
                k_stmt.order_by(
                    AutoPauseKonflikt.work_date.desc(),
                    AutoPauseKonflikt.created_at_utc.desc(),
                ).limit(100)
            )
        )
        .scalars()
        .all()
    )

    repeat_rows = (
        await db.execute(r_stmt.group_by(AutoPauseKonflikt.user_id))
    ).all()
    repeat_map = {str(uid): int(cnt) for uid, cnt in repeat_rows}

    nachb = list(
        (
            await db.execute(
                n_stmt.order_by(NachbearbeitungAntrag.created_at_utc.desc()).limit(100)
            )
        )
        .scalars()
        .all()
    )

    user_ids = {k.user_id for k in konflikte} | {n.user_id for n in nachb}
    names: Dict[str, str] = {}
    if user_ids:
        people = (
            await db.execute(
                select(Mitarbeiter).where(Mitarbeiter.tenant_id == tid, Mitarbeiter.id.in_(list(user_ids)))
            )
        ).scalars().all()
        names = {str(p.id): p.full_name for p in people}

    auto_pause_items = [
        {
            "id": str(k.id),
            "user_id": str(k.user_id),
            "user_name": names.get(str(k.user_id), "Mitarbeiter"),
            "work_date": k.work_date.isoformat(),
            "raw_gross_min": k.raw_gross_min,
            "recorded_break_min": k.recorded_break_min,
            "auto_break_min": k.auto_break_min,
            "raw_order_min": k.raw_order_min,
            "effective_order_min": k.effective_order_min,
            "state": k.state,
            "repeat_count_30d": repeat_map.get(str(k.user_id), 1),
            "reminded_count": k.reminded_count,
            "override_reason_code": k.override_reason_code,
            "reason": k.reason,
        }
        for k in konflikte
    ]

    pending_edits = [
        {
            "id": str(n.id),
            "user_id": str(n.user_id),
            "user_name": names.get(str(n.user_id), "Mitarbeiter"),
            "zeiteintrag_id": str(n.zeiteintrag_id) if n.zeiteintrag_id else None,
            "work_date": n.work_date.isoformat(),
            "edit_kind": n.edit_kind,
            "before_json": n.before_json,
            "after_json": n.after_json,
            "reason": n.reason,
            "status": n.status,
            "decision_reason": n.decision_reason,
            "created_at_utc": n.created_at_utc.isoformat(),
        }
        for n in nachb
    ]

    red_auto = sum(1 for item in auto_pause_items if item["state"] == "AUTO_BREAK_UNREVIEWED")
    yellow_reminded = sum(1 for item in auto_pause_items if item["state"] == "REMINDED_EMPLOYEE")
    pending_count = sum(1 for item in pending_edits if item["status"] == "PENDING_APPROVAL")
    return {
        "auto_pause_konflikte": auto_pause_items,
        "nachbearbeitungen": pending_edits,
        "r8_summary": {
            "red_blockers": red_auto + pending_count,
            "auto_break_unreviewed": red_auto,
            "reminded_employee": yellow_reminded,
            "pending_approval": pending_count,
        },
    }


@router.post("/auto-pause", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_auto_pause_konflikt(
    request: Request,
    data: CreateAutoPauseRequest,
    current_user: TokenPayload = Depends(require_backoffice),
    db: AsyncSession = Depends(get_db),
):
    """Register an open Auto-Pause conflict ticket (order stays unclipped until resolved)."""
    _require_inbox_actor(current_user)
    scope = await resolve_department_scope(db, current_user)
    await assert_target_user_access(
        db, scope, data.user_id, for_write=True, allow_self=True
    )
    if data.auftrag_id is not None:
        auftrag_hit = (
            await db.execute(
                select(Auftrag.id).where(
                    Auftrag.id == data.auftrag_id,
                    Auftrag.tenant_id == current_user.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if auftrag_hit is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "AUFTRAG_NOT_FOUND")
    row = AutoPauseKonflikt(
        tenant_id=current_user.tenant_id,
        user_id=data.user_id,
        work_date=data.work_date,
        raw_gross_min=data.raw_gross_min,
        recorded_break_min=data.recorded_break_min,
        auto_break_min=data.auto_break_min,
        raw_order_min=data.raw_order_min,
        effective_order_min=data.raw_order_min,
        auftrag_id=data.auftrag_id,
        state="AUTO_BREAK_UNREVIEWED",
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "state": row.state}


@router.post("/auto-pause/{konflikt_id}/resolve-break")
@limiter.limit(RATE_LIMITS["update"])
async def resolve_auto_pause_real_break(
    request: Request,
    konflikt_id: UUID,
    data: ResolveRealBreakRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """D1 Button 1: Add real >=15m break, synchronizing wage & order (1 Wahrheit)."""
    _require_inbox_actor(current_user)
    row = (
        await db.execute(
            select(AutoPauseKonflikt).where(
                AutoPauseKonflikt.id == konflikt_id,
                AutoPauseKonflikt.tenant_id == current_user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "KONFLIKT_NOT_FOUND")
    await _enforce_inbox_target_scope(db, current_user, row.user_id, allow_self=False)
    await _ensure_period_not_closed(db, current_user.tenant_id, row.work_date)

    dur_min = int((data.break_end_utc - data.break_start_utc).total_seconds() // 60)
    if dur_min < 15:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"code": "MIN_BREAK_UNDER_15M"})

    before = {"state": row.state, "effective_order_min": row.effective_order_min}
    row.state = "RESOLVED_REAL_BREAK"
    row.resolved_break_start_utc = data.break_start_utc
    row.resolved_break_end_utc = data.break_end_utc
    row.reason = data.reason.strip()
    row.resolved_by = current_user.user_id
    row.resolved_at_utc = datetime.now(timezone.utc)
    if row.raw_order_min > 0:
        row.effective_order_min = max(0, row.raw_order_min - dur_min)

    _record_history(
        db,
        current_user=current_user,
        entity_type="correction",
        entity_id=str(row.id),
        action="RESOLVED_REAL_BREAK",
        reason=data.reason,
        before_json=before,
        after_json={
            "state": row.state,
            "break_min": dur_min,
            "effective_order_min": row.effective_order_min,
        },
        valid_from=row.work_date,
    )
    await db.commit()
    return {
        "id": str(row.id),
        "state": row.state,
        "effective_order_min": row.effective_order_min,
    }


@router.post("/auto-pause/{konflikt_id}/remind")
@limiter.limit(RATE_LIMITS["update"])
async def remind_employee_auto_pause(
    request: Request,
    konflikt_id: UUID,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """D1 Button 2: Send reminder to employee & transition to REMINDED_EMPLOYEE."""
    _require_inbox_actor(current_user)
    row = (
        await db.execute(
            select(AutoPauseKonflikt).where(
                AutoPauseKonflikt.id == konflikt_id,
                AutoPauseKonflikt.tenant_id == current_user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "KONFLIKT_NOT_FOUND")
    await _enforce_inbox_target_scope(db, current_user, row.user_id, allow_self=False)
    await _ensure_period_not_closed(db, current_user.tenant_id, row.work_date)

    row.state = "REMINDED_EMPLOYEE"
    row.reminded_count = int(row.reminded_count or 0) + 1
    row.last_reminded_at_utc = datetime.now(timezone.utc)
    await db.commit()
    return {"id": str(row.id), "state": row.state, "reminded_count": row.reminded_count}


@router.post("/auto-pause/{konflikt_id}/override")
@limiter.limit(RATE_LIMITS["update"])
async def override_auto_pause_worked_through(
    request: Request,
    konflikt_id: UUID,
    data: OverrideWorkedThroughRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """D1 Button 3 (BAG 5 AZR 51/24): Restore wage, keep raw_order_min, log §4 ArbZG notice."""
    _require_inbox_actor(current_user)
    code_up = data.override_reason_code.strip().upper()
    if code_up not in OVERRIDE_CODES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"code": "INVALID_OVERRIDE_REASON_CODE"})

    row = (
        await db.execute(
            select(AutoPauseKonflikt).where(
                AutoPauseKonflikt.id == konflikt_id,
                AutoPauseKonflikt.tenant_id == current_user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "KONFLIKT_NOT_FOUND")
    await _enforce_inbox_target_scope(db, current_user, row.user_id, allow_self=False)
    await _ensure_period_not_closed(db, current_user.tenant_id, row.work_date)

    before = {"state": row.state, "auto_break_min": row.auto_break_min}
    row.state = "OVERRIDDEN_WORKED_THROUGH"
    row.auto_break_min = 0
    row.effective_order_min = row.raw_order_min
    row.override_reason_code = code_up
    row.reason = data.reason.strip()
    row.resolved_by = current_user.user_id
    row.resolved_at_utc = datetime.now(timezone.utc)

    _record_history(
        db,
        current_user=current_user,
        entity_type="correction",
        entity_id=str(row.id),
        action="OVERRIDDEN_WORKED_THROUGH",
        reason=data.reason,
        before_json=before,
        after_json={"state": row.state, "auto_break_min": 0, "override_reason_code": code_up},
        valid_from=row.work_date,
    )
    await db.commit()
    return {"id": str(row.id), "state": row.state, "effective_order_min": row.effective_order_min}


@router.get("/nachbearbeitungen/meine")
@limiter.limit(RATE_LIMITS["history"])
async def list_my_nachbearbeitungen(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """§12.2 M4 Employee self-service list showing PENDING_APPROVAL / APPROVED / REJECTED."""
    rows = (
        await db.execute(
            select(NachbearbeitungAntrag)
            .where(
                NachbearbeitungAntrag.tenant_id == current_user.tenant_id,
                NachbearbeitungAntrag.user_id == current_user.user_id,
            )
            .order_by(NachbearbeitungAntrag.created_at_utc.desc())
            .limit(50)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "work_date": r.work_date.isoformat(),
            "edit_kind": r.edit_kind,
            "before_json": r.before_json,
            "after_json": r.after_json,
            "reason": r.reason,
            "status": r.status,
            "decision_reason": r.decision_reason,
            "created_at_utc": r.created_at_utc.isoformat(),
        }
        for r in rows
    ]


@router.post("/nachbearbeitungen", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def submit_nachbearbeitung(
    request: Request,
    data: CreateNachbearbeitungRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """§12.2 M4 Post-shift edit submission -> PENDING_APPROVAL (never mutates raw Zeiteintrag)."""
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else None
    if rolle in ("admin", "pruefer_readonly"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "TWO_ACCOUNT_RULE_NO_SELF_EDIT"})

    if data.zeiteintrag_id is not None:
        entry = (
            await db.execute(
                select(Zeiteintrag).where(
                    Zeiteintrag.id == data.zeiteintrag_id,
                    Zeiteintrag.tenant_id == current_user.tenant_id,
                    Zeiteintrag.user_id == current_user.user_id,
                )
            )
        ).scalar_one_or_none()
        if entry is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "ZEITEINTRAG_NOT_FOUND")
        if entry.is_storniert:
            raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "ZEITEINTRAG_STORNIERT"})

    row = NachbearbeitungAntrag(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        zeiteintrag_id=data.zeiteintrag_id,
        work_date=data.work_date,
        edit_kind=data.edit_kind,
        before_json=data.before_json,
        after_json=data.after_json,
        reason=data.reason.strip(),
        status="PENDING_APPROVAL",
    )
    db.add(row)
    await db.commit()
    return {"id": str(row.id), "status": row.status}


@router.post("/nachbearbeitungen/{antrag_id}/approve")
@limiter.limit(RATE_LIMITS["update"])
async def approve_nachbearbeitung(
    request: Request,
    antrag_id: UUID,
    data: Optional[DecisionReasonRequest] = None,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """§12.2 D1 Supervisor approval: records GoBD correction/supercession & clears R8 block."""
    _require_inbox_actor(current_user)
    row = (
        await db.execute(
            select(NachbearbeitungAntrag).where(
                NachbearbeitungAntrag.id == antrag_id,
                NachbearbeitungAntrag.tenant_id == current_user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "NACHBEARBEITUNG_NOT_FOUND")
    await _enforce_inbox_target_scope(db, current_user, row.user_id, allow_self=False)
    if row.status != "PENDING_APPROVAL":
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "ALREADY_DECIDED"})
    await _ensure_period_not_closed(db, current_user.tenant_id, row.work_date)

    # GoBD: supersede original punch only if linked and non-storniert (creates append-only record)
    if row.zeiteintrag_id is not None:
        orig = (
            await db.execute(
                select(Zeiteintrag).where(
                    Zeiteintrag.id == row.zeiteintrag_id,
                    Zeiteintrag.tenant_id == current_user.tenant_id,
                    Zeiteintrag.user_id == row.user_id,
                )
            )
        ).scalar_one_or_none()
        if orig is not None and not orig.is_storniert:
            orig.is_storniert = True
            orig.storniert_am = datetime.now(timezone.utc)
            orig.storniert_von = current_user.user_id
            orig.storno_grund = f"Genehmigte Nachbearbeitung: {row.reason[:120]}"

    row.status = "APPROVED"
    row.decided_by = current_user.user_id
    row.decided_at_utc = datetime.now(timezone.utc)
    row.decision_reason = (data.decision_reason or "").strip() if data and data.decision_reason else None

    _record_history(
        db,
        current_user=current_user,
        entity_type="clock_event_correction",
        entity_id=str(row.id),
        action="APPROVE_NACHBEARBEITUNG",
        reason=row.reason,
        before_json=row.before_json,
        after_json=row.after_json,
        valid_from=row.work_date,
    )
    await db.commit()
    return {"id": str(row.id), "status": row.status}


@router.post("/nachbearbeitungen/{antrag_id}/reject")
@limiter.limit(RATE_LIMITS["update"])
async def reject_nachbearbeitung(
    request: Request,
    antrag_id: UUID,
    data: DecisionReasonRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """§12.2 D1 Supervisor rejection requiring >= 5 char reason."""
    _require_inbox_actor(current_user)
    clean_reason = (data.decision_reason or "").strip()
    if len(clean_reason) < 5:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"code": "REASON_REQUIRED_MIN_5_CHARS"})

    row = (
        await db.execute(
            select(NachbearbeitungAntrag).where(
                NachbearbeitungAntrag.id == antrag_id,
                NachbearbeitungAntrag.tenant_id == current_user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "NACHBEARBEITUNG_NOT_FOUND")
    await _enforce_inbox_target_scope(db, current_user, row.user_id, allow_self=False)
    if row.status != "PENDING_APPROVAL":
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "ALREADY_DECIDED"})

    row.status = "REJECTED"
    row.decided_by = current_user.user_id
    row.decided_at_utc = datetime.now(timezone.utc)
    row.decision_reason = clean_reason

    _record_history(
        db,
        current_user=current_user,
        entity_type="clock_event_correction",
        entity_id=str(row.id),
        action="REJECT_NACHBEARBEITUNG",
        reason=clean_reason,
        before_json=row.before_json,
        after_json=row.after_json,
        valid_from=row.work_date,
    )
    await db.commit()
    return {"id": str(row.id), "status": row.status}
