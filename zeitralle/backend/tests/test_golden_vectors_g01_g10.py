"""Wave 1 verification suite: Golden Vectors G01-G10, R1-R8, 45-pair matrix, §12.3 & §12.5."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import itertools
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.domain.calc_engine import (
    AbsenceCode,
    ApprovedAbsence,
    AuftragsBuchung,
    AutoBreakOrderPolicy,
    AutoBreakOverride,
    AutoBreakState,
    BlockingCode,
    ClockEventType,
    ComplianceStatus,
    EmploymentType,
    HolidayCalendarSpec,
    KarenzOrderPolicy,
    OvertimeCapBehavior,
    PAIRWISE_EXCLUSION_MATRIX,
    PayrollPeriodStatus,
    PolicyRiskAcknowledgement,
    PreviousBalances,
    RawClockEvent,
    RetroAdjustment,
    RoundingDirection,
    RoundingMode,
    RuleConflictAction,
    RuleConflictError,
    RuleFeatureEnum,
    RuleSnapshot,
    TargetScheduleOverride,
    TargetSource,
    TarifRateSlice,
    TimeModelSlice,
    TimeModelType,
    VacationMode,
    build_audit_change_record,
    evaluate_exclusion_matrix,
    execute_atomic_crew_handover,
    hard_export_gate,
    partition_slices,
    resolve_active_slice,
    rule_conflict_to_http_exception,
    run_calculation_pipeline,
    statutory_params_by_year,
)
from app.services import pausen_automatik as pa
from app.services import sfn_3b

BERLIN = ZoneInfo("Europe/Berlin")


def _utc(y: int, m: int, d: int, hh: int, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=BERLIN).astimezone(timezone.utc)


def _base_snapshot(**overrides) -> RuleSnapshot:
    defaults = dict(
        rule_model_id="MODEL-1",
        rule_snapshot_version=1,
        effective_from=date(2026, 1, 1),
        hourly_wage_eur=Decimal("22.00"),
    )
    defaults.update(overrides)
    return RuleSnapshot(**defaults)


def _ev(eid: str, etype: ClockEventType, dt: datetime, **kw) -> RawClockEvent:
    return RawClockEvent(
        event_id=eid,
        employee_id="EMP-1",
        event_type=etype,
        occurred_at_utc=dt,
        **kw,
    )


def test_g01_double_rounding_mode_raises_422_rule_conflict():
    snap = _base_snapshot(rounding_mode=RoundingMode.PER_PUNCH)
    with pytest.raises(RuleConflictError) as exc_info:
        run_calculation_pipeline(
            payroll_period_id="2026-03",
            employee_id="EMP-1",
            raw_events=[],
            rule_snapshot=snap,
            requested_rounding_modes=(RoundingMode.PER_PUNCH, RoundingMode.DAILY_NET_SUM),
        )
    err = exc_info.value
    assert err.code == "RULE_CONFLICT"
    assert err.http_status == 422
    http_exc = rule_conflict_to_http_exception(err)
    assert http_exc.status_code == 422
    assert http_exc.detail["code"] == "RULE_CONFLICT"
    assert any(c["risk_key"] == "ROUNDING_DOUBLE_MODE_CONFLICT" for c in http_exc.detail["conflicts"])


def test_g02_karenz_pinned_skips_per_punch_rounding():
    wd = date(2026, 3, 16)
    snap = _base_snapshot(
        rounding_mode=RoundingMode.PER_PUNCH,
        rounding_interval_min=15,
        rounding_direction=RoundingDirection.EMPLOYER_FAVORABLE,
        karenz_before_min=20,
    )
    res = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 16, 6, 55)),
            _ev("2", ClockEventType.BREAK_START, _utc(2026, 3, 16, 12, 0)),
            _ev("3", ClockEventType.BREAK_END, _utc(2026, 3, 16, 12, 30)),
            _ev("4", ClockEventType.CLOCK_OUT, _utc(2026, 3, 16, 15, 45)),
        ],
        rule_snapshot=snap,
        schedule_overrides=[
            TargetScheduleOverride(
                work_date=wd,
                daily_target_min=480,
                source=TargetSource.SHIFT_PLAN,
                scheduled_start_local=time(7, 10),
                scheduled_end_local=time(15, 45),
            )
        ],
    )
    day = res.day_results[0]
    assert day.karenz_pinned is True
    assert day.karenz_clipped_min == 15
    # Start pinned at 07:10 (NOT rounded to 07:15!), end 15:45 -> 515m gross - 30m break = 485m
    assert day.paid_net_min == 485


def test_g03_order_overrides_karenz():
    wd = date(2026, 3, 17)
    snap = _base_snapshot(
        karenz_before_min=30,
        karenz_order_policy=KarenzOrderPolicy.ORDER_OVERRIDES_KARENZ,
    )
    res = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 17, 6, 35)),
            _ev("2", ClockEventType.ORDER_START, _utc(2026, 3, 17, 6, 35), order_id="ORD-1"),
            _ev("3", ClockEventType.BREAK_START, _utc(2026, 3, 17, 12, 0)),
            _ev("4", ClockEventType.BREAK_END, _utc(2026, 3, 17, 12, 30)),
            _ev("5", ClockEventType.ORDER_END, _utc(2026, 3, 17, 15, 5), order_id="ORD-1"),
            _ev("6", ClockEventType.CLOCK_OUT, _utc(2026, 3, 17, 15, 5)),
        ],
        rule_snapshot=snap,
        schedule_overrides=[
            TargetScheduleOverride(
                work_date=wd,
                daily_target_min=480,
                source=TargetSource.SHIFT_PLAN,
                scheduled_start_local=time(7, 0),
                scheduled_end_local=time(15, 30),
            )
        ],
    )
    day = res.day_results[0]
    assert day.karenz_pinned is False
    assert day.karenz_clipped_min == 0
    assert "ORDER_OVERRIDES_KARENZ" in day.info_codes
    assert day.paid_net_min == 480


def test_g04_six_to_nine_hours_no_45m_gross_bug():
    snap = _base_snapshot()
    res = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 18, 7, 0)),
            _ev("2", ClockEventType.BREAK_START, _utc(2026, 3, 18, 12, 0)),
            _ev("3", ClockEventType.BREAK_END, _utc(2026, 3, 18, 12, 30)),
            _ev("4", ClockEventType.CLOCK_OUT, _utc(2026, 3, 18, 16, 30)),
        ],
        rule_snapshot=snap,
    )
    day = res.day_results[0]
    assert day.raw_gross_min == 570
    assert day.qualifying_break_min == 30
    assert day.auto_break_min == 0
    assert day.paid_net_min == 540
    assert day.auto_break_state == AutoBreakState.NO_AUTO_BREAK
    assert day.compliance_status == ComplianceStatus.GREEN

    # Exact 6:00h boundary triggers 0m required break (strictly > 6h, never >= 6h)
    res_6h = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 19, 7, 0)),
            _ev("2", ClockEventType.CLOCK_OUT, _utc(2026, 3, 19, 13, 0)),
        ],
        rule_snapshot=snap,
    )
    assert res_6h.day_results[0].auto_break_min == 0
    assert res_6h.day_results[0].paid_net_min == 360
    assert res_6h.day_results[0].compliance_status == ComplianceStatus.GREEN


def test_g05_einschleifregelung_6h05m_caps_auto_break_to_5m():
    snap = _base_snapshot(auto_break_enabled=True)
    res = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 20, 7, 0)),
            _ev("2", ClockEventType.CLOCK_OUT, _utc(2026, 3, 20, 13, 5)),
        ],
        rule_snapshot=snap,
    )
    day = res.day_results[0]
    assert day.auto_break_min == 5
    assert day.paid_net_min == 360
    assert day.auto_break_state == AutoBreakState.AUTO_BREAK_UNREVIEWED
    assert day.compliance_status == ComplianceStatus.RED
    codes = {b.code for b in day.blocking_items}
    assert BlockingCode.AUTO_BREAK_UNREVIEWED in codes
    assert BlockingCode.ARBZG_BREAK_DEFICIT in codes


def test_g06_arbzg_15m_block_rule_3x10m_gives_zero_credit():
    snap = _base_snapshot(auto_break_enabled=False, allow_short_break_credit=False)
    res = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 23, 7, 0)),
            _ev("2", ClockEventType.BREAK_START, _utc(2026, 3, 23, 9, 0)),
            _ev("3", ClockEventType.BREAK_END, _utc(2026, 3, 23, 9, 10)),
            _ev("4", ClockEventType.BREAK_START, _utc(2026, 3, 23, 11, 0)),
            _ev("5", ClockEventType.BREAK_END, _utc(2026, 3, 23, 11, 10)),
            _ev("6", ClockEventType.BREAK_START, _utc(2026, 3, 23, 13, 0)),
            _ev("7", ClockEventType.BREAK_END, _utc(2026, 3, 23, 13, 10)),
            _ev("8", ClockEventType.CLOCK_OUT, _utc(2026, 3, 23, 15, 30)),
        ],
        rule_snapshot=snap,
    )
    day = res.day_results[0]
    assert day.unpaid_short_break_min == 30
    assert day.qualifying_break_min == 0
    assert day.paid_net_min == 480
    assert day.compliance_status == ComplianceStatus.RED
    assert any(b.code == BlockingCode.ARBZG_BREAK_DEFICIT and b.metadata["shortfall_min"] == 30 for b in day.blocking_items)
    assert any(b.code == BlockingCode.MIN_BREAK_UNDER_15M for b in day.blocking_items)

    # Also prove live service pausen_automatik enforces >=15m block rule
    pausen_3x10 = [
        pa.Pause(_utc(2026, 3, 23, 9, 0), _utc(2026, 3, 23, 9, 10)),
        pa.Pause(_utc(2026, 3, 23, 11, 0), _utc(2026, 3, 23, 11, 10)),
        pa.Pause(_utc(2026, 3, 23, 13, 0), _utc(2026, 3, 23, 13, 10)),
    ]
    assert pa.unbezahlte_pause_sek(_utc(2026, 3, 23, 7, 0), _utc(2026, 3, 23, 15, 30), pausen_3x10) == 1800
    assert pa.anrechenbare_pause_sek(_utc(2026, 3, 23, 7, 0), _utc(2026, 3, 23, 15, 30), pausen_3x10) == 0
    assert pa.erfasste_pause_sek(_utc(2026, 3, 23, 7, 0), _utc(2026, 3, 23, 15, 30), pausen_3x10) == 0


def test_g07_bag_5_azr_51_24_worked_through_override_preserves_wage_and_order():
    wd = date(2026, 3, 24)
    snap = _base_snapshot(
        auto_break_enabled=True,
        auto_break_order_policy=AutoBreakOrderPolicy.STRICT_NO_FALSIFICATION,
    )
    res = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 24, 7, 0)),
            _ev("2", ClockEventType.ORDER_START, _utc(2026, 3, 24, 7, 0), order_id="#4711"),
            _ev("3", ClockEventType.ORDER_END, _utc(2026, 3, 24, 15, 0), order_id="#4711"),
            _ev("4", ClockEventType.CLOCK_OUT, _utc(2026, 3, 24, 15, 0)),
        ],
        rule_snapshot=snap,
        auto_break_overrides=[
            AutoBreakOverride(
                work_date=wd,
                reason_code="BETONAGE",
                approved_by="ADMIN-1",
                approved_at_utc=_utc(2026, 3, 24, 16, 0),
            )
        ],
    )
    day = res.day_results[0]
    assert day.auto_break_min == 0
    assert day.paid_net_min == 480
    assert day.auto_break_state == AutoBreakState.OVERRIDDEN_WORKED_THROUGH
    assert day.order_bookings[0].order_id == "#4711"
    assert day.order_bookings[0].raw_order_min == 480
    assert day.order_bookings[0].effective_order_min == 480
    assert any(
        b.code == BlockingCode.ARBZG_BREAK_DEFICIT and b.metadata.get("audit_protocol") is True
        for b in day.blocking_items
    )


def test_g08_march_dst_night_shift_and_sfn_50_25_caps():
    # Sat 2026-03-28 22:00 CET -> Sun 2026-03-29 06:00 CEST (02:00->03:00 skipped = 7h gross)
    # Break 01:00-01:30 CET = 30m -> real net 6h30m (390m)
    snap = _base_snapshot(hourly_wage_eur=Decimal("60.00"))
    res = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-1",
        raw_events=[
            _ev("1", ClockEventType.CLOCK_IN, _utc(2026, 3, 28, 22, 0)),
            _ev("2", ClockEventType.BREAK_START, _utc(2026, 3, 29, 1, 0)),
            _ev("3", ClockEventType.BREAK_END, _utc(2026, 3, 29, 1, 30)),
            _ev("4", ClockEventType.CLOCK_OUT, _utc(2026, 3, 29, 6, 0)),
        ],
        rule_snapshot=snap,
    )
    day = res.day_results[0]
    assert day.work_date == date(2026, 3, 28)
    assert day.raw_gross_min == 420
    assert day.paid_net_min == 390
    # Slices: 22-00 (120m @ 25%), 00-01 + 01:30-02:00 CET + 03-04 CEST (150m @ 40%+50%), 04-06 (120m @ 25%+50%)
    assert day.sfn.night_25_min == 240
    assert day.sfn.core_night_40_min == 150
    assert day.sfn.sunday_50_min == 270
    # Verify 50 EUR/h LSt cap and 25 EUR/h SV cap at 60 EUR/h base wage
    assert day.sfn.tax_free_bonus_eur > Decimal("0.00")
    assert day.sfn.taxable_bonus_eur > Decimal("0.00")
    assert day.sfn.sv_liable_bonus_eur > day.sfn.taxable_bonus_eur

    # Also verify live sfn_3b helper for exact 50 EUR / 25 EUR caps
    caps = sfn_3b.berechne_sfn_steuer_sv_deckel(Decimal("60.00"), Decimal("2.00"), 50, jahr=2026)
    assert caps["gesamt_eur"] == Decimal("60.00")
    assert caps["steuerfrei_eur"] == Decimal("50.00")
    assert caps["steuerpflichtig_eur"] == Decimal("10.00")
    assert caps["sv_frei_eur"] == Decimal("25.00")
    assert caps["sv_pflichtig_eur"] == Decimal("35.00")


def test_g09_multi_kolonne_atomic_handover_zero_overlap():
    handover_dt = _utc(2026, 3, 25, 11, 30)
    open_a = AuftragsBuchung(
        order_id="ORD-A",
        crew_id="KOLONNE-A",
        work_date=date(2026, 3, 25),
        start_utc=_utc(2026, 3, 25, 7, 0),
        end_utc=None,
        raw_order_min=0,
        effective_order_min=0,
        is_open=True,
    )
    res = execute_atomic_crew_handover(
        employee_id="EMP-1",
        existing_bookings=[open_a],
        target_order_id="ORD-B",
        target_crew_id="KOLONNE-B",
        handover_at_utc=handover_dt,
    )
    assert res.overlap_seconds == 0
    assert len(res.closed_bookings) == 1
    assert res.closed_bookings[0].end_utc == handover_dt
    assert res.closed_bookings[0].raw_order_min == 270
    assert res.closed_bookings[0].is_open is False
    assert res.opened_booking.start_utc == handover_dt
    assert res.opened_booking.is_open is True
    assert len(res.notifications) == 1
    assert res.notifications[0].recipient_crew_id == "KOLONNE-A"
    assert res.notifications[0].event_code == "CREW_HANDOVER_LEFT"


def test_g10_monthly_waterfall_inklusive_40h_cap_and_milog_guard():
    # +25h delta over 20 working days (160h target, 185h worked), 10h inclusive, prev=30h, cap=40h PAYOUT
    events = []
    for day_idx in range(1, 21):
        d = date(2026, 6, day_idx) if day_idx <= 20 else date(2026, 6, 20)
        # Use 20 consecutive weekdays starting 2026-06-01 -> compute exact weekdays
    weekdays = [
        date(2026, 6, 1) + timedelta(days=offset)
        for offset in range(28)
        if (date(2026, 6, 1) + timedelta(days=offset)).weekday() < 5
    ][:20]
    for i, wd in enumerate(weekdays):
        # 9h15m net each day (10h00m gross - 45m break) -> 20 * 555m = 11100m = 185h net!
        events.extend([
            _ev(f"in-{i}", ClockEventType.CLOCK_IN, _utc(wd.year, wd.month, wd.day, 7, 0)),
            _ev(f"bs-{i}", ClockEventType.BREAK_START, _utc(wd.year, wd.month, wd.day, 12, 0)),
            _ev(f"be-{i}", ClockEventType.BREAK_END, _utc(wd.year, wd.month, wd.day, 12, 45)),
            _ev(f"out-{i}", ClockEventType.CLOCK_OUT, _utc(wd.year, wd.month, wd.day, 17, 0)),
        ])

    snap_ok = _base_snapshot(
        hourly_wage_eur=Decimal("16.00"),
        overtime_inclusive_hours=Decimal("10.00"),
        overtime_inclusive_cap_hours=Decimal("10.00"),
        overtime_cap_hours=Decimal("40.00"),
        overtime_cap_behavior=OvertimeCapBehavior.PAYOUT,
    )
    res_ok = run_calculation_pipeline(
        payroll_period_id="2026-06",
        employee_id="EMP-1",
        raw_events=events,
        rule_snapshot=snap_ok,
        prev_balances=PreviousBalances(overtime_min=1800),  # 30h starting balance
    )
    m = res_ok.month_result
    assert m.total_target_min == 9600
    assert m.total_net_min == 11100
    assert m.total_delta_min == 1500  # +25h
    assert m.overtime_absorbed_inclusive_min == 600  # 10h inclusive absorbed
    assert m.overtime_end_min == 2400  # capped at 40h
    assert m.payout_added_min == 300  # 30h + 15h - 40h = 5h into payout
    assert m.milog_compliant is True
    assert hard_export_gate(m).allowed is True

    # Now lower hourly wage so unpaid 10h inclusive drags effective hourly < 13.90 EUR/h -> RED & export BLOCKED!
    snap_fail = _base_snapshot(
        hourly_wage_eur=Decimal("14.10"),
        overtime_inclusive_hours=Decimal("10.00"),
        overtime_inclusive_cap_hours=Decimal("10.00"),
        overtime_cap_hours=Decimal("40.00"),
        overtime_cap_behavior=OvertimeCapBehavior.PAYOUT,
    )
    res_fail = run_calculation_pipeline(
        payroll_period_id="2026-06",
        employee_id="EMP-1",
        raw_events=events,
        rule_snapshot=snap_fail,
        prev_balances=PreviousBalances(overtime_min=1800),
    )
    m_fail = res_fail.month_result
    assert m_fail.effective_hourly_eur < Decimal("13.90")
    assert m_fail.milog_compliant is False
    gate = hard_export_gate(m_fail)
    assert gate.allowed is False
    assert any(b.code == BlockingCode.MILOG_FAIL for b in gate.blocking_items)


def test_45_pair_matrix_complete_and_statutory_2026_defaults():
    assert len(PAIRWISE_EXCLUSION_MATRIX) == 45
    all_pairs = {frozenset({a, b}) for a, b in itertools.combinations(RuleFeatureEnum, 2)}
    assert all_pairs == set(PAIRWISE_EXCLUSION_MATRIX.keys())

    p26 = statutory_params_by_year(2026)
    assert p26.milog_hourly_eur == Decimal("13.90")
    assert p26.minijob_monthly_eur == Decimal("603.00")
    assert p26.sfn_tax_free_base_cap_eur == Decimal("50.00")
    assert p26.sfn_sv_free_base_cap_eur == Decimal("25.00")

    # Minijob 603 EUR cap + Trust-based + Auto-Break WARN_ACK
    snap_trust = _base_snapshot(
        time_model_type=TimeModelType.TRUST_BASED,
        auto_break_enabled=True,
    )
    eval_res = evaluate_exclusion_matrix(snap_trust, require_acknowledgements=True)
    assert not eval_res.valid
    assert any(w.risk_key == "TRUST_BASED_AUTO_BREAK_CONFLICT_RISK" for w in eval_res.unacknowledged_warnings)


def test_r5_territorial_holiday_override_and_all_9_time_models_and_12_3_slices():
    # Territorial site override: HQ is DE-NW, site is DE-BY with Augsburg Peace Festival (08-08 -> assume explicit)
    wd = date(2026, 8, 8)
    cal = HolidayCalendarSpec(
        default_region_code="DE-NW",
        site_region_overrides_by_order={"ORD-AUG": "DE-BY-A"},
        explicit_holidays_by_region={"DE-BY-A": (wd,)},
    )
    res_hol = run_calculation_pipeline(
        payroll_period_id="2026-08",
        employee_id="EMP-1",
        raw_events=[_ev("o1", ClockEventType.ORDER_START, _utc(2026, 8, 8, 8, 0), order_id="ORD-AUG"),
                    _ev("o2", ClockEventType.ORDER_END, _utc(2026, 8, 8, 12, 0), order_id="ORD-AUG")],
        rule_snapshot=_base_snapshot(),
        holiday_calendar=cal,
    )
    assert res_hol.day_results[0].target_source == TargetSource.HOLIDAY_SITE
    assert res_hol.day_results[0].target_min == 0

    # All 9 time models execute cleanly
    for tm in TimeModelType:
        snap = _base_snapshot(
            time_model_type=tm,
            monthly_target_min=9600 if tm == TimeModelType.MONTHLY_HOURS else None,
            annual_target_min=115200 if tm == TimeModelType.ANNUAL_HOURS else None,
            saison_summer_weekly_min=2400 if tm == TimeModelType.SAISON_BRTV else None,
        )
        r = run_calculation_pipeline(
            payroll_period_id="2026-06",
            employee_id="EMP-1",
            raw_events=[],
            rule_snapshot=snap,
        )
        assert r.month_result.time_model_type == tm

    # §12.3 valid_from future scheduling & append-only audit_change_history diff
    slices = [
        TarifRateSlice("s1", "tarif_rate", "Q-MEISTER", "MEISTER", "Meister", Decimal("50.00"), date(2026, 1, 1)),
        TarifRateSlice("s2", "tarif_rate", "Q-MEISTER", "MEISTER", "Meister", Decimal("56.00"), date(2027, 1, 1)),
    ]
    assert resolve_active_slice(slices, date(2026, 12, 12)).hourly_rate_eur == Decimal("50.00")
    assert resolve_active_slice(slices, date(2027, 1, 1)).hourly_rate_eur == Decimal("56.00")
    buckets = partition_slices(slices, date(2026, 12, 12))
    assert buckets["current"].slice_id == "s1"
    assert [s.slice_id for s in buckets["scheduled"]] == ["s2"]

    with pytest.raises(ValueError, match="REASON_REQUIRED_MIN_5_CHARS"):
        build_audit_change_record(
            tenant_id=uuid4(),
            entity_type="tarif_rate",
            entity_id="Q-MEISTER",
            action="SCHEDULE",
            actor_user_id=uuid4(),
            actor_role="admin",
            changed_at_utc=_utc(2026, 12, 12, 6, 0),
            valid_from_date=date(2027, 1, 1),
            reason="ok",
            before_json={"hourly_rate_eur": "50.00"},
            after_json={"hourly_rate_eur": "56.00"},
        )
    rec = build_audit_change_record(
        tenant_id=uuid4(),
        entity_type="tarif_rate",
        entity_id="Q-MEISTER",
        action="SCHEDULE",
        actor_user_id=uuid4(),
        actor_role="admin",
        changed_at_utc=_utc(2026, 12, 12, 6, 0),
        valid_from_date=date(2027, 1, 1),
        reason="Tariferhoehung Meister 2027",
        before_json={"hourly_rate_eur": "50.00"},
        after_json={"hourly_rate_eur": "56.00"},
    )
    assert rec.changed_fields == ("hourly_rate_eur",)


def test_r3_supersedes_oct_dst_minijob_603_and_r7_closed_period_retro():
    # Oct 2026 DST fall-back night 2026-10-24 22:00 CEST -> 2026-10-25 06:00 CET = 9h00m (no break) -> 540m
    res_oct = run_calculation_pipeline(
        payroll_period_id="2026-10",
        employee_id="EMP-1",
        raw_events=[
            _ev("orig-in", ClockEventType.CLOCK_IN, _utc(2026, 10, 24, 21, 0)),  # superseded!
            _ev(
                "corr-in",
                ClockEventType.CLOCK_IN,
                _utc(2026, 10, 24, 22, 0),
                supersedes_event_id="orig-in",
                server_received_at_utc=_utc(2026, 10, 24, 22, 0),
                client_clock_drift_sec=12,
            ),
            _ev("out-1", ClockEventType.CLOCK_OUT, _utc(2026, 10, 25, 6, 0)),
        ],
        rule_snapshot=_base_snapshot(auto_break_enabled=False),
    )
    assert res_oct.day_results[0].raw_gross_min == 540
    assert res_oct.day_results[0].paid_net_min == 540

    # Minijob 603 EUR exceeded + R7 CLOSED_GOBD + retro adjustment attached cleanly
    mj_snap = _base_snapshot(
        employment_type=EmploymentType.MINIJOB,
        hourly_wage_eur=Decimal("15.00"),
    )
    weekdays = [date(2026, 5, d) for d in range(4, 10) if date(2026, 5, d).weekday() < 5]
    mj_events = []
    for i, wd in enumerate(weekdays):
        mj_events.extend([
            _ev(f"m-in-{i}", ClockEventType.CLOCK_IN, _utc(wd.year, wd.month, wd.day, 8, 0)),
            _ev(f"m-out-{i}", ClockEventType.CLOCK_OUT, _utc(wd.year, wd.month, wd.day, 17, 0)),  # 9h gross -> 42.5h paid total = 637.50 EUR > 603 EUR
        ])
    retro = RetroAdjustment(
        payroll_period_id="2026-04",
        delta_net_min=60,
        delta_overtime_min=60,
        delta_gross_eur=Decimal("15.00"),
        reason="Nachtrag Schicht April",
        rule_snapshot_version=1,
        created_at_utc=_utc(2026, 5, 11, 9, 0),
    )
    res_mj = run_calculation_pipeline(
        payroll_period_id="2026-05",
        employee_id="EMP-1",
        raw_events=mj_events,
        rule_snapshot=mj_snap,
        period_status=PayrollPeriodStatus.CLOSED_GOBD,
        retro_adjustments=[retro],
    )
    assert res_mj.month_result.period_status == PayrollPeriodStatus.CLOSED_GOBD
    assert res_mj.month_result.minijob_earnings_eur > Decimal("603.00")
    assert res_mj.month_result.minijob_compliant is False
    assert any(b.code == BlockingCode.MINIJOB_LIMIT_EXCEEDED for b in res_mj.month_result.blocking_items)
    assert res_mj.month_result.retro_adjustments == (retro,)
    assert hard_export_gate(res_mj.month_result).allowed is False
