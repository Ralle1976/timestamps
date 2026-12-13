"""Pure data contracts for TimeStamps R1-R8 calculation invariants & §12.3-§12.5."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Any, Mapping, Optional, Tuple
from uuid import UUID


class RoundingMode(str, Enum):
    NONE = "NONE"
    PER_PUNCH = "PER_PUNCH"
    DAILY_NET_SUM = "DAILY_NET_SUM"


class PauseRoundingMode(str, Enum):
    NONE = "NONE"
    BEGIN_END = "BEGIN_END"
    DURATION = "DURATION"


class RoundingDirection(str, Enum):
    MATHEMATICAL = "MATHEMATICAL"
    EMPLOYER_FAVORABLE = "EMPLOYER_FAVORABLE"
    EMPLOYEE_FAVORABLE = "EMPLOYEE_FAVORABLE"


class KarenzOrderPolicy(str, Enum):
    ORDER_OVERRIDES_KARENZ = "ORDER_OVERRIDES_KARENZ"
    BLOCK_ORDER_IN_KARENZ = "BLOCK_ORDER_IN_KARENZ"
    SILENT_DIFFERENCE = "SILENT_DIFFERENCE"


class BreakCreditPolicy(str, Enum):
    STRICT_BLOCK_15M = "STRICT_BLOCK_15M"
    ALLOW_SHORT_BREAK_CREDIT = "ALLOW_SHORT_BREAK_CREDIT"


class AutoBreakOrderPolicy(str, Enum):
    STRICT_NO_FALSIFICATION = "STRICT_NO_FALSIFICATION"
    SYNC_ORDER_AND_WAGE = "SYNC_ORDER_AND_WAGE"


class AutoBreakState(str, Enum):
    NO_AUTO_BREAK = "NO_AUTO_BREAK"
    AUTO_BREAK_UNREVIEWED = "AUTO_BREAK_UNREVIEWED"
    REMINDED_EMPLOYEE = "REMINDED_EMPLOYEE"
    RESOLVED_REAL_BREAK = "RESOLVED_REAL_BREAK"
    OVERRIDDEN_WORKED_THROUGH = "OVERRIDDEN_WORKED_THROUGH"
    PERIOD_LOCKED = "PERIOD_LOCKED"


class VacationMode(str, Enum):
    ANNUAL_GRANT = "ANNUAL_GRANT"
    ACCRUAL_TWELFTH = "ACCRUAL_TWELFTH"
    SOKA_BAU = "SOKA_BAU"


class OvertimeCapBehavior(str, Enum):
    NONE = "NONE"
    PAYOUT = "PAYOUT"
    FORFEIT = "FORFEIT"


class TimeModelType(str, Enum):
    STANDARD_WEEKLY = "STANDARD_WEEKLY"
    SHORT_FRIDAY = "SHORT_FRIDAY"
    CUSTOM_WORKDAYS = "CUSTOM_WORKDAYS"
    MONTHLY_HOURS = "MONTHLY_HOURS"
    ANNUAL_HOURS = "ANNUAL_HOURS"
    SAISON_BRTV = "SAISON_BRTV"
    FLEXTIME_AMPEL = "FLEXTIME_AMPEL"
    SHIFT_CYCLE = "SHIFT_CYCLE"
    TRUST_BASED = "TRUST_BASED"


class EmploymentType(str, Enum):
    FULL_TIME = "FULL_TIME"
    PART_TIME = "PART_TIME"
    FLEXTIME = "FLEXTIME"
    SHIFT = "SHIFT"
    MINIJOB = "MINIJOB"
    SHORT_TERM = "SHORT_TERM"
    WORKING_STUDENT = "WORKING_STUDENT"
    APPRENTICE_UNDER_18 = "APPRENTICE_UNDER_18"
    APPRENTICE_18_PLUS = "APPRENTICE_18_PLUS"
    SEASONAL_KUG = "SEASONAL_KUG"
    TRUST_BASED = "TRUST_BASED"


class TargetSource(str, Enum):
    HOLIDAY_SITE = "HOLIDAY_SITE"
    SHIFT_PLAN = "SHIFT_PLAN"
    EMPLOYEE_DAY_OVERRIDE = "EMPLOYEE_DAY_OVERRIDE"
    EMPLOYEE_TIME_MODEL = "EMPLOYEE_TIME_MODEL"
    CREW_DEPARTMENT = "CREW_DEPARTMENT"
    TENANT_CALENDAR = "TENANT_CALENDAR"
    STATUTORY_DEFAULT = "STATUTORY_DEFAULT"


class PayrollPeriodStatus(str, Enum):
    OPEN = "OPEN"
    REVIEW_LOCKED = "REVIEW_LOCKED"
    CLOSED_GOBD = "CLOSED_GOBD"


class ComplianceStatus(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


class RuleConflictAction(str, Enum):
    ALLOW = "ALLOW"
    WARN_ACK = "WARN_ACK"
    HARD_BLOCK = "HARD_BLOCK"


class ClockEventType(str, Enum):
    CLOCK_IN = "CLOCK_IN"
    CLOCK_OUT = "CLOCK_OUT"
    BREAK_START = "BREAK_START"
    BREAK_END = "BREAK_END"
    INTERRUPTION_START = "INTERRUPTION_START"
    INTERRUPTION_END = "INTERRUPTION_END"
    ORDER_START = "ORDER_START"
    ORDER_END = "ORDER_END"


class AbsenceCode(str, Enum):
    U = "U"
    U0_5 = "U0.5"
    K = "K"
    K0 = "K0"
    KK = "KK"
    UEA = "ÜA"
    SU = "SU"
    BU = "BU"
    UNB = "UNB"
    BS = "BS"
    MS = "MS"
    EZ = "EZ"
    SF = "SF"
    KUG = "KUG"
    SKUG = "SKUG"


class BlockingCode(str, Enum):
    RULE_CONFLICT = "RULE_CONFLICT"
    OPEN_PUNCH = "OPEN_PUNCH"
    OVERLAP_CONFLICT = "OVERLAP_CONFLICT"
    AUTO_BREAK_UNREVIEWED = "AUTO_BREAK_UNREVIEWED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    MILOG_FAIL = "MILOG_FAIL"
    MINIJOB_LIMIT_EXCEEDED = "MINIJOB_LIMIT_EXCEEDED"
    WORKING_STUDENT_OVER_20H = "WORKING_STUDENT_OVER_20H"
    ARBZG_MAX_10H_EXCEEDED = "ARBZG_MAX_10H_EXCEEDED"
    ARBZG_BREAK_DEFICIT = "ARBZG_BREAK_DEFICIT"
    MIN_BREAK_UNDER_15M = "MIN_BREAK_UNDER_15M"
    ARBZG_6H_CONTINUOUS_EXCEEDED = "ARBZG_6H_CONTINUOUS_EXCEEDED"
    ARBZG_REST_UNDER_11H = "ARBZG_REST_UNDER_11H"
    JARBSCHG_VIOLATION = "JARBSCHG_VIOLATION"
    CLIENT_CLOCK_DRIFT = "CLIENT_CLOCK_DRIFT"
    MISSING_VACATION_FORFEIT_NOTICE = "MISSING_VACATION_FORFEIT_NOTICE"
    RETRO_PERIOD_LOCKED = "RETRO_PERIOD_LOCKED"
    SICK_IN_VACATION_REBOOKED = "SICK_IN_VACATION_REBOOKED"


class CalculationStageCode(str, Enum):
    STAGE_1_RAW_PAIRING = "STAGE_1_RAW_PAIRING"
    STAGE_2_WORK_DATE_SLICES = "STAGE_2_WORK_DATE_SLICES"
    STAGE_3_KARENZ = "STAGE_3_KARENZ"
    STAGE_4_PER_PUNCH_ROUNDING = "STAGE_4_PER_PUNCH_ROUNDING"
    STAGE_5_BREAKS_AND_AUTO_PAUSE = "STAGE_5_BREAKS_AND_AUTO_PAUSE"
    STAGE_5_5_DAILY_NET_ROUNDING = "STAGE_5_5_DAILY_NET_ROUNDING"
    STAGE_6_TARGET_VS_ACTUAL = "STAGE_6_TARGET_VS_ACTUAL"
    STAGE_7_SFN_3B = "STAGE_7_SFN_3B"
    STAGE_8_MONTHLY_WATERFALL = "STAGE_8_MONTHLY_WATERFALL"
    STAGE_9_ABSENCES_AND_WAGE_TYPES = "STAGE_9_ABSENCES_AND_WAGE_TYPES"
    STAGE_10_COMPLIANCE_GATE = "STAGE_10_COMPLIANCE_GATE"


@dataclass(frozen=True)
class StatutoryParams:
    year: int
    milog_hourly_eur: Decimal
    minijob_monthly_eur: Decimal
    sfn_tax_free_base_cap_eur: Decimal
    sfn_sv_free_base_cap_eur: Decimal
    per_diem_8h_eur: Decimal
    per_diem_24h_eur: Decimal
    breakfast_deduction_eur: Decimal
    efzg_lfz_days: int = 42
    working_student_weekly_hours: Decimal = Decimal("20.00")
    working_student_max_excess_weeks: int = 26
    short_term_max_days: int = 70
    minijob_unforeseen_exceed_limit_12m: int = 2


_STATUTORY_PARAMS_BY_YEAR = {
    2024: StatutoryParams(
        year=2024,
        milog_hourly_eur=Decimal("12.41"),
        minijob_monthly_eur=Decimal("538.00"),
        sfn_tax_free_base_cap_eur=Decimal("50.00"),
        sfn_sv_free_base_cap_eur=Decimal("25.00"),
        per_diem_8h_eur=Decimal("14.00"),
        per_diem_24h_eur=Decimal("28.00"),
        breakfast_deduction_eur=Decimal("5.60"),
    ),
    2025: StatutoryParams(
        year=2025,
        milog_hourly_eur=Decimal("12.82"),
        minijob_monthly_eur=Decimal("556.00"),
        sfn_tax_free_base_cap_eur=Decimal("50.00"),
        sfn_sv_free_base_cap_eur=Decimal("25.00"),
        per_diem_8h_eur=Decimal("14.00"),
        per_diem_24h_eur=Decimal("28.00"),
        breakfast_deduction_eur=Decimal("5.60"),
    ),
    2026: StatutoryParams(
        year=2026,
        milog_hourly_eur=Decimal("13.90"),
        minijob_monthly_eur=Decimal("603.00"),
        sfn_tax_free_base_cap_eur=Decimal("50.00"),
        sfn_sv_free_base_cap_eur=Decimal("25.00"),
        per_diem_8h_eur=Decimal("14.00"),
        per_diem_24h_eur=Decimal("28.00"),
        breakfast_deduction_eur=Decimal("5.60"),
    ),
}


def statutory_params_by_year(year: int) -> StatutoryParams:
    """Return R6 statutory thresholds for year, defaulting safely to 2026."""
    if year in _STATUTORY_PARAMS_BY_YEAR:
        return _STATUTORY_PARAMS_BY_YEAR[year]
    base = _STATUTORY_PARAMS_BY_YEAR[max(_STATUTORY_PARAMS_BY_YEAR)]
    return StatutoryParams(
        year=year,
        milog_hourly_eur=base.milog_hourly_eur,
        minijob_monthly_eur=base.minijob_monthly_eur,
        sfn_tax_free_base_cap_eur=base.sfn_tax_free_base_cap_eur,
        sfn_sv_free_base_cap_eur=base.sfn_sv_free_base_cap_eur,
        per_diem_8h_eur=base.per_diem_8h_eur,
        per_diem_24h_eur=base.per_diem_24h_eur,
        breakfast_deduction_eur=base.breakfast_deduction_eur,
    )


@dataclass(frozen=True)
class PolicyRiskAcknowledgement:
    risk_key: str
    acknowledged_by: str
    acknowledged_at_utc: datetime
    reference_note: str = ""


@dataclass(frozen=True)
class FixedBreakWindow:
    start_local: time
    end_local: time


@dataclass(frozen=True)
class RawClockEvent:
    event_id: str
    employee_id: str
    event_type: ClockEventType
    occurred_at_utc: datetime
    server_received_at_utc: Optional[datetime] = None
    event_timezone: str = "Europe/Berlin"
    contract_timezone: str = "Europe/Berlin"
    client_clock_drift_sec: Optional[int] = None
    supersedes_event_id: Optional[str] = None
    order_id: Optional[str] = None
    crew_id: Optional[str] = None
    paid_interruption: bool = False
    note_internal: Optional[str] = None
    note_customer: Optional[str] = None
    prev_hash: Optional[str] = None
    event_hash: Optional[str] = None
    client_op_id: Optional[str] = None


@dataclass(frozen=True)
class CalendarSlice:
    start_utc: datetime
    end_utc: datetime
    local_date: date
    minutes: int
    is_sunday: bool
    is_holiday: bool
    is_special_pre_holiday: bool
    sfn_night_25_eligible: bool
    sfn_core_night_40_eligible: bool
    sunday_rate_pct: Decimal
    holiday_rate_pct: Decimal
    night_rate_pct: Decimal
    event_timezone: str = "Europe/Berlin"


@dataclass(frozen=True)
class TargetScheduleOverride:
    work_date: date
    daily_target_min: int
    source: TargetSource
    scheduled_start_local: Optional[time] = None
    scheduled_end_local: Optional[time] = None
    site_region_override: Optional[str] = None


@dataclass(frozen=True)
class ApprovedAbsence:
    work_date: date
    code: AbsenceCode
    minutes_credit: Optional[int] = None
    sick_inside_vacation: bool = False
    consecutive_sick_day_number: int = 1
    big_vocational_school_day: bool = False
    vocational_school_minutes: int = 0
    is_employer_recorded: bool = True


@dataclass(frozen=True)
class AutoBreakOverride:
    work_date: date
    reason_code: str
    approved_by: str
    approved_at_utc: datetime
    resolved_break_windows: Tuple[Tuple[datetime, datetime], ...] = ()
    reminded_employee: bool = False


@dataclass(frozen=True)
class HolidayCalendarSpec:
    default_region_code: str = "DE-NW"
    site_region_overrides_by_order: Mapping[str, str] = field(default_factory=dict)
    explicit_holidays_by_region: Mapping[str, Tuple[date, ...]] = field(default_factory=dict)
    dec24_target_pct: int = 50
    dec31_target_pct: int = 50


@dataclass(frozen=True)
class RuleSnapshot:
    rule_model_id: str
    rule_snapshot_version: int
    effective_from: date
    effective_to: Optional[date] = None
    time_model_type: TimeModelType = TimeModelType.STANDARD_WEEKLY
    employment_type: EmploymentType = EmploymentType.FULL_TIME
    rounding_mode: RoundingMode = RoundingMode.NONE
    rounding_interval_min: int = 1
    rounding_direction: RoundingDirection = RoundingDirection.MATHEMATICAL
    pause_rounding_mode: PauseRoundingMode = PauseRoundingMode.NONE
    pause_rounding_interval_min: int = 1
    pause_rounding_threshold_min: int = 0
    karenz_before_min: int = 0
    karenz_after_min: int = 0
    karenz_order_policy: KarenzOrderPolicy = KarenzOrderPolicy.ORDER_OVERRIDES_KARENZ
    karenz_rounding_mismatch_ack: bool = False
    auto_break_enabled: bool = True
    auto_break_order_policy: AutoBreakOrderPolicy = AutoBreakOrderPolicy.STRICT_NO_FALSIFICATION
    auto_break_override_enabled: bool = True
    allow_short_break_credit: bool = False
    deduct_recorded_breaks_from_auto: bool = True
    fixed_break_windows: Tuple[FixedBreakWindow, ...] = ()
    fixed_break_override_enabled: bool = True
    multi_crew_overlap_allowed: bool = False
    weekly_target_min_by_weekday: Tuple[int, ...] = (480, 480, 480, 480, 480, 0, 0)
    monthly_target_min: Optional[int] = None
    annual_target_min: Optional[int] = None
    saison_summer_weekly_min: Optional[int] = None
    saison_winter_weekly_min: Optional[int] = None
    flextime_ampel_yellow_min: int = 1200
    flextime_ampel_red_min: int = 2400
    shift_cycle_pattern: Tuple[str, ...] = ("F", "S", "N", "X")
    overtime_inclusive_hours: Decimal = Decimal("0.00")
    overtime_inclusive_cap_hours: Optional[Decimal] = None
    overtime_cap_hours: Optional[Decimal] = None
    overtime_cap_behavior: OvertimeCapBehavior = OvertimeCapBehavior.NONE
    vacation_modes_configured: Tuple[VacationMode, ...] = (VacationMode.ANNUAL_GRANT,)
    vacation_forfeit_enabled: bool = False
    vacation_forfeit_notice_logged: bool = False
    hourly_wage_eur: Decimal = Decimal("22.00")
    monthly_fixed_salary_eur: Optional[Decimal] = None
    is_fixed_salary: bool = False
    sfn_base_hourly_eur: Optional[Decimal] = None
    sync_order_auto_break_without_client_signoff: bool = False
    birth_date: Optional[date] = None
    default_holiday_region: str = "DE-NW"
    unpaid_short_break_reduces_net: bool = True
    drift_warn_threshold_sec: int = 300
    policy_risk_acknowledgements: Tuple[PolicyRiskAcknowledgement, ...] = ()


@dataclass(frozen=True)
class BlockingItem:
    code: BlockingCode
    severity: ComplianceStatus
    work_date: Optional[date] = None
    employee_id: Optional[str] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CalculationStep:
    stage: CalculationStageCode
    code: str
    work_date: Optional[date] = None
    raw_min: int = 0
    effective_min: int = 0
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AuftragsBuchung:
    order_id: str
    crew_id: Optional[str]
    work_date: date
    start_utc: datetime
    end_utc: Optional[datetime]
    raw_order_min: int
    effective_order_min: int
    synthetic_auto_break_min: int = 0
    is_open: bool = False


@dataclass(frozen=True)
class SfnBreakdown:
    night_25_min: int = 0
    core_night_40_min: int = 0
    sunday_50_min: int = 0
    holiday_125_min: int = 0
    special_150_min: int = 0
    tax_free_bonus_eur: Decimal = Decimal("0.00")
    taxable_bonus_eur: Decimal = Decimal("0.00")
    sv_free_bonus_eur: Decimal = Decimal("0.00")
    sv_liable_bonus_eur: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class DayResult:
    work_date: date
    target_min: int
    target_source: TargetSource
    raw_gross_min: int
    raw_presence_min: int
    paid_interruption_min: int
    unpaid_short_break_min: int
    qualifying_break_min: int
    auto_break_min: int
    paid_net_min: int
    daily_delta_min: int
    karenz_pinned: bool
    karenz_clipped_min: int
    auto_break_state: AutoBreakState
    compliance_status: ComplianceStatus
    blocking_items: Tuple[BlockingItem, ...]
    calendar_slices: Tuple[CalendarSlice, ...]
    sfn: SfnBreakdown
    order_bookings: Tuple[AuftragsBuchung, ...]
    steps: Tuple[CalculationStep, ...]
    info_codes: Tuple[str, ...] = ()
    absence_credit_min: int = 0
    absence_code: Optional[AbsenceCode] = None
    event_timezone: str = "Europe/Berlin"


@dataclass(frozen=True)
class PreviousBalances:
    overtime_min: int = 0
    payout_account_min: int = 0
    forfeited_min: int = 0
    vacation_days_remaining: Decimal = Decimal("0.0")
    minijob_exceeded_months_12m: int = 0
    efzg_sick_days_used: int = 0
    working_student_excess_weeks_26w: int = 0
    short_term_days_used_year: int = 0


@dataclass(frozen=True)
class RetroAdjustment:
    payroll_period_id: str
    delta_net_min: int
    delta_overtime_min: int
    delta_gross_eur: Decimal
    reason: str
    rule_snapshot_version: int
    created_at_utc: datetime


@dataclass(frozen=True)
class MonthResult:
    payroll_period_id: str
    period_status: PayrollPeriodStatus
    employee_id: str
    time_model_type: TimeModelType
    total_target_min: int
    total_net_min: int
    total_delta_min: int
    overtime_start_min: int
    overtime_absorbed_inclusive_min: int
    overtime_end_min: int
    payout_added_min: int
    forfeited_min: int
    account_visible: bool
    effective_hourly_eur: Decimal
    milog_compliant: bool
    minijob_earnings_eur: Decimal
    minijob_compliant: bool
    sfn_total: SfnBreakdown
    vacation_days_deducted: Decimal
    vacation_days_remaining: Decimal
    rebooked_sick_vacation_days: Decimal
    compliance_status: ComplianceStatus
    blocking_items: Tuple[BlockingItem, ...]
    wage_types_eur: Mapping[str, Decimal]
    retro_adjustments: Tuple[RetroAdjustment, ...] = ()


@dataclass(frozen=True)
class HardExportGateResult:
    allowed: bool
    compliance_status: ComplianceStatus
    blocking_items: Tuple[BlockingItem, ...]


def hard_export_gate(month_result: MonthResult) -> HardExportGateResult:
    """R8 deterministic hard gate blocking RED or blocking items before export."""
    blockers = tuple(
        item
        for item in month_result.blocking_items
        if item.severity == ComplianceStatus.RED
    )
    allowed = month_result.compliance_status != ComplianceStatus.RED and not blockers
    return HardExportGateResult(
        allowed=allowed,
        compliance_status=month_result.compliance_status,
        blocking_items=blockers,
    )
