"""10-stage calc_engine bridge for ist_abgleich_tag (Wave 4 Slice 2B).

Adapts ORM/service inputs (Zeiteintrag, Antrag, TenantSettings) to the pure
stateless 10-stage calculation pipeline (R1-R8, SFN §3b, monthly waterfall) and
returns both the structured DayResult and a summary dict compatible with
``ist_abgleich_tag.berechne_tag``.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import structlog

from app.domain.calc_engine.models import (
    AbsenceCode,
    ApprovedAbsence,
    AutoBreakOverride,
    ClockEventType,
    ComplianceStatus,
    DayResult,
    HolidayCalendarSpec,
    RawClockEvent,
    RoundingMode,
    RuleSnapshot,
    StatutoryParams,
    TargetScheduleOverride,
    TargetSource,
    statutory_params_by_year,
)
from app.domain.calc_engine.pipeline import PipelineResult, run_calculation_pipeline
from app.utils.schichtpaarung import (
    aware,
    merge_intervalle,
    paare_pausen,
    pausen_in_fenster,
    schichten_nach_tag,
)

_TYP_MAP: Dict[str, ClockEventType] = {
    "kommen": ClockEventType.CLOCK_IN,
    "gehen": ClockEventType.CLOCK_OUT,
    "pause_start": ClockEventType.BREAK_START,
    "pause_ende": ClockEventType.BREAK_END,
    "dienstgang": ClockEventType.INTERRUPTION_START,
}

_REVERSE_TYP_MAP: Dict[ClockEventType, str] = {
    ClockEventType.CLOCK_IN: "kommen",
    ClockEventType.CLOCK_OUT: "gehen",
    ClockEventType.BREAK_START: "pause_start",
    ClockEventType.BREAK_END: "pause_ende",
}

_ABSENCE_MAP: Dict[str, AbsenceCode] = {
    "urlaub": AbsenceCode.U,
    "krank": AbsenceCode.K,
    "krank_ohne_lfz": AbsenceCode.K0,
    "kind_krank": AbsenceCode.KK,
    "sonderurlaub": AbsenceCode.SU,
    "fortbildung": AbsenceCode.BU,
    "berufsschule": AbsenceCode.BS,
    "unbezahlt": AbsenceCode.UNB,
    "mutterschutz": AbsenceCode.MS,
    "elternzeit": AbsenceCode.EZ,
    "fza": AbsenceCode.UEA,
    "gleitzeit": AbsenceCode.UEA,
    "kurzarbeit": AbsenceCode.KUG,
    "saison_kug": AbsenceCode.SKUG,
}

_RUNDUNG_MAP: Dict[str, Tuple[RoundingMode, int]] = {
    "keine": (RoundingMode.NONE, 1),
    "5_min": (RoundingMode.DAILY_NET_SUM, 5),
    "15_min": (RoundingMode.DAILY_NET_SUM, 15),
    "30_min": (RoundingMode.DAILY_NET_SUM, 30),
}

logger = structlog.get_logger()


@dataclass(frozen=True)
class IstAbgleichBridgeResult:
    """Combined output of the 10-stage calc_engine adapter."""

    day_result: DayResult
    pipeline_result: PipelineResult
    statutory: StatutoryParams
    tag_ergebnis: Dict[str, Any]


def _to_raw_event(ev: Any, *, idx: int, default_employee_id: str) -> Optional[RawClockEvent]:
    if isinstance(ev, RawClockEvent):
        return ev
    if getattr(ev, "is_storniert", False):
        return None
    typ_raw = getattr(ev, "typ", None)
    event_type = _TYP_MAP.get(str(typ_raw or "").strip().lower())
    if event_type is None:
        return None
    ts = getattr(ev, "occurred_at_utc", None) or getattr(ev, "timestamp", None)
    if ts is None:
        return None
    ts_utc = aware(ts).astimezone(timezone.utc)
    server_ts = getattr(ev, "server_received_at_utc", None)
    server_utc = aware(server_ts).astimezone(timezone.utc) if server_ts is not None else None
    auftrag_id = getattr(ev, "auftrag_id", None)
    kolonne_id = getattr(ev, "kolonne_id", None)
    return RawClockEvent(
        event_id=str(getattr(ev, "id", None) or f"ze-{idx}"),
        employee_id=str(getattr(ev, "user_id", None) or default_employee_id),
        event_type=event_type,
        occurred_at_utc=ts_utc,
        server_received_at_utc=server_utc,
        event_timezone=(str(getattr(ev, "event_timezone", None) or "").strip() or "Europe/Berlin"),
        order_id=str(auftrag_id) if auftrag_id is not None else None,
        crew_id=str(kolonne_id) if kolonne_id is not None else None,
    )


def _to_approved_absences(antraege: Sequence[Any], tag: date) -> Tuple[ApprovedAbsence, ...]:
    direct: List[ApprovedAbsence] = []
    codes_on_tag: List[AbsenceCode] = []

    for item in antraege:
        if isinstance(item, ApprovedAbsence):
            if item.work_date == tag:
                direct.append(item)
            continue
        typ = str(getattr(item, "typ", "") or "").strip().lower()
        status_val = str(getattr(item, "status", "") or "").strip().lower()
        von = getattr(item, "von_datum", None)
        bis = getattr(item, "bis_datum", None)
        if von is None or bis is None or not (von <= tag <= bis):
            continue
        ist_krank = typ in ("krank", "krank_ohne_lfz")
        if not (status_val == "genehmigt" or (ist_krank and status_val == "angezeigt")):
            continue
        code = _ABSENCE_MAP.get(typ)
        if code is not None:
            codes_on_tag.append(code)

    if direct:
        return tuple(direct)

    has_vacation = any(c in (AbsenceCode.U, AbsenceCode.U0_5) for c in codes_on_tag)
    has_sick = any(c in (AbsenceCode.K, AbsenceCode.K0) for c in codes_on_tag)
    if has_vacation and has_sick:
        # Preserve vacation for Stage 9 deduction and flag sick_inside_vacation for §9 BUrlG rebook.
        return (
            ApprovedAbsence(work_date=tag, code=AbsenceCode.U),
            ApprovedAbsence(work_date=tag, code=AbsenceCode.K, sick_inside_vacation=True),
        )
    if has_sick:
        sick_code = AbsenceCode.K if AbsenceCode.K in codes_on_tag else AbsenceCode.K0
        return (ApprovedAbsence(work_date=tag, code=sick_code),)
    if codes_on_tag:
        return (ApprovedAbsence(work_date=tag, code=codes_on_tag[0]),)
    return ()


def _build_rule_snapshot(
    *,
    tag: date,
    tenant_settings: Optional[Any],
    region: str,
    hourly_wage_eur: Optional[Decimal],
) -> RuleSnapshot:
    rundung_key = str(getattr(tenant_settings, "rundung", None) or "keine").strip().lower()
    rounding_mode, rounding_interval = _RUNDUNG_MAP.get(rundung_key, (RoundingMode.NONE, 1))
    auto_break = (
        bool(getattr(tenant_settings, "pause_automatisch", True))
        if tenant_settings is not None
        else True
    )
    wage = hourly_wage_eur if hourly_wage_eur is not None else Decimal("22.00")
    return RuleSnapshot(
        rule_model_id="IST-ABGLEICH-BRIDGE",
        rule_snapshot_version=1,
        effective_from=date(tag.year, 1, 1),
        rounding_mode=rounding_mode,
        rounding_interval_min=rounding_interval,
        auto_break_enabled=auto_break,
        hourly_wage_eur=wage,
        default_holiday_region=region,
    )


def _extract_day_windows(events: Sequence[RawClockEvent], tag: date) -> Tuple[list, list]:
    legacy_like = [
        SimpleNamespace(
            typ=_REVERSE_TYP_MAP[e.event_type],
            timestamp=e.occurred_at_utc,
            event_timezone=e.event_timezone,
        )
        for e in events
        if e.event_type in _REVERSE_TYP_MAP
    ]
    schichten_by_tag, _ = schichten_nach_tag(legacy_like)
    pausen = paare_pausen(legacy_like)
    day_shifts = schichten_by_tag.get(tag, [])
    pausen_fenster: List[Tuple[datetime, datetime]] = []
    for s, e in day_shifts:
        if e is not None:
            pausen_fenster.extend(merge_intervalle(pausen_in_fenster(pausen, s, e)))
    return day_shifts, pausen_fenster


def _saldierung_typ(day_result: DayResult) -> str:
    if day_result.paid_net_min > 0 or day_result.raw_presence_min > 0:
        return "arbeit"
    if day_result.absence_code in (AbsenceCode.K, AbsenceCode.K0, AbsenceCode.KK):
        return "krank"
    if day_result.absence_code in (AbsenceCode.U, AbsenceCode.U0_5, AbsenceCode.SU):
        return "urlaub"
    if day_result.target_source == TargetSource.HOLIDAY_SITE:
        return "feiertag"
    if day_result.absence_code is not None:
        return day_result.absence_code.value.lower()
    return "frei"


def berechne_tag_10_stufen(
    events: Sequence[Any],
    tag: date,
    soll_minuten: int = 480,
    region: str = "DE-NW",
    *,
    antraege: Sequence[Any] = (),
    tenant_settings: Optional[Any] = None,
    rule_snapshot: Optional[RuleSnapshot] = None,
    feiertage: Sequence[date] = (),
    employee_id: str = "EMP-1",
    payroll_period_id: Optional[str] = None,
    hourly_wage_eur: Optional[Decimal] = None,
    scheduled_start_local: Optional[time] = None,
    scheduled_end_local: Optional[time] = None,
    auto_break_overrides: Sequence[AutoBreakOverride] = (),
    tenant_id: Optional[Any] = None,
) -> IstAbgleichBridgeResult:
    """Run the 10-stage calc_engine pipeline for ``tag`` and map into TagErgebnis."""
    raw_events = [
        mapped
        for idx, ev in enumerate(events)
        if (mapped := _to_raw_event(ev, idx=idx, default_employee_id=employee_id)) is not None
    ]
    absences = _to_approved_absences(antraege, tag)
    snapshot = rule_snapshot or _build_rule_snapshot(
        tag=tag,
        tenant_settings=tenant_settings,
        region=region,
        hourly_wage_eur=hourly_wage_eur,
    )
    cal_spec = HolidayCalendarSpec(
        default_region_code=region,
        explicit_holidays_by_region={region: tuple(feiertage)} if feiertage else {},
    )
    schedule_override = TargetScheduleOverride(
        work_date=tag,
        daily_target_min=max(0, int(soll_minuten)),
        source=TargetSource.EMPLOYEE_TIME_MODEL,
        scheduled_start_local=scheduled_start_local,
        scheduled_end_local=scheduled_end_local,
    )
    period_id = payroll_period_id or f"{tag.year:04d}-{tag.month:02d}"
    pipeline_res = run_calculation_pipeline(
        payroll_period_id=period_id,
        employee_id=employee_id,
        raw_events=raw_events,
        rule_snapshot=snapshot,
        approved_absences=absences,
        holiday_calendar=cal_spec,
        schedule_overrides=(schedule_override,),
        auto_break_overrides=auto_break_overrides,
        reference_year=tag.year,
    )
    day_result = next(d for d in pipeline_res.day_results if d.work_date == tag)
    statutory = statutory_params_by_year(tag.year)

    resolved_tenant_id = (
        tenant_id
        if tenant_id is not None
        else getattr(tenant_settings, "tenant_id", None)
    )
    has_arbzg_warning = (
        day_result.compliance_status != ComplianceStatus.GREEN
        or bool(day_result.blocking_items)
        or pipeline_res.month_result.compliance_status != ComplianceStatus.GREEN
    )
    log_payload: Dict[str, Any] = {
        "employee_id": str(employee_id),
        "work_date": tag.isoformat(),
        "compliance_status": day_result.compliance_status.value,
        "blocking_codes": [b.code.value for b in day_result.blocking_items],
        "paid_net_min": day_result.paid_net_min,
        "target_min": day_result.target_min,
        "trace_summary": pipeline_res.trace_summary(),
    }
    if resolved_tenant_id is not None:
        log_payload["tenant_id"] = str(resolved_tenant_id)
    if has_arbzg_warning:
        logger.info("calc_engine_evaluated", **log_payload)
    else:
        logger.debug("calc_engine_evaluated", **log_payload)

    day_shifts, pausen_fenster = _extract_day_windows(raw_events, tag)

    def _iso(ts: Optional[datetime]) -> Optional[str]:
        return aware(ts).isoformat() if ts is not None else None

    recorded_break_min = day_result.qualifying_break_min + day_result.unpaid_short_break_min
    total_break_min = recorded_break_min + day_result.auto_break_min
    raw_net_min = max(day_result.raw_presence_min - recorded_break_min, 0)

    tag_ergebnis: Dict[str, Any] = {
        "schicht_start": aware(day_shifts[0][0]) if day_shifts else None,
        "schicht_ende": (
            aware(day_shifts[0][1])
            if day_shifts and day_shifts[0][1] is not None
            else None
        ),
        "weitere_schichten": [
            {"start": _iso(s), "ende": _iso(e)} for s, e in day_shifts[1:]
        ] or None,
        "pausen": [{"start": _iso(s), "ende": _iso(e)} for s, e in pausen_fenster] or None,
        "brutto_sek": day_result.raw_presence_min * 60,
        "pausen_sek": total_break_min * 60,
        "netto_sek": raw_net_min * 60,
        "netto_gerundet_sek": day_result.paid_net_min * 60,
        "soll_minuten": day_result.target_min,
        "ist_netto_minuten": day_result.paid_net_min,
        "saldo_minuten": day_result.daily_delta_min,
        "auto_pause_minuten": day_result.auto_break_min,
        "abwesenheit_code": day_result.absence_code.value if day_result.absence_code else None,
        "abwesenheit_gutschrift_min": day_result.absence_credit_min,
        "saldierung_typ": _saldierung_typ(day_result),
        "sfn": {
            "night_25_min": day_result.sfn.night_25_min,
            "core_night_40_min": day_result.sfn.core_night_40_min,
            "sunday_50_min": day_result.sfn.sunday_50_min,
            "holiday_125_min": day_result.sfn.holiday_125_min,
            "special_150_min": day_result.sfn.special_150_min,
            "tax_free_bonus_eur": str(day_result.sfn.tax_free_bonus_eur),
            "taxable_bonus_eur": str(day_result.sfn.taxable_bonus_eur),
            "sv_free_bonus_eur": str(day_result.sfn.sv_free_bonus_eur),
            "sv_liable_bonus_eur": str(day_result.sfn.sv_liable_bonus_eur),
        },
        "compliance_status": day_result.compliance_status.value,
        "event_timezone": day_result.event_timezone,
        "blocking_codes": [b.code.value for b in day_result.blocking_items],
        "steps": [
            {
                "stage": s.stage.value,
                "code": s.code,
                "raw_min": s.raw_min,
                "effective_min": s.effective_min,
            }
            for s in day_result.steps
        ],
    }
    return IstAbgleichBridgeResult(
        day_result=day_result,
        pipeline_result=pipeline_res,
        statutory=statutory,
        tag_ergebnis=tag_ergebnis,
    )
