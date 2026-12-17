"""D2 Rule & Time-Model Editor API: 7 onboarding templates, 45-pair matrix, live simulator & bi-temporal save."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import TokenPayload, require_backoffice, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.domain.calc_engine import (
    AutoBreakOrderPolicy,
    ClockEventType,
    EmploymentType,
    HolidayCalendarSpec,
    KarenzOrderPolicy,
    OvertimeCapBehavior,
    PAIRWISE_EXCLUSION_MATRIX,
    PauseRoundingMode,
    PolicyRiskAcknowledgement,
    RawClockEvent,
    RoundingDirection,
    RoundingMode,
    RuleConflictError,
    RuleSnapshot,
    TargetScheduleOverride,
    TargetSource,
    TimeModelType,
    build_audit_change_record,
    evaluate_exclusion_matrix,
    rule_conflict_to_http_exception,
    run_calculation_pipeline,
)
from app.models.audit_change_history import AuditChangeHistory, RuleRiskAcknowledgementModel
from app.models.monatsabschluss import Monatsabschluss
from app.models.zeitmodell import Zeitmodell

router = APIRouter(prefix="/regeln", tags=["Regeln & Simulator (D2)"])
BERLIN_TZ = ZoneInfo("Europe/Berlin")
logger = structlog.get_logger()


ONBOARDING_TEMPLATES: List[Dict[str, Any]] = [
    {
        "id": "vollzeit_40h",
        "code": "FULLTIME_40H",
        "time_model_type": "STANDARD_WEEKLY",
        "employment_type": "FULL_TIME",
        "weekly_hours": 40.0,
        "weekly_target_min_by_weekday": [480, 480, 480, 480, 480, 0, 0],
        "rounding_mode": "NONE",
        "karenz_before_min": 0,
        "karenz_after_min": 0,
        "auto_break_enabled": False,
        "hourly_wage_eur": "22.00",
    },
    {
        "id": "handwerk_8_5_6",
        "code": "CRAFT_MON_THU_85_FRI_60",
        "time_model_type": "SHORT_FRIDAY",
        "employment_type": "FULL_TIME",
        "weekly_hours": 40.0,
        "weekly_target_min_by_weekday": [510, 510, 510, 510, 360, 0, 0],
        "rounding_mode": "NONE",
        "karenz_before_min": 15,
        "karenz_after_min": 15,
        "auto_break_enabled": True,
        "hourly_wage_eur": "24.50",
    },
    {
        "id": "teilzeit_20h",
        "code": "PARTTIME_20H",
        "time_model_type": "CUSTOM_WORKDAYS",
        "employment_type": "PART_TIME",
        "weekly_hours": 20.0,
        "weekly_target_min_by_weekday": [240, 240, 240, 240, 240, 0, 0],
        "rounding_mode": "NONE",
        "karenz_before_min": 0,
        "karenz_after_min": 0,
        "auto_break_enabled": True,
        "hourly_wage_eur": "18.50",
    },
    {
        "id": "gleitzeit_ampel",
        "code": "FLEXTIME_AMPEL",
        "time_model_type": "FLEXTIME_AMPEL",
        "employment_type": "FLEXTIME",
        "weekly_hours": 40.0,
        "weekly_target_min_by_weekday": [480, 480, 480, 480, 480, 0, 0],
        "rounding_mode": "NONE",
        "karenz_before_min": 0,
        "karenz_after_min": 0,
        "auto_break_enabled": True,
        "hourly_wage_eur": "25.00",
    },
    {
        "id": "schichtbetrieb_3",
        "code": "SHIFT_CYCLE_3",
        "time_model_type": "SHIFT_CYCLE",
        "employment_type": "SHIFT",
        "weekly_hours": 40.0,
        "weekly_target_min_by_weekday": [480, 480, 480, 480, 480, 0, 0],
        "rounding_mode": "NONE",
        "karenz_before_min": 10,
        "karenz_after_min": 10,
        "auto_break_enabled": False,
        "hourly_wage_eur": "23.00",
    },
    {
        "id": "minijob_2026_603",
        "code": "MINIJOB_2026_603",
        "time_model_type": "CUSTOM_WORKDAYS",
        "employment_type": "MINIJOB",
        "weekly_hours": 10.0,
        "weekly_target_min_by_weekday": [300, 0, 300, 0, 0, 0, 0],
        "rounding_mode": "NONE",
        "karenz_before_min": 0,
        "karenz_after_min": 0,
        "auto_break_enabled": False,
        "hourly_wage_eur": "13.90",
    },
    {
        "id": "azubi_u18_jarbschg",
        "code": "APPRENTICE_U18_JARBSCHG",
        "time_model_type": "STANDARD_WEEKLY",
        "employment_type": "APPRENTICE_UNDER_18",
        "weekly_hours": 40.0,
        "weekly_target_min_by_weekday": [480, 480, 480, 480, 480, 0, 0],
        "rounding_mode": "NONE",
        "karenz_before_min": 0,
        "karenz_after_min": 0,
        "auto_break_enabled": False,
        "hourly_wage_eur": "13.90",
    },
]


class RuleSnapshotDraft(BaseModel):
    rule_model_id: str = "DRAFT"
    rule_snapshot_version: int = 1
    effective_from: date = Field(default_factory=lambda: date(2026, 1, 1))
    time_model_type: TimeModelType = TimeModelType.STANDARD_WEEKLY
    employment_type: EmploymentType = EmploymentType.FULL_TIME
    rounding_mode: RoundingMode = RoundingMode.NONE
    requested_rounding_modes: List[RoundingMode] = Field(default_factory=list)
    rounding_interval_min: int = Field(default=1, ge=1, le=60)
    rounding_direction: RoundingDirection = RoundingDirection.MATHEMATICAL
    pause_rounding_mode: PauseRoundingMode = PauseRoundingMode.NONE
    requested_pause_rounding_modes: List[PauseRoundingMode] = Field(default_factory=list)
    pause_rounding_interval_min: int = Field(default=1, ge=1, le=60)
    pause_rounding_threshold_min: int = Field(default=0, ge=0, le=59)
    karenz_before_min: int = Field(default=0, ge=0, le=120)
    karenz_after_min: int = Field(default=0, ge=0, le=120)
    karenz_order_policy: KarenzOrderPolicy = KarenzOrderPolicy.ORDER_OVERRIDES_KARENZ
    auto_break_enabled: bool = True
    auto_break_order_policy: AutoBreakOrderPolicy = AutoBreakOrderPolicy.STRICT_NO_FALSIFICATION
    auto_break_override_enabled: bool = True
    allow_short_break_credit: bool = False
    deduct_recorded_breaks_from_auto: bool = True
    weekly_target_min_by_weekday: List[int] = Field(default_factory=lambda: [480, 480, 480, 480, 480, 0, 0])
    overtime_inclusive_hours: Decimal = Field(default=Decimal("0.00"), ge=0)
    overtime_inclusive_cap_hours: Optional[Decimal] = Field(default=None, ge=0)
    overtime_cap_hours: Optional[Decimal] = Field(default=None, ge=0)
    overtime_cap_behavior: OvertimeCapBehavior = OvertimeCapBehavior.NONE
    hourly_wage_eur: Decimal = Field(default=Decimal("22.00"), gt=0)
    is_fixed_salary: bool = False
    acknowledged_risks: List[str] = Field(default_factory=list)
    bv_reference_note: str = ""


class SimulateRuleRequest(BaseModel):
    snapshot: RuleSnapshotDraft
    preset_id: str = "G02"
    work_date: date = Field(default_factory=lambda: date(2026, 3, 16))
    sched_start: str = "07:10"
    sched_end: str = "15:45"
    punch_in: str = "06:55"
    punch_out: str = "15:45"
    break_start: Optional[str] = "12:00"
    break_end: Optional[str] = "12:30"
    order_start: Optional[str] = None
    order_end: Optional[str] = None
    require_policy_acknowledgements: bool = False


class SaveRuleVersionRequest(BaseModel):
    snapshot: RuleSnapshotDraft
    effective_from: date
    reason: str = Field(..., min_length=5, max_length=500)


def _to_domain_snapshot(draft: RuleSnapshotDraft) -> RuleSnapshot:
    now = datetime.now(timezone.utc)
    acks = tuple(
        PolicyRiskAcknowledgement(
            risk_key=key,
            acknowledged_by="admin",
            acknowledged_at_utc=now,
            reference_note=draft.bv_reference_note,
        )
        for key in draft.acknowledged_risks
    )
    return RuleSnapshot(
        rule_model_id=draft.rule_model_id,
        rule_snapshot_version=draft.rule_snapshot_version,
        effective_from=draft.effective_from,
        time_model_type=draft.time_model_type,
        employment_type=draft.employment_type,
        rounding_mode=draft.rounding_mode,
        rounding_interval_min=draft.rounding_interval_min,
        rounding_direction=draft.rounding_direction,
        pause_rounding_mode=draft.pause_rounding_mode,
        pause_rounding_interval_min=draft.pause_rounding_interval_min,
        pause_rounding_threshold_min=draft.pause_rounding_threshold_min,
        karenz_before_min=draft.karenz_before_min,
        karenz_after_min=draft.karenz_after_min,
        karenz_order_policy=draft.karenz_order_policy,
        auto_break_enabled=draft.auto_break_enabled,
        auto_break_order_policy=draft.auto_break_order_policy,
        auto_break_override_enabled=draft.auto_break_override_enabled,
        allow_short_break_credit=draft.allow_short_break_credit,
        deduct_recorded_breaks_from_auto=draft.deduct_recorded_breaks_from_auto,
        weekly_target_min_by_weekday=tuple(draft.weekly_target_min_by_weekday[:7]),
        overtime_inclusive_hours=draft.overtime_inclusive_hours,
        overtime_inclusive_cap_hours=draft.overtime_inclusive_cap_hours,
        overtime_cap_hours=draft.overtime_cap_hours,
        overtime_cap_behavior=draft.overtime_cap_behavior,
        hourly_wage_eur=draft.hourly_wage_eur,
        is_fixed_salary=draft.is_fixed_salary,
        policy_risk_acknowledgements=acks,
    )


def _parse_hhmm(d: date, hhmm: str) -> datetime:
    hh, mm = map(int, hhmm.split(":"))
    return datetime.combine(d, time(hh, mm), tzinfo=BERLIN_TZ).astimezone(timezone.utc)


def _preset_sample(req: SimulateRuleRequest):
    d = req.work_date
    sched_s = _parse_hhmm(d, req.sched_start)
    sched_e = _parse_hhmm(d, req.sched_end)
    if sched_e <= sched_s:
        sched_e += timedelta(days=1)
    p_in = _parse_hhmm(d, req.punch_in)
    p_out = _parse_hhmm(d, req.punch_out)
    if p_out <= p_in:
        p_out += timedelta(days=1)

    events = [
        RawClockEvent("sim-in", "EMP-SIM", ClockEventType.CLOCK_IN, p_in),
    ]
    if req.order_start and req.order_end:
        os_dt = _parse_hhmm(d, req.order_start)
        oe_dt = _parse_hhmm(d, req.order_end)
        if oe_dt <= os_dt:
            oe_dt += timedelta(days=1)
        events.append(RawClockEvent("sim-os", "EMP-SIM", ClockEventType.ORDER_START, os_dt, order_id="#4711"))
        events.append(RawClockEvent("sim-oe", "EMP-SIM", ClockEventType.ORDER_END, oe_dt, order_id="#4711"))
    if req.break_start and req.break_end:
        bs_dt = _parse_hhmm(d, req.break_start)
        be_dt = _parse_hhmm(d, req.break_end)
        if be_dt <= bs_dt:
            be_dt += timedelta(days=1)
        events.append(RawClockEvent("sim-bs", "EMP-SIM", ClockEventType.BREAK_START, bs_dt))
        events.append(RawClockEvent("sim-be", "EMP-SIM", ClockEventType.BREAK_END, be_dt))
    events.append(RawClockEvent("sim-out", "EMP-SIM", ClockEventType.CLOCK_OUT, p_out))

    target_min = int((sched_e - sched_s).total_seconds() // 60) - 30
    override = TargetScheduleOverride(
        work_date=d,
        daily_target_min=max(0, target_min),
        source=TargetSource.SHIFT_PLAN,
        scheduled_start_local=time(*map(int, req.sched_start.split(":"))),
        scheduled_end_local=time(*map(int, req.sched_end.split(":"))),
    )
    return events, [override]


@router.get("/templates")
@limiter.limit(RATE_LIMITS["history"])
async def list_rule_templates(
    request: Request,
    current_user: TokenPayload = Depends(require_backoffice),
):
    """Return all 7 onboarding templates and 45-pair exclusion matrix metadata."""
    return {
        "templates": ONBOARDING_TEMPLATES,
        "matrix_pairs_count": len(PAIRWISE_EXCLUSION_MATRIX),
    }


@router.post("/simulate")
@limiter.limit(RATE_LIMITS["update"])
async def simulate_rule_pipeline(
    request: Request,
    data: SimulateRuleRequest,
    include_trace: bool = Query(
        default=False,
        description="Optional pure calculation trace summary (authenticated backoffice/admin only).",
    ),
    current_user: TokenPayload = Depends(require_backoffice),
):
    """D2 Live Simulator calling pure Wave-1 calc_engine (raises 422 RULE_CONFLICT on invalid pair)."""
    domain_snap = _to_domain_snapshot(data.snapshot)
    events, overrides = _preset_sample(data)

    try:
        eval_res = evaluate_exclusion_matrix(
            domain_snap,
            requested_rounding_modes=data.snapshot.requested_rounding_modes or (domain_snap.rounding_mode,),
            requested_pause_rounding_modes=data.snapshot.requested_pause_rounding_modes
            or (domain_snap.pause_rounding_mode,),
            has_order_clocking=bool(data.order_start and data.order_end),
            require_acknowledgements=False,
            raise_on_conflict=False,
        )
        if eval_res.hard_blocks or (
            data.require_policy_acknowledgements and eval_res.unacknowledged_warnings
        ):
            raise RuleConflictError(
                list(eval_res.hard_blocks)
                + (list(eval_res.unacknowledged_warnings) if data.require_policy_acknowledgements else [])
            )
        result = run_calculation_pipeline(
            payroll_period_id=data.work_date.strftime("%Y-%m"),
            employee_id="EMP-SIM",
            raw_events=events,
            rule_snapshot=domain_snap,
            schedule_overrides=overrides,
            holiday_calendar=HolidayCalendarSpec(default_region_code=domain_snap.default_holiday_region),
            requested_rounding_modes=data.snapshot.requested_rounding_modes,
            requested_pause_rounding_modes=data.snapshot.requested_pause_rounding_modes,
            require_policy_acknowledgements=data.require_policy_acknowledgements,
        )
    except RuleConflictError as err:
        raise rule_conflict_to_http_exception(err) from err

    day = result.day_results[0]
    raw_order_min = sum(o.raw_order_min for o in day.order_bookings)
    log_fn = logger.info if day.compliance_status.value != "GREEN" or day.blocking_items else logger.debug
    log_fn(
        "rule_simulation_evaluated",
        preset_id=data.preset_id,
        work_date=day.work_date.isoformat(),
        compliance_status=day.compliance_status.value,
        include_trace=include_trace,
        tenant_id=str(current_user.tenant_id),
        user_id=str(current_user.user_id),
    )
    payload: Dict[str, Any] = {
        "compliance_status": day.compliance_status.value,
        "blocking_items": [
            {"code": b.code.value, "severity": b.severity.value, "metadata": dict(b.metadata)}
            for b in day.blocking_items
        ],
        "warnings": [
            {
                "risk_key": w.risk_key,
                "action": w.action.value,
                "legal_ref": w.legal_ref,
                "acknowledged": w.risk_key in data.snapshot.acknowledged_risks,
            }
            for w in eval_res.warnings
        ],
        "timeline": {
            "soll": {"start": data.sched_start, "end": data.sched_end, "minutes": day.target_min},
            "ist_roh": {"start": data.punch_in, "end": data.punch_out, "minutes": day.raw_gross_min},
            "bewertet": {
                "start": data.sched_start if day.karenz_pinned else data.punch_in,
                "end": data.punch_out,
                "minutes": day.paid_net_min,
                "karenz_pinned": day.karenz_pinned,
                "karenz_clipped_min": day.karenz_clipped_min,
            },
        },
        "day_summary": {
            "work_date": day.work_date.isoformat(),
            "target_min": day.target_min,
            "raw_gross_min": day.raw_gross_min,
            "paid_net_min": day.paid_net_min,
            "qualifying_break_min": day.qualifying_break_min,
            "unpaid_short_break_min": day.unpaid_short_break_min,
            "auto_break_min": day.auto_break_min,
            "auto_break_state": day.auto_break_state.value,
            "raw_order_min": raw_order_min,
            "info_codes": list(day.info_codes),
        },
        "steps": [
            {
                "stage": s.stage.value,
                "code": s.code,
                "raw_min": s.raw_min,
                "effective_min": s.effective_min,
                "metadata": dict(s.metadata),
            }
            for s in day.steps
        ],
    }
    if include_trace:
        payload["trace"] = result.trace_summary()
    return payload


@router.post("/zeitmodelle/{modell_id}/versionen")
@limiter.limit(RATE_LIMITS["update"])
async def save_zeitmodell_rule_version(
    request: Request,
    modell_id: UUID,
    data: SaveRuleVersionRequest,
    include_trace: bool = Query(
        default=False,
        description="Optional matrix evaluation trace summary (tenant admin only).",
    ),
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    """Save bi-temporal rule snapshot effective_from with matrix check, acks & audit_change_history."""
    modell = (
        await db.execute(
            select(Zeitmodell).where(
                Zeitmodell.id == modell_id,
                Zeitmodell.tenant_id == current_user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if modell is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "ZEITMODELL_NOT_FOUND")

    # D2-EFFECTIVE: cannot place effective_from inside a CLOSED_GOBD month
    closed_hit = (
        await db.execute(
            select(Monatsabschluss).where(
                Monatsabschluss.tenant_id == current_user.tenant_id,
                Monatsabschluss.jahr == data.effective_from.year,
                Monatsabschluss.monat == data.effective_from.month,
                Monatsabschluss.stufe == "lohn",
            )
        )
    ).scalars().first()
    if closed_hit is not None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "EFFECTIVE_IN_CLOSED_GOBD_PERIOD", "effective_from": str(data.effective_from)},
        )

    domain_snap = _to_domain_snapshot(data.snapshot)
    try:
        eval_res = evaluate_exclusion_matrix(
            domain_snap,
            requested_rounding_modes=data.snapshot.requested_rounding_modes or (domain_snap.rounding_mode,),
            requested_pause_rounding_modes=data.snapshot.requested_pause_rounding_modes
            or (domain_snap.pause_rounding_mode,),
            require_acknowledgements=True,
            raise_on_conflict=True,
        )
    except RuleConflictError as err:
        raise rule_conflict_to_http_exception(err) from err

    now = datetime.now(timezone.utc)
    before_json = {
        "version": modell.version,
        "effective_from": str(modell.effective_from),
        "regelwerk": modell.regelwerk,
    }
    modell.version = int(modell.version or 1) + 1
    modell.effective_from = data.effective_from
    modell.regelwerk = data.snapshot.model_dump(mode="json")

    for key in data.snapshot.acknowledged_risks:
        db.add(
            RuleRiskAcknowledgementModel(
                tenant_id=current_user.tenant_id,
                rule_model_id=modell.id,
                rule_snapshot_version=modell.version,
                risk_key=key,
                acknowledged_by=current_user.user_id,
                acknowledged_at_utc=now,
                reference_note=data.snapshot.bv_reference_note or None,
            )
        )

    rec = build_audit_change_record(
        tenant_id=current_user.tenant_id,
        entity_type="time_model",
        entity_id=str(modell.id),
        action="UPDATE_VERSION",
        actor_user_id=current_user.user_id,
        actor_role=current_user.mitarbeiter.rolle if current_user.mitarbeiter else "admin",
        changed_at_utc=now,
        valid_from_date=data.effective_from,
        reason=data.reason,
        before_json=before_json,
        after_json={
            "version": modell.version,
            "effective_from": str(modell.effective_from),
            "regelwerk": modell.regelwerk,
        },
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
    await db.commit()
    logger.info(
        "rule_version_saved",
        modell_id=str(modell.id),
        version=modell.version,
        effective_from=str(modell.effective_from),
        tenant_id=str(current_user.tenant_id),
        user_id=str(current_user.user_id),
    )
    response: Dict[str, Any] = {
        "id": str(modell.id),
        "version": modell.version,
        "effective_from": str(modell.effective_from),
        "regelwerk": modell.regelwerk,
    }
    if include_trace:
        response["trace"] = {
            "matrix_valid": eval_res.valid,
            "active_features": [f.value for f in eval_res.active_features],
            "warnings": [
                {
                    "risk_key": w.risk_key,
                    "action": w.action.value,
                    "legal_ref": w.legal_ref,
                }
                for w in eval_res.warnings
            ],
            "acknowledged_risks": list(data.snapshot.acknowledged_risks),
        }
    return response
