"""Stage 2 calendar_slices[] (DST-safe UTC/Berlin) and Stage 7 §3b EStG SFN with 50€/25€ caps."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, List, Optional, Sequence, Set, Tuple
from zoneinfo import ZoneInfo

from app.domain.calc_engine.models import (
    CalendarSlice,
    HolidayCalendarSpec,
    RuleSnapshot,
    SfnBreakdown,
    StatutoryParams,
)
from app.utils.schichtpaarung import resolve_zeitzone

BERLIN_TZ = ZoneInfo("Europe/Berlin")
UTC_TZ = ZoneInfo("UTC")


def _in_breaks(moment_utc: datetime, breaks_utc: Sequence[Tuple[datetime, datetime]]) -> bool:
    for bs, be in breaks_utc:
        if bs <= moment_utc < be:
            return True
    return False


def resolve_effective_region(
    snapshot: RuleSnapshot,
    calendar_spec: HolidayCalendarSpec,
    order_ids: Sequence[str] = (),
    site_region_override: Optional[str] = None,
) -> str:
    """R5 Territorial principle: active site/order region overrides company default."""
    if site_region_override:
        return site_region_override
    for oid in order_ids:
        if oid in calendar_spec.site_region_overrides_by_order:
            return calendar_spec.site_region_overrides_by_order[oid]
    return calendar_spec.default_region_code or snapshot.default_holiday_region


def _is_holiday_on_local_date(
    local_d: date,
    region_code: str,
    calendar_spec: HolidayCalendarSpec,
) -> bool:
    explicit = calendar_spec.explicit_holidays_by_region.get(region_code, ())
    if local_d in explicit:
        return True
    # Integration fallback onto canonical feiertagskalender if region starts with DE-
    if region_code.startswith("DE-") and len(region_code) == 5:
        try:
            from app.services.feiertagskalender import feiertage_fuer_jahr

            bl = region_code.split("-", 1)[1]
            return local_d in feiertage_fuer_jahr(local_d.year, bl)
        except Exception:
            return False
    return False


def _minute_rates(
    *,
    local_dt: datetime,
    shift_started_before_midnight: bool,
    is_next_day_after_start: bool,
    start_day_was_sunday: bool,
    start_day_was_holiday: bool,
    region_code: str,
    calendar_spec: HolidayCalendarSpec,
) -> Tuple[bool, bool, bool, bool, Decimal, Decimal, Decimal]:
    """Compute §3b EStG flags & percentages for 1 worked UTC minute."""
    d = local_dt.date()
    t = local_dt.time()
    is_in_00_04 = t < time(4, 0)
    is_night_window = (t >= time(20, 0)) or (t < time(6, 0))
    is_core_night = shift_started_before_midnight and is_in_00_04

    night_pct = Decimal("40") if is_core_night else (Decimal("25") if is_night_window else Decimal("0"))

    # §3b Abs. 2 Nr. 2: Sunday/Holiday extends to 00:00-04:00 of following day if work started <=00:00
    is_sunday_own = d.weekday() == 6
    is_sunday_bleed = is_next_day_after_start and is_in_00_04 and start_day_was_sunday
    is_sunday = is_sunday_own or is_sunday_bleed

    is_holiday_own = _is_holiday_on_local_date(d, region_code, calendar_spec)
    is_holiday_bleed = is_next_day_after_start and is_in_00_04 and start_day_was_holiday
    is_dec31_14 = d.month == 12 and d.day == 31 and t >= time(14, 0)
    is_dec24_14 = d.month == 12 and d.day == 24 and t >= time(14, 0)
    is_150_day = (
        (d.month == 5 and d.day == 1)
        or (d.month == 12 and d.day in (25, 26))
        or is_dec24_14
    )

    is_holiday = is_holiday_own or is_holiday_bleed or is_dec31_14 or is_dec24_14

    if is_150_day:
        holiday_pct = Decimal("150")
    elif is_holiday:
        holiday_pct = Decimal("125")
    else:
        holiday_pct = Decimal("0")

    sunday_pct = Decimal("50") if is_sunday else Decimal("0")

    # Sunday and Holiday do NOT stack: take the higher of Sunday/Holiday; Night stacks additively!
    if holiday_pct > Decimal("0"):
        sunday_pct = Decimal("0")

    return (
        is_sunday,
        is_holiday,
        (is_dec24_14 or is_dec31_14),
        is_night_window,
        night_pct,
        sunday_pct,
        holiday_pct,
    )


def build_calendar_slices(
    *,
    presence_windows_utc: Sequence[Tuple[datetime, datetime]],
    unpaid_break_windows_utc: Sequence[Tuple[datetime, datetime]],
    region_code: str,
    calendar_spec: HolidayCalendarSpec,
    event_timezone: Optional[str] = None,
) -> Tuple[CalendarSlice, ...]:
    """Build DST-safe UTC calendar slices grouped by contiguous rate attributes (R1, G08)."""
    if not presence_windows_utc:
        return ()
    local_tz = resolve_zeitzone(event_timezone)
    tz_label = local_tz.key
    ordered_presence = sorted(presence_windows_utc, key=lambda w: w[0])
    shift_start_local = ordered_presence[0][0].astimezone(local_tz)
    start_date_local = shift_start_local.date()
    shift_started_before_midnight = shift_start_local.hour >= 20 or shift_start_local.time() < time(0, 0)
    # Specifically for shifts beginning evening before 00:00 (e.g., 20:00-23:59)
    started_evening = shift_start_local.hour >= 14 and shift_start_local.date() == start_date_local
    start_day_was_sunday = start_date_local.weekday() == 6
    start_day_was_holiday = _is_holiday_on_local_date(start_date_local, region_code, calendar_spec)

    slices: List[CalendarSlice] = []
    cur_start: Optional[datetime] = None
    cur_key: Optional[tuple] = None
    cur_count = 0

    for ps, pe in ordered_presence:
        t_utc = ps.astimezone(UTC_TZ)
        end_utc = pe.astimezone(UTC_TZ)
        while t_utc < end_utc:
            if not _in_breaks(t_utc, unpaid_break_windows_utc):
                loc = t_utc.astimezone(local_tz)
                next_day_flag = started_evening and loc.date() == (start_date_local + timedelta(days=1))
                (
                    is_sun,
                    is_hol,
                    is_pre,
                    is_night,
                    n_pct,
                    s_pct,
                    h_pct,
                ) = _minute_rates(
                    local_dt=loc,
                    shift_started_before_midnight=started_evening,
                    is_next_day_after_start=next_day_flag,
                    start_day_was_sunday=start_day_was_sunday,
                    start_day_was_holiday=start_day_was_holiday,
                    region_code=region_code,
                    calendar_spec=calendar_spec,
                )
                key = (loc.date(), is_sun, is_hol, is_pre, is_night, n_pct, s_pct, h_pct)
                if cur_key == key and cur_start is not None:
                    cur_count += 1
                else:
                    if cur_key is not None and cur_start is not None:
                        slices.append(
                            CalendarSlice(
                                start_utc=cur_start,
                                end_utc=t_utc,
                                local_date=cur_key[0],
                                minutes=cur_count,
                                is_sunday=cur_key[1],
                                is_holiday=cur_key[2],
                                is_special_pre_holiday=cur_key[3],
                                sfn_night_25_eligible=cur_key[5] == Decimal("25"),
                                sfn_core_night_40_eligible=cur_key[5] == Decimal("40"),
                                sunday_rate_pct=cur_key[6],
                                holiday_rate_pct=cur_key[7],
                                night_rate_pct=cur_key[5],
                                event_timezone=tz_label,
                            )
                        )
                    cur_start = t_utc
                    cur_key = key
                    cur_count = 1
            else:
                if cur_key is not None and cur_start is not None:
                    slices.append(
                        CalendarSlice(
                            start_utc=cur_start,
                            end_utc=t_utc,
                            local_date=cur_key[0],
                            minutes=cur_count,
                            is_sunday=cur_key[1],
                            is_holiday=cur_key[2],
                            is_special_pre_holiday=cur_key[3],
                            sfn_night_25_eligible=cur_key[5] == Decimal("25"),
                            sfn_core_night_40_eligible=cur_key[5] == Decimal("40"),
                            sunday_rate_pct=cur_key[6],
                            holiday_rate_pct=cur_key[7],
                            night_rate_pct=cur_key[5],
                            event_timezone=tz_label,
                        )
                    )
                    cur_key = None
                    cur_start = None
                    cur_count = 0
            t_utc += timedelta(minutes=1)

    if cur_key is not None and cur_start is not None and cur_count > 0:
        slices.append(
            CalendarSlice(
                start_utc=cur_start,
                end_utc=cur_start + timedelta(minutes=cur_count),
                local_date=cur_key[0],
                minutes=cur_count,
                is_sunday=cur_key[1],
                is_holiday=cur_key[2],
                is_special_pre_holiday=cur_key[3],
                sfn_night_25_eligible=cur_key[5] == Decimal("25"),
                sfn_core_night_40_eligible=cur_key[5] == Decimal("40"),
                sunday_rate_pct=cur_key[6],
                holiday_rate_pct=cur_key[7],
                night_rate_pct=cur_key[5],
                event_timezone=tz_label,
            )
        )
    return tuple(slices)


def compute_sfn_breakdown(
    slices: Sequence[CalendarSlice],
    base_hourly_eur: Decimal,
    statutory: StatutoryParams,
) -> SfnBreakdown:
    """Calculate §3b EStG tax-free (<=50€/h) and SV-free (<=25€/h) bonuses on slices (G08)."""
    night_25 = 0
    core_night_40 = 0
    sunday_50 = 0
    holiday_125 = 0
    special_150 = 0

    tax_free = Decimal("0.0000")
    taxable = Decimal("0.0000")
    sv_free = Decimal("0.0000")
    sv_liable = Decimal("0.0000")

    tax_cap_rate = min(base_hourly_eur, statutory.sfn_tax_free_base_cap_eur)
    sv_cap_rate = min(base_hourly_eur, statutory.sfn_sv_free_base_cap_eur)

    for sl in slices:
        if sl.night_rate_pct == Decimal("25"):
            night_25 += sl.minutes
        elif sl.night_rate_pct == Decimal("40"):
            core_night_40 += sl.minutes
        if sl.sunday_rate_pct == Decimal("50"):
            sunday_50 += sl.minutes
        if sl.holiday_rate_pct == Decimal("125"):
            holiday_125 += sl.minutes
        elif sl.holiday_rate_pct == Decimal("150"):
            special_150 += sl.minutes

        total_pct = sl.night_rate_pct + sl.sunday_rate_pct + sl.holiday_rate_pct
        if total_pct <= Decimal("0") or sl.minutes <= 0:
            continue
        hours = Decimal(sl.minutes) / Decimal("60")
        pct_factor = total_pct / Decimal("100")

        gross_bonus = hours * base_hourly_eur * pct_factor
        tf_bonus = hours * tax_cap_rate * pct_factor
        sf_bonus = hours * sv_cap_rate * pct_factor

        tax_free += tf_bonus
        taxable += max(Decimal("0"), gross_bonus - tf_bonus)
        sv_free += sf_bonus
        sv_liable += max(Decimal("0"), gross_bonus - sf_bonus)

    q = Decimal("0.01")
    return SfnBreakdown(
        night_25_min=night_25,
        core_night_40_min=core_night_40,
        sunday_50_min=sunday_50,
        holiday_125_min=holiday_125,
        special_150_min=special_150,
        tax_free_bonus_eur=tax_free.quantize(q, rounding=ROUND_HALF_UP),
        taxable_bonus_eur=taxable.quantize(q, rounding=ROUND_HALF_UP),
        sv_free_bonus_eur=sv_free.quantize(q, rounding=ROUND_HALF_UP),
        sv_liable_bonus_eur=sv_liable.quantize(q, rounding=ROUND_HALF_UP),
    )
