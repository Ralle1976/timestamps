"""Stages 8-10: monthly waterfall, all 9 time models, absences, MiLoG/Minijob & R8 gate."""
from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from app.domain.calc_engine.models import (
    AbsenceCode,
    ApprovedAbsence,
    BlockingCode,
    BlockingItem,
    ComplianceStatus,
    DayResult,
    EmploymentType,
    HolidayCalendarSpec,
    MonthResult,
    OvertimeCapBehavior,
    PayrollPeriodStatus,
    PreviousBalances,
    RetroAdjustment,
    RuleSnapshot,
    SfnBreakdown,
    StatutoryParams,
    TargetScheduleOverride,
    TargetSource,
    TimeModelType,
    VacationMode,
)


def resolve_day_target(
    *,
    work_date: date,
    snapshot: RuleSnapshot,
    region_code: str,
    calendar_spec: HolidayCalendarSpec,
    schedule_override: Optional[TargetScheduleOverride] = None,
    absence: Optional[ApprovedAbsence] = None,
) -> Tuple[int, TargetSource, int]:
    """R4 Sollzeit priority cascade returning (effective_target_min, source, absence_credit_min)."""
    from app.domain.calc_engine.sfn import _is_holiday_on_local_date

    # Base weekly/seasonal daily target
    wd = work_date.weekday()
    if snapshot.time_model_type == TimeModelType.SAISON_BRTV:
        is_summer = 4 <= work_date.month <= 11
        seasonal_weekly = (
            snapshot.saison_summer_weekly_min if is_summer else snapshot.saison_winter_weekly_min
        )
        if seasonal_weekly is not None:
            model_min = (seasonal_weekly // 5) if wd < 5 else 0
        else:
            model_min = snapshot.weekly_target_min_by_weekday[wd] if wd < len(snapshot.weekly_target_min_by_weekday) else 0
    elif snapshot.time_model_type == TimeModelType.MONTHLY_HOURS and snapshot.monthly_target_min is not None:
        model_min = (snapshot.monthly_target_min // 21) if wd < 5 else 0
    elif snapshot.time_model_type == TimeModelType.ANNUAL_HOURS and snapshot.annual_target_min is not None:
        model_min = (snapshot.annual_target_min // 252) if wd < 5 else 0
    else:
        model_min = snapshot.weekly_target_min_by_weekday[wd] if wd < len(snapshot.weekly_target_min_by_weekday) else 480

    source = TargetSource.EMPLOYEE_TIME_MODEL
    base_min = model_min

    # Rank 2/3: Shift plan / Employee day override
    if schedule_override is not None:
        base_min = schedule_override.daily_target_min
        source = schedule_override.source

    # Rank 1: Territorial holiday / Dec 24 & Dec 31 special pct
    if _is_holiday_on_local_date(work_date, region_code, calendar_spec):
        base_min = 0
        source = TargetSource.HOLIDAY_SITE
    elif work_date.month == 12 and work_date.day == 24:
        base_min = int(round(base_min * (calendar_spec.dec24_target_pct / 100.0)))
        source = TargetSource.HOLIDAY_SITE
    elif work_date.month == 12 and work_date.day == 31:
        base_min = int(round(base_min * (calendar_spec.dec31_target_pct / 100.0)))
        source = TargetSource.HOLIDAY_SITE

    # Approved absence adjustment (R4 + §5.3 + BBiG §15)
    absence_credit = 0
    if absence is not None:
        if absence.code in (
            AbsenceCode.U, AbsenceCode.K, AbsenceCode.SU, AbsenceCode.BU,
            AbsenceCode.SF, AbsenceCode.KK,
        ):
            absence_credit = absence.minutes_credit if absence.minutes_credit is not None else base_min
        elif absence.code == AbsenceCode.U0_5:
            absence_credit = absence.minutes_credit if absence.minutes_credit is not None else (base_min // 2)
        elif absence.code == AbsenceCode.BS:
            if absence.big_vocational_school_day:
                absence_credit = base_min
            else:
                absence_credit = absence.minutes_credit if absence.minutes_credit is not None else absence.vocational_school_minutes
        elif absence.code in (AbsenceCode.K0, AbsenceCode.UNB, AbsenceCode.MS, AbsenceCode.EZ):
            base_min = 0
            absence_credit = 0
        elif absence.code == AbsenceCode.UEA:
            # Explicit overtime reduction keeps normal base target so absence reduces saldo
            absence_credit = 0

    return base_min, source, absence_credit


def _round_burlg_days(days: Decimal) -> Decimal:
    """§5 Abs. 2 BUrlG: round up fractions >= 0.5, keep < 0.5 exact."""
    whole = int(days)
    frac = days - Decimal(whole)
    if frac >= Decimal("0.5"):
        return Decimal(whole + 1)
    return days


def evaluate_month_waterfall(
    *,
    payroll_period_id: str,
    period_status: PayrollPeriodStatus,
    employee_id: str,
    snapshot: RuleSnapshot,
    day_results: Sequence[DayResult],
    absences: Sequence[ApprovedAbsence],
    prev_balances: PreviousBalances,
    statutory: StatutoryParams,
    retro_adjustments: Sequence[RetroAdjustment] = (),
) -> MonthResult:
    """Stage 8-10 monthly overtime waterfall, MiLoG, Minijob 603€, absences & R8 gate."""
    total_target_min = sum(d.target_min for d in day_results)
    total_worked_net_min = sum(d.paid_net_min for d in day_results)
    total_credited_min = sum(d.paid_net_min + d.absence_credit_min for d in day_results)

    if snapshot.time_model_type == TimeModelType.MONTHLY_HOURS and snapshot.monthly_target_min is not None:
        total_target_min = snapshot.monthly_target_min
    elif snapshot.time_model_type == TimeModelType.ANNUAL_HOURS and snapshot.annual_target_min is not None:
        total_target_min = snapshot.annual_target_min // 12

    total_delta_min = total_credited_min - total_target_min
    if snapshot.time_model_type == TimeModelType.TRUST_BASED and total_delta_min < 0:
        # Trust-based records full ArbZG time without negative-balance deficit penalty
        effective_delta_min = 0
    else:
        effective_delta_min = total_delta_min

    # Stage 8: Overtime waterfall -> Inklusiv -> Account -> Cap (PAYOUT / FORFEIT)
    inclusive_cap_min = int((snapshot.overtime_inclusive_hours * Decimal("60")).to_integral_value())
    if snapshot.overtime_inclusive_cap_hours is not None:
        max_cap_min = int((snapshot.overtime_inclusive_cap_hours * Decimal("60")).to_integral_value())
        inclusive_cap_min = min(inclusive_cap_min, max_cap_min)

    absorbed_inclusive_min = 0
    remaining_delta_min = effective_delta_min
    if remaining_delta_min > 0 and inclusive_cap_min > 0:
        absorbed_inclusive_min = min(remaining_delta_min, inclusive_cap_min)
        remaining_delta_min -= absorbed_inclusive_min

    raw_overtime_end = prev_balances.overtime_min + remaining_delta_min
    payout_added_min = 0
    forfeited_min = 0
    overtime_end_min = raw_overtime_end

    if snapshot.overtime_cap_hours is not None:
        cap_min = int((snapshot.overtime_cap_hours * Decimal("60")).to_integral_value())
        if raw_overtime_end > cap_min:
            overflow = raw_overtime_end - cap_min
            overtime_end_min = cap_min
            if snapshot.overtime_cap_behavior == OvertimeCapBehavior.PAYOUT:
                payout_added_min = overflow
            elif snapshot.overtime_cap_behavior == OvertimeCapBehavior.FORFEIT:
                forfeited_min = overflow

    account_visible = bool(
        prev_balances.overtime_min != 0
        or overtime_end_min != 0
        or remaining_delta_min != 0
        or absorbed_inclusive_min != 0
        or payout_added_min != 0
    )

    blockers: List[BlockingItem] = []
    for d in day_results:
        blockers.extend(d.blocking_items)

    # Flextime Ampel threshold
    if snapshot.time_model_type == TimeModelType.FLEXTIME_AMPEL:
        if abs(overtime_end_min) > snapshot.flextime_ampel_red_min:
            blockers.append(
                BlockingItem(
                    code=BlockingCode.OVERLAP_CONFLICT,
                    severity=ComplianceStatus.YELLOW,
                    employee_id=employee_id,
                    metadata={"flextime_overtime_min": overtime_end_min, "ampel": "RED"},
                )
            )

    # Stage 9: Absences (Vacation, §9 BUrlG sick-in-vacation, EFZG 42d)
    vacation_deducted = Decimal("0.0")
    rebooked_sick = Decimal("0.0")
    for ab in absences:
        if ab.sick_inside_vacation:
            rebooked_sick += Decimal("1.0")
            blockers.append(
                BlockingItem(
                    code=BlockingCode.SICK_IN_VACATION_REBOOKED,
                    severity=ComplianceStatus.YELLOW,
                    work_date=ab.work_date,
                    employee_id=employee_id,
                )
            )
            continue
        if ab.code == AbsenceCode.U:
            vacation_deducted += Decimal("1.0")
        elif ab.code == AbsenceCode.U0_5:
            vacation_deducted += Decimal("0.5")

    mode = snapshot.vacation_modes_configured[0] if snapshot.vacation_modes_configured else VacationMode.ANNUAL_GRANT
    vac_remaining = prev_balances.vacation_days_remaining - vacation_deducted + rebooked_sick
    if mode == VacationMode.ACCRUAL_TWELFTH:
        vac_remaining = _round_burlg_days(vac_remaining)

    # Aggregate SFN totals
    q = Decimal("0.01")
    sfn_total = SfnBreakdown(
        night_25_min=sum(d.sfn.night_25_min for d in day_results),
        core_night_40_min=sum(d.sfn.core_night_40_min for d in day_results),
        sunday_50_min=sum(d.sfn.sunday_50_min for d in day_results),
        holiday_125_min=sum(d.sfn.holiday_125_min for d in day_results),
        special_150_min=sum(d.sfn.special_150_min for d in day_results),
        tax_free_bonus_eur=sum((d.sfn.tax_free_bonus_eur for d in day_results), Decimal("0.00")).quantize(q),
        taxable_bonus_eur=sum((d.sfn.taxable_bonus_eur for d in day_results), Decimal("0.00")).quantize(q),
        sv_free_bonus_eur=sum((d.sfn.sv_free_bonus_eur for d in day_results), Decimal("0.00")).quantize(q),
        sv_liable_bonus_eur=sum((d.sfn.sv_liable_bonus_eur for d in day_results), Decimal("0.00")).quantize(q),
    )

    # Effective wage & MiLoG check (G10)
    worked_hours = Decimal(total_worked_net_min) / Decimal("60")
    paid_non_overtime_min = max(0, total_credited_min - payout_added_min - absorbed_inclusive_min)
    payout_eur = ((Decimal(payout_added_min) / Decimal("60")) * snapshot.hourly_wage_eur).quantize(
        q, rounding=ROUND_HALF_UP
    )

    if snapshot.is_fixed_salary and snapshot.monthly_fixed_salary_eur is not None:
        regular_pay_eur = snapshot.monthly_fixed_salary_eur
        wage_types: Dict[str, Decimal] = {
            "festgehalt": regular_pay_eur.quantize(q, rounding=ROUND_HALF_UP),
            "normalstunden": Decimal("0.00"),
            "urlaub": Decimal("0.00"),
            "krank": Decimal("0.00"),
            "ueberstunden_auszahlung": payout_eur,
            "sfn_steuerfrei": sfn_total.tax_free_bonus_eur,
            "sfn_steuerpflichtig": sfn_total.taxable_bonus_eur,
        }
    else:
        regular_pay_eur = (Decimal(paid_non_overtime_min) / Decimal("60")) * snapshot.hourly_wage_eur
        wage_types = {
            "normalstunden": regular_pay_eur.quantize(q, rounding=ROUND_HALF_UP),
            "ueberstunden_auszahlung": payout_eur,
            "sfn_steuerfrei": sfn_total.tax_free_bonus_eur,
            "sfn_steuerpflichtig": sfn_total.taxable_bonus_eur,
        }

    total_actual_hours = Decimal(total_worked_net_min) / Decimal("60")
    total_gross_for_milog = regular_pay_eur + payout_eur
    if total_actual_hours > Decimal("0"):
        effective_hourly = (total_gross_for_milog / total_actual_hours).quantize(q, rounding=ROUND_HALF_UP)
        milog_ok = effective_hourly >= statutory.milog_hourly_eur
    else:
        effective_hourly = snapshot.hourly_wage_eur.quantize(q, rounding=ROUND_HALF_UP)
        milog_ok = effective_hourly >= statutory.milog_hourly_eur or total_target_min == 0

    if not milog_ok:
        blockers.append(
            BlockingItem(
                code=BlockingCode.MILOG_FAIL,
                severity=ComplianceStatus.RED,
                employee_id=employee_id,
                metadata={
                    "effective_hourly_eur": str(effective_hourly),
                    "required_milog_eur": str(statutory.milog_hourly_eur),
                },
            )
        )

    # Minijob 603€ limit (R6 / §5.1)
    minijob_earnings = (regular_pay_eur + payout_eur).quantize(q, rounding=ROUND_HALF_UP)
    minijob_ok = True
    if snapshot.employment_type == EmploymentType.MINIJOB:
        if minijob_earnings > statutory.minijob_monthly_eur:
            minijob_ok = False
            blockers.append(
                BlockingItem(
                    code=BlockingCode.MINIJOB_LIMIT_EXCEEDED,
                    severity=ComplianceStatus.RED,
                    employee_id=employee_id,
                    metadata={
                        "earnings_eur": str(minijob_earnings),
                        "limit_eur": str(statutory.minijob_monthly_eur),
                    },
                )
            )

    # Working student 20h check
    if snapshot.employment_type == EmploymentType.WORKING_STUDENT and day_results:
        weekly_hours = total_actual_hours / Decimal(max(1, len(day_results) / 5))
        if weekly_hours > statutory.working_student_weekly_hours:
            blockers.append(
                BlockingItem(
                    code=BlockingCode.WORKING_STUDENT_OVER_20H,
                    severity=ComplianceStatus.YELLOW,
                    employee_id=employee_id,
                    metadata={"avg_weekly_hours": str(weekly_hours.quantize(q))},
                )
            )

    if any(b.severity == ComplianceStatus.RED for b in blockers):
        overall_status = ComplianceStatus.RED
    elif any(b.severity == ComplianceStatus.YELLOW for b in blockers):
        overall_status = ComplianceStatus.YELLOW
    else:
        overall_status = ComplianceStatus.GREEN

    return MonthResult(
        payroll_period_id=payroll_period_id,
        period_status=period_status,
        employee_id=employee_id,
        time_model_type=snapshot.time_model_type,
        total_target_min=total_target_min,
        total_net_min=total_worked_net_min,
        total_delta_min=effective_delta_min,
        overtime_start_min=prev_balances.overtime_min,
        overtime_absorbed_inclusive_min=absorbed_inclusive_min,
        overtime_end_min=overtime_end_min,
        payout_added_min=payout_added_min,
        forfeited_min=forfeited_min,
        account_visible=account_visible,
        effective_hourly_eur=effective_hourly,
        milog_compliant=milog_ok,
        minijob_earnings_eur=minijob_earnings,
        minijob_compliant=minijob_ok,
        sfn_total=sfn_total,
        vacation_days_deducted=vacation_deducted,
        vacation_days_remaining=vac_remaining,
        rebooked_sick_vacation_days=rebooked_sick,
        compliance_status=overall_status,
        blocking_items=tuple(blockers),
        wage_types_eur=wage_types,
        retro_adjustments=tuple(retro_adjustments),
    )
