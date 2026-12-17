"""Stateless 10-stage deterministic calculation pipeline (R1-R8, G01-G10)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from app.domain.calc_engine.breaks import BERLIN_TZ, _minutes, evaluate_day_breaks
from app.domain.calc_engine.exclusion_matrix import (
    MatrixEvaluationResult,
    evaluate_exclusion_matrix,
)
from app.domain.calc_engine.handover import detect_order_overlaps
from app.domain.calc_engine.models import (
    ApprovedAbsence,
    AuftragsBuchung,
    AutoBreakOverride,
    BlockingCode,
    BlockingItem,
    CalculationStageCode,
    CalculationStep,
    ClockEventType,
    ComplianceStatus,
    DayResult,
    HolidayCalendarSpec,
    KarenzOrderPolicy,
    MonthResult,
    PauseRoundingMode,
    PayrollPeriodStatus,
    PreviousBalances,
    RawClockEvent,
    RetroAdjustment,
    RoundingDirection,
    RoundingMode,
    RuleSnapshot,
    TargetScheduleOverride,
    statutory_params_by_year,
)
from app.domain.calc_engine.sfn import (
    build_calendar_slices,
    compute_sfn_breakdown,
    resolve_effective_region,
)
from app.domain.calc_engine.waterfall import (
    evaluate_month_waterfall,
    resolve_day_target,
)
from app.utils.schichtpaarung import lokales_datum_in_tz, resolve_zeitzone


@dataclass(frozen=True)
class PipelineResult:
    day_results: Tuple[DayResult, ...]
    month_result: MonthResult
    order_bookings: Tuple[AuftragsBuchung, ...]
    matrix_evaluation: MatrixEvaluationResult
    steps: Tuple[CalculationStep, ...]
    rule_snapshot: Optional[RuleSnapshot] = None

    def trace_summary(self) -> Dict[str, Any]:
        """Pure, JSON-serializable summary of all calculation stages and decisions."""
        stages_executed: List[str] = []
        seen_stages = set()
        for step in self.steps:
            stage_name = step.stage.value
            if stage_name not in seen_stages:
                seen_stages.add(stage_name)
                stages_executed.append(stage_name)

        info_codes: List[str] = []
        seen_info = set()
        for day in self.day_results:
            for code in day.info_codes:
                if code not in seen_info:
                    seen_info.add(code)
                    info_codes.append(code)

        blocking_codes: List[str] = []
        seen_blockers = set()
        for item in self.month_result.blocking_items:
            b_code = item.code.value
            if b_code not in seen_blockers:
                seen_blockers.add(b_code)
                blocking_codes.append(b_code)

        qualifying_break_min = sum(d.qualifying_break_min for d in self.day_results)
        unpaid_short_break_min = sum(d.unpaid_short_break_min for d in self.day_results)
        auto_break_min = sum(d.auto_break_min for d in self.day_results)
        paid_interruption_min = sum(d.paid_interruption_min for d in self.day_results)
        snap = self.rule_snapshot

        return {
            "payroll_period_id": self.month_result.payroll_period_id,
            "employee_id": self.month_result.employee_id,
            "compliance_status": self.month_result.compliance_status.value,
            "stages_executed": stages_executed,
            "step_count": len(self.steps),
            "steps": [
                {
                    "stage": s.stage.value,
                    "code": s.code,
                    "work_date": s.work_date.isoformat() if s.work_date else None,
                    "raw_min": s.raw_min,
                    "effective_min": s.effective_min,
                    "metadata": dict(s.metadata),
                }
                for s in self.steps
            ],
            "rules_applied": {
                "time_model_type": self.month_result.time_model_type.value,
                "rule_model_id": snap.rule_model_id if snap else None,
                "rule_snapshot_version": snap.rule_snapshot_version if snap else None,
                "rounding_mode": snap.rounding_mode.value if snap else None,
                "rounding_interval_min": snap.rounding_interval_min if snap else None,
                "rounding_direction": snap.rounding_direction.value if snap else None,
                "auto_break_enabled": snap.auto_break_enabled if snap else None,
                "karenz_before_min": snap.karenz_before_min if snap else None,
                "karenz_after_min": snap.karenz_after_min if snap else None,
                "matrix_valid": self.matrix_evaluation.valid,
                "active_features": [f.value for f in self.matrix_evaluation.active_features],
                "matrix_warnings": [w.risk_key for w in self.matrix_evaluation.warnings],
                "info_codes": info_codes,
            },
            "break_deductions": {
                "qualifying_break_min": qualifying_break_min,
                "unpaid_short_break_min": unpaid_short_break_min,
                "auto_break_min": auto_break_min,
                "paid_interruption_min": paid_interruption_min,
                "total_deducted_min": qualifying_break_min + unpaid_short_break_min + auto_break_min,
                "per_day": [
                    {
                        "work_date": d.work_date.isoformat(),
                        "auto_break_state": d.auto_break_state.value,
                        "qualifying_break_min": d.qualifying_break_min,
                        "unpaid_short_break_min": d.unpaid_short_break_min,
                        "auto_break_min": d.auto_break_min,
                    }
                    for d in self.day_results
                ],
            },
            "sfn": {
                "night_25_min": self.month_result.sfn_total.night_25_min,
                "core_night_40_min": self.month_result.sfn_total.core_night_40_min,
                "sunday_50_min": self.month_result.sfn_total.sunday_50_min,
                "holiday_125_min": self.month_result.sfn_total.holiday_125_min,
                "special_150_min": self.month_result.sfn_total.special_150_min,
                "tax_free_bonus_eur": str(self.month_result.sfn_total.tax_free_bonus_eur),
                "taxable_bonus_eur": str(self.month_result.sfn_total.taxable_bonus_eur),
                "sv_free_bonus_eur": str(self.month_result.sfn_total.sv_free_bonus_eur),
                "sv_liable_bonus_eur": str(self.month_result.sfn_total.sv_liable_bonus_eur),
            },
            "arbzg_decisions": {
                "compliance_status": self.month_result.compliance_status.value,
                "blocking_codes": blocking_codes,
                "blocking_items": [
                    {
                        "code": b.code.value,
                        "severity": b.severity.value,
                        "work_date": b.work_date.isoformat() if b.work_date else None,
                        "metadata": dict(b.metadata),
                    }
                    for b in self.month_result.blocking_items
                ],
                "milog_compliant": self.month_result.milog_compliant,
                "minijob_compliant": self.month_result.minijob_compliant,
            },
            "totals": {
                "raw_gross_min": sum(d.raw_gross_min for d in self.day_results),
                "paid_net_min": self.month_result.total_net_min,
                "target_min": self.month_result.total_target_min,
                "delta_min": self.month_result.total_delta_min,
                "karenz_clipped_min": sum(d.karenz_clipped_min for d in self.day_results),
            },
        }


@dataclass
class _PunchSession:
    start_utc: datetime
    end_utc: Optional[datetime]
    work_date: date
    event_timezone: str = "Europe/Berlin"
    karenz_pinned_in: bool = False
    karenz_pinned_out: bool = False
    karenz_clipped_min: int = 0
    eff_start_utc: Optional[datetime] = None
    eff_end_utc: Optional[datetime] = None


def _is_minor_on(birth_date: Optional[date], on_date: date) -> bool:
    if birth_date is None:
        return False
    age = on_date.year - birth_date.year - (
        (on_date.month, on_date.day) < (birth_date.month, birth_date.day)
    )
    return age < 18


def _active_events(raw_events: Sequence[RawClockEvent]) -> Tuple[RawClockEvent, ...]:
    """Filter superseded immutable raw events while keeping deterministic UTC ordering."""
    superseded = {e.supersedes_event_id for e in raw_events if e.supersedes_event_id}
    kept = [e for e in raw_events if e.event_id not in superseded]
    kept.sort(key=lambda e: (e.occurred_at_utc, e.event_id))
    return tuple(kept)


def _round_timestamp(
    ts_utc: datetime,
    interval_min: int,
    direction: RoundingDirection,
    is_start: bool,
    tz: ZoneInfo = BERLIN_TZ,
) -> datetime:
    if interval_min <= 1:
        return ts_utc.replace(second=0, microsecond=0)
    base = ts_utc.astimezone(tz).replace(second=0, microsecond=0)
    total_mins = base.hour * 60 + base.minute
    rem = total_mins % interval_min
    if rem == 0:
        return ts_utc.replace(second=0, microsecond=0)

    if direction == RoundingDirection.MATHEMATICAL:
        target_mins = total_mins + (interval_min - rem) if rem * 2 >= interval_min else total_mins - rem
    elif direction == RoundingDirection.EMPLOYER_FAVORABLE:
        target_mins = total_mins + (interval_min - rem) if is_start else total_mins - rem
    else:  # EMPLOYEE_FAVORABLE
        target_mins = total_mins - rem if is_start else total_mins + (interval_min - rem)

    delta_min = target_mins - total_mins
    return (base + timedelta(minutes=delta_min)).astimezone(ts_utc.tzinfo)


def _round_duration_min(
    minutes: int,
    interval_min: int,
    direction: RoundingDirection,
) -> int:
    if interval_min <= 1 or minutes <= 0:
        return minutes
    rem = minutes % interval_min
    if rem == 0:
        return minutes
    if direction == RoundingDirection.EMPLOYER_FAVORABLE:
        return minutes - rem
    if direction == RoundingDirection.EMPLOYEE_FAVORABLE:
        return minutes + (interval_min - rem)
    return minutes + (interval_min - rem) if rem * 2 >= interval_min else minutes - rem


def _pair_type_windows(
    events: Sequence[RawClockEvent],
    start_type: ClockEventType,
    end_type: ClockEventType,
) -> Tuple[List[Tuple[RawClockEvent, Optional[RawClockEvent]]], bool]:
    pairs: List[Tuple[RawClockEvent, Optional[RawClockEvent]]] = []
    open_evt: Optional[RawClockEvent] = None
    has_open = False
    for ev in events:
        if ev.event_type == start_type:
            if open_evt is not None:
                pairs.append((open_evt, None))
                has_open = True
            open_evt = ev
        elif ev.event_type == end_type:
            if open_evt is not None:
                pairs.append((open_evt, ev))
                open_evt = None
    if open_evt is not None:
        pairs.append((open_evt, None))
        has_open = True
    return pairs, has_open


def run_calculation_pipeline(
    *,
    payroll_period_id: str,
    employee_id: str,
    raw_events: Sequence[RawClockEvent],
    rule_snapshot: RuleSnapshot,
    approved_absences: Sequence[ApprovedAbsence] = (),
    holiday_calendar: Optional[HolidayCalendarSpec] = None,
    prev_balances: Optional[PreviousBalances] = None,
    schedule_overrides: Sequence[TargetScheduleOverride] = (),
    auto_break_overrides: Sequence[AutoBreakOverride] = (),
    period_status: PayrollPeriodStatus = PayrollPeriodStatus.OPEN,
    retro_adjustments: Sequence[RetroAdjustment] = (),
    requested_rounding_modes: Sequence[RoundingMode] = (),
    requested_pause_rounding_modes: Sequence[PauseRoundingMode] = (),
    require_policy_acknowledgements: bool = False,
    reference_year: Optional[int] = None,
) -> PipelineResult:
    """Pure 10-stage deterministic calculation pipeline (R1-R8, G01-G10)."""
    cal_spec = holiday_calendar or HolidayCalendarSpec(default_region_code=rule_snapshot.default_holiday_region)
    balances = prev_balances or PreviousBalances()
    year = reference_year or rule_snapshot.effective_from.year
    statutory = statutory_params_by_year(year)

    events = _active_events(raw_events)
    has_orders = any(e.event_type in (ClockEventType.ORDER_START, ClockEventType.ORDER_END) for e in events)

    # Gate: 45-pair exclusion matrix (raises 422 RULE_CONFLICT if invalid - G01)
    matrix_eval = evaluate_exclusion_matrix(
        rule_snapshot,
        requested_rounding_modes=requested_rounding_modes,
        requested_pause_rounding_modes=requested_pause_rounding_modes,
        has_order_clocking=has_orders,
        reference_year=year,
        require_acknowledgements=require_policy_acknowledgements,
        raise_on_conflict=True,
    )

    steps: List[CalculationStep] = []
    override_by_date: Dict[date, TargetScheduleOverride] = {o.work_date: o for o in schedule_overrides}
    absence_by_date: Dict[date, ApprovedAbsence] = {a.work_date: a for a in approved_absences}
    ab_override_by_date: Dict[date, AutoBreakOverride] = {o.work_date: o for o in auto_break_overrides}

    # Stage 1: Raw pairing (presence, breaks, interruptions, order bookings - NO rounding on orders!)
    presence_pairs, has_open_presence = _pair_type_windows(
        events, ClockEventType.CLOCK_IN, ClockEventType.CLOCK_OUT
    )
    break_pairs, _ = _pair_type_windows(events, ClockEventType.BREAK_START, ClockEventType.BREAK_END)
    int_pairs, _ = _pair_type_windows(
        events, ClockEventType.INTERRUPTION_START, ClockEventType.INTERRUPTION_END
    )
    order_pairs, has_open_order = _pair_type_windows(
        events, ClockEventType.ORDER_START, ClockEventType.ORDER_END
    )

    all_breaks_utc = tuple(
        (s.occurred_at_utc, e.occurred_at_utc)
        for s, e in break_pairs
        if e is not None and e.occurred_at_utc > s.occurred_at_utc
    )
    paid_int_utc = tuple(
        (s.occurred_at_utc, e.occurred_at_utc)
        for s, e in int_pairs
        if e is not None and e.occurred_at_utc > s.occurred_at_utc and s.paid_interruption
    )
    unpaid_int_utc = tuple(
        (s.occurred_at_utc, e.occurred_at_utc)
        for s, e in int_pairs
        if e is not None and e.occurred_at_utc > s.occurred_at_utc and not s.paid_interruption
    )
    unpaid_break_windows_all = all_breaks_utc + unpaid_int_utc

    raw_order_bookings: List[AuftragsBuchung] = []
    day_timezone_by_date: Dict[date, str] = {}
    for os_ev, oe_ev in order_pairs:
        ev_tz = (os_ev.event_timezone or "").strip() or "Europe/Berlin"
        wd = lokales_datum_in_tz(os_ev.occurred_at_utc, ev_tz)
        day_timezone_by_date.setdefault(wd, ev_tz)
        if oe_ev is not None:
            raw_min = _minutes(os_ev.occurred_at_utc, oe_ev.occurred_at_utc)
            raw_order_bookings.append(
                AuftragsBuchung(
                    order_id=os_ev.order_id or "UNKNOWN",
                    crew_id=os_ev.crew_id,
                    work_date=wd,
                    start_utc=os_ev.occurred_at_utc,
                    end_utc=oe_ev.occurred_at_utc,
                    raw_order_min=raw_min,
                    effective_order_min=raw_min,
                    is_open=False,
                )
            )
        else:
            raw_order_bookings.append(
                AuftragsBuchung(
                    order_id=os_ev.order_id or "UNKNOWN",
                    crew_id=os_ev.crew_id,
                    work_date=wd,
                    start_utc=os_ev.occurred_at_utc,
                    end_utc=None,
                    raw_order_min=0,
                    effective_order_min=0,
                    is_open=True,
                )
            )

    order_overlaps = detect_order_overlaps(raw_order_bookings)

    # Group presence pairs into work_date shifts (contiguous night/split shift gap < 3h -> shift start work_date)
    sessions_by_date: Dict[date, List[_PunchSession]] = {}
    last_end_utc: Optional[datetime] = None
    last_work_date: Optional[date] = None
    for ps_ev, pe_ev in presence_pairs:
        start_utc = ps_ev.occurred_at_utc
        end_utc = pe_ev.occurred_at_utc if pe_ev is not None else None
        ev_tz = (ps_ev.event_timezone or "").strip() or "Europe/Berlin"
        if (
            last_end_utc is not None
            and last_work_date is not None
            and (start_utc - last_end_utc) < timedelta(hours=3)
        ):
            wd = last_work_date
            ev_tz = day_timezone_by_date.get(wd, ev_tz)
        else:
            wd = lokales_datum_in_tz(start_utc, ev_tz)
        day_timezone_by_date[wd] = ev_tz
        sess = _PunchSession(
            start_utc=start_utc,
            end_utc=end_utc,
            work_date=wd,
            event_timezone=ev_tz,
            eff_start_utc=start_utc,
            eff_end_utc=end_utc,
        )
        sessions_by_date.setdefault(wd, []).append(sess)
        if end_utc is not None:
            last_end_utc = end_utc
            last_work_date = wd

    # Include dates that only have approved absences or schedule overrides or order bookings
    all_dates = sorted(
        set(sessions_by_date.keys())
        | set(absence_by_date.keys())
        | set(override_by_date.keys())
        | {ob.work_date for ob in raw_order_bookings}
    )

    steps.append(
        CalculationStep(
            stage=CalculationStageCode.STAGE_1_RAW_PAIRING,
            code="PAIRED_RAW_EVENTS",
            raw_min=sum(
                _minutes(s.start_utc, s.end_utc)
                for lst in sessions_by_date.values()
                for s in lst
                if s.end_utc is not None
            ),
            metadata={"sessions": len(presence_pairs), "orders": len(raw_order_bookings)},
        )
    )

    day_results: List[DayResult] = []
    final_orders: List[AuftragsBuchung] = []
    prev_shift_end_utc: Optional[datetime] = None

    for wd in all_dates:
        day_sessions = sessions_by_date.get(wd, [])
        day_tz_name = day_timezone_by_date.get(wd, "Europe/Berlin")
        day_tz = resolve_zeitzone(day_tz_name)
        day_orders = [ob for ob in raw_order_bookings if ob.work_date == wd]
        sched_ov = override_by_date.get(wd)
        absence = absence_by_date.get(wd)
        ab_ov = ab_override_by_date.get(wd)
        is_minor = _is_minor_on(rule_snapshot.birth_date, wd)

        # R5 Territorial Holiday Region
        region_code = resolve_effective_region(
            rule_snapshot,
            cal_spec,
            order_ids=[ob.order_id for ob in day_orders],
            site_region_override=sched_ov.site_region_override if sched_ov else None,
        )

        # R4 Day Target
        target_min, target_source, absence_credit_min = resolve_day_target(
            work_date=wd,
            snapshot=rule_snapshot,
            region_code=region_code,
            calendar_spec=cal_spec,
            schedule_override=sched_ov,
            absence=absence,
        )

        # Raw presence windows (never rounded — used for Stage 2 SFN + Stage 10 ArbZG)
        closed_raw_presence = tuple(
            (s.start_utc, s.end_utc)
            for s in day_sessions
            if s.end_utc is not None and s.end_utc > s.start_utc
        )
        raw_presence_min = sum(_minutes(ps, pe) for ps, pe in closed_raw_presence)

        # Stage 2: Calendar slices (UTC/event_timezone DST-safe on raw unrounded presence)
        slices = build_calendar_slices(
            presence_windows_utc=closed_raw_presence,
            unpaid_break_windows_utc=unpaid_break_windows_all,
            region_code=region_code,
            calendar_spec=cal_spec,
            event_timezone=day_tz_name,
        )

        # Stage 3: Karenz (before/after + ORDER_OVERRIDES_KARENZ G02/G03)
        karenz_pinned_day = False
        karenz_clipped_total = 0
        day_info_codes: List[str] = []
        day_blockers: List[BlockingItem] = []

        # Client clock drift warning (§12.3/§12.4 capture)
        for ev in events:
            if lokales_datum_in_tz(ev.occurred_at_utc, ev.event_timezone) == wd and ev.client_clock_drift_sec is not None:
                if abs(ev.client_clock_drift_sec) > rule_snapshot.drift_warn_threshold_sec:
                    day_blockers.append(
                        BlockingItem(
                            code=BlockingCode.CLIENT_CLOCK_DRIFT,
                            severity=ComplianceStatus.YELLOW,
                            work_date=wd,
                            employee_id=employee_id,
                            metadata={"drift_sec": ev.client_clock_drift_sec},
                        )
                    )
                    break

        if day_sessions and (rule_snapshot.karenz_before_min > 0 or rule_snapshot.karenz_after_min > 0):
            sched_start_utc: Optional[datetime] = None
            sched_end_utc: Optional[datetime] = None
            if sched_ov and sched_ov.scheduled_start_local is not None:
                sched_start_utc = datetime.combine(wd, sched_ov.scheduled_start_local, tzinfo=day_tz).astimezone(
                    day_sessions[0].start_utc.tzinfo
                )
            if sched_ov and sched_ov.scheduled_end_local is not None:
                end_date = wd if (not sched_ov.scheduled_start_local or sched_ov.scheduled_end_local > sched_ov.scheduled_start_local) else wd + timedelta(days=1)
                sched_end_utc = datetime.combine(end_date, sched_ov.scheduled_end_local, tzinfo=day_tz).astimezone(
                    day_sessions[0].start_utc.tzinfo
                )

            for sess in day_sessions:
                if sched_start_utc is not None and sess.start_utc < sched_start_utc:
                    karenz_win_start = sched_start_utc - timedelta(minutes=rule_snapshot.karenz_before_min)
                    if sess.start_utc >= karenz_win_start or any(
                        ob.start_utc <= sess.start_utc < sched_start_utc for ob in day_orders
                    ):
                        # Check ORDER_OVERRIDES_KARENZ (G03)
                        order_in_window = any(
                            ob.start_utc < sched_start_utc and (ob.end_utc is None or ob.end_utc > sess.start_utc)
                            for ob in day_orders
                        )
                        if order_in_window and rule_snapshot.karenz_order_policy == KarenzOrderPolicy.ORDER_OVERRIDES_KARENZ:
                            day_info_codes.append("ORDER_OVERRIDES_KARENZ")
                        elif order_in_window and rule_snapshot.karenz_order_policy == KarenzOrderPolicy.BLOCK_ORDER_IN_KARENZ:
                            day_info_codes.append("BLOCK_ORDER_IN_KARENZ")
                        elif sess.start_utc >= karenz_win_start:
                            clipped = _minutes(sess.start_utc, sched_start_utc)
                            sess.eff_start_utc = sched_start_utc
                            sess.karenz_pinned_in = True
                            karenz_pinned_day = True
                            karenz_clipped_total += clipped

                if sched_end_utc is not None and sess.end_utc is not None and sess.end_utc > sched_end_utc:
                    karenz_win_end = sched_end_utc + timedelta(minutes=rule_snapshot.karenz_after_min)
                    if sess.end_utc <= karenz_win_end:
                        clipped = _minutes(sched_end_utc, sess.end_utc)
                        sess.eff_end_utc = sched_end_utc
                        sess.karenz_pinned_out = True
                        karenz_pinned_day = True
                        karenz_clipped_total += clipped
                        day_info_codes.append("POST_KARENZ_REVIEW_QUEUED")

        # Stage 4: PER_PUNCH rounding (strictly skips karenz_pinned timestamps - G02)
        if rule_snapshot.rounding_mode == RoundingMode.PER_PUNCH:
            for sess in day_sessions:
                sess_tz = resolve_zeitzone(sess.event_timezone)
                if sess.eff_start_utc is not None and not sess.karenz_pinned_in:
                    sess.eff_start_utc = _round_timestamp(
                        sess.eff_start_utc,
                        rule_snapshot.rounding_interval_min,
                        rule_snapshot.rounding_direction,
                        is_start=True,
                        tz=sess_tz,
                    )
                if sess.eff_end_utc is not None and not sess.karenz_pinned_out:
                    sess.eff_end_utc = _round_timestamp(
                        sess.eff_end_utc,
                        rule_snapshot.rounding_interval_min,
                        rule_snapshot.rounding_direction,
                        is_start=False,
                        tz=sess_tz,
                    )

        effective_presence = tuple(
            (s.eff_start_utc, s.eff_end_utc)
            for s in day_sessions
            if s.eff_start_utc is not None and s.eff_end_utc is not None and s.eff_end_utc > s.eff_start_utc
        )

        # Stage 5: Breaks, >=15m block rule, Einschleifregelung & BAG 5 AZR 51/24 State Machine
        break_eval = evaluate_day_breaks(
            work_date=wd,
            presence_windows=effective_presence,
            recorded_breaks=unpaid_break_windows_all,
            paid_interruptions=paid_int_utc,
            snapshot=rule_snapshot,
            order_bookings=day_orders,
            override=ab_ov,
            period_status=period_status,
            is_minor=is_minor,
            event_timezone=day_tz_name,
        )
        day_blockers.extend(break_eval.blocking_items)
        final_orders.extend(break_eval.adjusted_order_bookings)

        # Stage 5.5: Mode B (DAILY_NET_SUM) single net duration rounding
        paid_net_min = break_eval.paid_net_min
        if rule_snapshot.rounding_mode == RoundingMode.DAILY_NET_SUM:
            paid_net_min = _round_duration_min(
                paid_net_min,
                rule_snapshot.rounding_interval_min,
                rule_snapshot.rounding_direction,
            )

        # Stage 6: Soll-Ist-Abgleich
        daily_delta_min = (paid_net_min + absence_credit_min) - target_min

        # Stage 7: SFN §3b EStG breakdown on calendar_slices[]
        sfn_rate = rule_snapshot.sfn_base_hourly_eur or rule_snapshot.hourly_wage_eur
        sfn = compute_sfn_breakdown(slices, sfn_rate, statutory)

        # Stage 10: ArbZG / JArbSchG compliance ALWAYS on raw unrounded stamps!
        raw_break_min = break_eval.qualifying_break_min + break_eval.unpaid_short_break_min
        raw_net_for_arbzg = max(0, raw_presence_min - raw_break_min)

        if any(s.end_utc is None for s in day_sessions) or any(ob.is_open for ob in day_orders):
            day_blockers.append(
                BlockingItem(
                    code=BlockingCode.OPEN_PUNCH,
                    severity=ComplianceStatus.RED,
                    work_date=wd,
                    employee_id=employee_id,
                )
            )

        if any(a.work_date == wd or b.work_date == wd for a, b in order_overlaps):
            day_blockers.append(
                BlockingItem(
                    code=BlockingCode.OVERLAP_CONFLICT,
                    severity=ComplianceStatus.RED,
                    work_date=wd,
                    employee_id=employee_id,
                )
            )

        if is_minor:
            if raw_net_for_arbzg > 480:
                day_blockers.append(
                    BlockingItem(
                        code=BlockingCode.JARBSCHG_VIOLATION,
                        severity=ComplianceStatus.RED,
                        work_date=wd,
                        employee_id=employee_id,
                        metadata={"raw_net_min": raw_net_for_arbzg, "limit_min": 480},
                    )
                )
            for ps, pe in closed_raw_presence:
                ps_loc = ps.astimezone(day_tz).time()
                pe_loc = pe.astimezone(day_tz).time()
                if ps_loc.hour < 6 or pe_loc.hour >= 20 and pe_loc.minute > 0 or pe_loc.hour > 20:
                    day_blockers.append(
                        BlockingItem(
                            code=BlockingCode.JARBSCHG_VIOLATION,
                            severity=ComplianceStatus.RED,
                            work_date=wd,
                            employee_id=employee_id,
                            metadata={"night_ban": True},
                        )
                    )
        elif raw_net_for_arbzg > 600:
            day_blockers.append(
                BlockingItem(
                    code=BlockingCode.ARBZG_MAX_10H_EXCEEDED,
                    severity=ComplianceStatus.RED,
                    work_date=wd,
                    employee_id=employee_id,
                    metadata={"raw_net_min": raw_net_for_arbzg, "limit_min": 600},
                )
            )

        if closed_raw_presence:
            first_in = min(ps for ps, _ in closed_raw_presence)
            last_out = max(pe for _, pe in closed_raw_presence)
            if prev_shift_end_utc is not None:
                rest_min = _minutes(prev_shift_end_utc, first_in)
                req_rest = 720 if is_minor else 660
                if rest_min < req_rest:
                    day_blockers.append(
                        BlockingItem(
                            code=BlockingCode.JARBSCHG_VIOLATION if is_minor else BlockingCode.ARBZG_REST_UNDER_11H,
                            severity=ComplianceStatus.RED,
                            work_date=wd,
                            employee_id=employee_id,
                            metadata={"rest_min": rest_min, "required_min": req_rest},
                        )
                    )
            prev_shift_end_utc = last_out

        day_status = ComplianceStatus.GREEN
        if any(b.severity == ComplianceStatus.RED for b in day_blockers):
            day_status = ComplianceStatus.RED
        elif any(b.severity == ComplianceStatus.YELLOW for b in day_blockers):
            day_status = ComplianceStatus.YELLOW

        day_steps = (
            CalculationStep(
                stage=CalculationStageCode.STAGE_2_WORK_DATE_SLICES,
                code="CALENDAR_SLICES",
                work_date=wd,
                raw_min=raw_presence_min,
                effective_min=sum(s.minutes for s in slices),
                metadata={"region_code": region_code, "slice_count": len(slices)},
            ),
            CalculationStep(
                stage=CalculationStageCode.STAGE_3_KARENZ,
                code="KARENZ_EVAL",
                work_date=wd,
                raw_min=raw_presence_min,
                effective_min=max(0, raw_presence_min - karenz_clipped_total),
                metadata={"karenz_pinned": karenz_pinned_day, "clipped_min": karenz_clipped_total},
            ),
            CalculationStep(
                stage=CalculationStageCode.STAGE_4_PER_PUNCH_ROUNDING,
                code=rule_snapshot.rounding_mode.value,
                work_date=wd,
                raw_min=raw_presence_min,
                effective_min=sum(_minutes(s, e) for s, e in effective_presence),
                metadata={
                    "interval_min": rule_snapshot.rounding_interval_min,
                    "direction": rule_snapshot.rounding_direction.value,
                    "skipped_for_karenz": karenz_pinned_day,
                },
            ),
            CalculationStep(
                stage=CalculationStageCode.STAGE_5_BREAKS_AND_AUTO_PAUSE,
                code=break_eval.auto_break_state.value,
                work_date=wd,
                raw_min=sum(_minutes(s, e) for s, e in effective_presence),
                effective_min=break_eval.paid_net_min,
                metadata={
                    "qualifying_break_min": break_eval.qualifying_break_min,
                    "unpaid_short_break_min": break_eval.unpaid_short_break_min,
                    "auto_break_min": break_eval.auto_break_min,
                },
            ),
            CalculationStep(
                stage=CalculationStageCode.STAGE_5_5_DAILY_NET_ROUNDING,
                code=rule_snapshot.rounding_mode.value,
                work_date=wd,
                raw_min=break_eval.paid_net_min,
                effective_min=paid_net_min,
                metadata={
                    "interval_min": rule_snapshot.rounding_interval_min,
                    "applied": rule_snapshot.rounding_mode == RoundingMode.DAILY_NET_SUM,
                },
            ),
            CalculationStep(
                stage=CalculationStageCode.STAGE_6_TARGET_VS_ACTUAL,
                code=target_source.value,
                work_date=wd,
                raw_min=target_min,
                effective_min=daily_delta_min,
            ),
            CalculationStep(
                stage=CalculationStageCode.STAGE_7_SFN_3B,
                code="SFN_3B_BREAKDOWN",
                work_date=wd,
                raw_min=raw_presence_min,
                effective_min=(
                    sfn.night_25_min
                    + sfn.core_night_40_min
                    + sfn.sunday_50_min
                    + sfn.holiday_125_min
                    + sfn.special_150_min
                ),
                metadata={
                    "night_25_min": sfn.night_25_min,
                    "core_night_40_min": sfn.core_night_40_min,
                    "sunday_50_min": sfn.sunday_50_min,
                    "holiday_125_min": sfn.holiday_125_min,
                    "special_150_min": sfn.special_150_min,
                    "tax_free_bonus_eur": str(sfn.tax_free_bonus_eur),
                    "taxable_bonus_eur": str(sfn.taxable_bonus_eur),
                },
            ),
            CalculationStep(
                stage=CalculationStageCode.STAGE_10_COMPLIANCE_GATE,
                code=day_status.value,
                work_date=wd,
                raw_min=raw_net_for_arbzg,
                effective_min=paid_net_min,
                metadata={
                    "blocking_codes": [b.code.value for b in day_blockers],
                    "is_minor": is_minor,
                },
            ),
        )
        steps.extend(day_steps)

        day_results.append(
            DayResult(
                work_date=wd,
                target_min=target_min,
                target_source=target_source,
                raw_gross_min=raw_presence_min,
                raw_presence_min=raw_presence_min,
                paid_interruption_min=break_eval.paid_interruption_min,
                unpaid_short_break_min=break_eval.unpaid_short_break_min,
                qualifying_break_min=break_eval.qualifying_break_min,
                auto_break_min=break_eval.auto_break_min,
                paid_net_min=paid_net_min,
                daily_delta_min=daily_delta_min,
                karenz_pinned=karenz_pinned_day,
                karenz_clipped_min=karenz_clipped_total,
                auto_break_state=break_eval.auto_break_state,
                compliance_status=day_status,
                blocking_items=tuple(day_blockers),
                calendar_slices=slices,
                sfn=sfn,
                order_bookings=break_eval.adjusted_order_bookings,
                steps=day_steps,
                info_codes=tuple(day_info_codes),
                absence_credit_min=absence_credit_min,
                absence_code=absence.code if absence else None,
                event_timezone=day_tz_name,
            )
        )

    month_result = evaluate_month_waterfall(
        payroll_period_id=payroll_period_id,
        period_status=period_status,
        employee_id=employee_id,
        snapshot=rule_snapshot,
        day_results=day_results,
        absences=approved_absences,
        prev_balances=balances,
        statutory=statutory,
        retro_adjustments=retro_adjustments,
    )

    steps.append(
        CalculationStep(
            stage=CalculationStageCode.STAGE_8_MONTHLY_WATERFALL,
            code=month_result.time_model_type.value,
            raw_min=month_result.total_target_min,
            effective_min=month_result.total_delta_min,
            metadata={
                "total_net_min": month_result.total_net_min,
                "overtime_start_min": month_result.overtime_start_min,
                "overtime_absorbed_inclusive_min": month_result.overtime_absorbed_inclusive_min,
                "overtime_end_min": month_result.overtime_end_min,
                "payout_added_min": month_result.payout_added_min,
                "forfeited_min": month_result.forfeited_min,
            },
        )
    )
    steps.append(
        CalculationStep(
            stage=CalculationStageCode.STAGE_9_ABSENCES_AND_WAGE_TYPES,
            code=month_result.compliance_status.value,
            raw_min=sum(d.absence_credit_min for d in day_results),
            effective_min=month_result.total_net_min,
            metadata={
                "vacation_days_deducted": str(month_result.vacation_days_deducted),
                "rebooked_sick_vacation_days": str(month_result.rebooked_sick_vacation_days),
                "milog_compliant": month_result.milog_compliant,
                "minijob_compliant": month_result.minijob_compliant,
                "effective_hourly_eur": str(month_result.effective_hourly_eur),
            },
        )
    )

    return PipelineResult(
        day_results=tuple(day_results),
        month_result=month_result,
        order_bookings=tuple(final_orders),
        matrix_evaluation=matrix_eval,
        steps=tuple(steps),
        rule_snapshot=rule_snapshot,
    )
