"""Stage 5 break classification, >=15m ArbZG block rule, Einschleifregelung & BAG 5 AZR 51/24 state machine."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from app.domain.calc_engine.models import (
    AuftragsBuchung,
    AutoBreakOrderPolicy,
    AutoBreakOverride,
    AutoBreakState,
    BlockingCode,
    BlockingItem,
    ComplianceStatus,
    FixedBreakWindow,
    PayrollPeriodStatus,
    RuleSnapshot,
)
from app.utils.schichtpaarung import resolve_zeitzone

BERLIN_TZ = ZoneInfo("Europe/Berlin")
MIN_ARBZG_BREAK_MINUTES = 15


@dataclass(frozen=True)
class BreakEvalResult:
    paid_interruption_min: int
    unpaid_short_break_min: int
    qualifying_break_min: int
    auto_break_min: int
    paid_net_min: int
    continuous_max_stretch_min: int
    auto_break_state: AutoBreakState
    adjusted_order_bookings: Tuple[AuftragsBuchung, ...]
    blocking_items: Tuple[BlockingItem, ...]
    break_windows_used: Tuple[Tuple[datetime, datetime], ...]
    short_break_windows: Tuple[Tuple[datetime, datetime], ...]


def merge_windows(
    windows: Sequence[Tuple[datetime, datetime]],
    bound_start: datetime,
    bound_end: datetime,
) -> Tuple[Tuple[datetime, datetime], ...]:
    """Clip windows to [bound_start, bound_end] and merge chronological overlaps."""
    clipped: List[Tuple[datetime, datetime]] = []
    for ws, we in windows:
        cs = max(ws, bound_start)
        ce = min(we, bound_end)
        if ce > cs:
            clipped.append((cs, ce))
    if not clipped:
        return ()
    clipped.sort(key=lambda item: (item[0], item[1]))
    merged: List[Tuple[datetime, datetime]] = [clipped[0]]
    for cs, ce in clipped[1:]:
        ls, le = merged[-1]
        if cs <= le:
            merged[-1] = (ls, max(le, ce))
        else:
            merged.append((cs, ce))
    return tuple(merged)


def _minutes(start_utc: datetime, end_utc: datetime) -> int:
    return max(0, int((end_utc - start_utc).total_seconds() // 60))


def _statutory_required_break_min(net_min: int, is_minor: bool) -> int:
    if is_minor:
        if net_min > 360:
            return 60
        if net_min > 270:
            return 30
        return 0
    if net_min > 540:
        return 45
    if net_min > 360:
        return 30
    return 0


def _einschleif_auto_deduction(
    net_before_auto: int,
    qualifying_break_min: int,
    is_minor: bool,
) -> Tuple[int, int]:
    """Compute statutory shortfall and capped auto-break deduction (G05 Einschleifregelung).

    Returns (raw_shortfall_min, auto_deduct_min).
    """
    required = _statutory_required_break_min(net_before_auto, is_minor)
    shortfall = max(0, required - qualifying_break_min)
    if shortfall <= 0:
        return 0, 0
    if is_minor:
        if net_before_auto > 360:
            return shortfall, min(shortfall, net_before_auto - 360)
        return shortfall, min(shortfall, net_before_auto - 270)
    # ArbZG §4: cannot drop net across 6h cliff (e.g. 6:05h -> max 5m, never 30m)
    if net_before_auto <= 540:
        return shortfall, min(shortfall, max(0, net_before_auto - 360))
    # Above 9h: ensure 9h cliff (540m) vs 6h cliff (360m) is respected cleanly
    if qualifying_break_min >= 30:
        return shortfall, min(shortfall, max(0, net_before_auto - 540))
    # Deficit crosses both bands; preserve floor at 360m while closing up to 9h step
    over_540 = min(15, max(0, net_before_auto - 540))
    remaining_deficit = max(0, shortfall - over_540)
    under_or_at_540 = net_before_auto - over_540
    deduct_6h_band = min(remaining_deficit, max(0, under_or_at_540 - 360))
    return shortfall, over_540 + deduct_6h_band


def _fixed_break_windows_utc(
    shift_start_utc: datetime,
    shift_end_utc: datetime,
    fixed_windows: Sequence[FixedBreakWindow],
    event_timezone: Optional[str] = None,
) -> Tuple[Tuple[datetime, datetime], ...]:
    if not fixed_windows:
        return ()
    local_tz = resolve_zeitzone(event_timezone)
    s_loc = shift_start_utc.astimezone(local_tz).date()
    e_loc = shift_end_utc.astimezone(local_tz).date()
    days = (e_loc - s_loc).days + 1
    out: List[Tuple[datetime, datetime]] = []
    for offset in range(max(1, days)):
        day = s_loc + timedelta(days=offset)
        for fw in fixed_windows:
            st = datetime.combine(day, fw.start_local, tzinfo=local_tz)
            en = datetime.combine(day, fw.end_local, tzinfo=local_tz)
            if en <= st:
                en += timedelta(days=1)
            out.append((st.astimezone(shift_start_utc.tzinfo), en.astimezone(shift_start_utc.tzinfo)))
    return tuple(out)


def _max_continuous_work_stretch(
    presence_windows: Sequence[Tuple[datetime, datetime]],
    qualifying_breaks: Sequence[Tuple[datetime, datetime]],
) -> int:
    """Calculate longest contiguous working stretch unbroken by >=15m rest."""
    if not presence_windows:
        return 0
    work_segments: List[Tuple[datetime, datetime]] = []
    for ps, pe in presence_windows:
        cursor = ps
        for bs, be in qualifying_breaks:
            if be <= cursor or bs >= pe:
                continue
            if bs > cursor:
                work_segments.append((cursor, bs))
            cursor = max(cursor, be)
        if cursor < pe:
            work_segments.append((cursor, pe))
    return max((_minutes(s, e) for s, e in work_segments), default=0)


def evaluate_day_breaks(
    *,
    work_date: date,
    presence_windows: Sequence[Tuple[datetime, datetime]],
    recorded_breaks: Sequence[Tuple[datetime, datetime]],
    paid_interruptions: Sequence[Tuple[datetime, datetime]],
    snapshot: RuleSnapshot,
    order_bookings: Sequence[AuftragsBuchung],
    override: Optional[AutoBreakOverride] = None,
    period_status: PayrollPeriodStatus = PayrollPeriodStatus.OPEN,
    is_minor: bool = False,
    event_timezone: Optional[str] = None,
) -> BreakEvalResult:
    """Evaluate breaks, >=15m block rule (G06), Einschleifregelung (G05) & Override (G07)."""
    if not presence_windows:
        return BreakEvalResult(
            paid_interruption_min=0,
            unpaid_short_break_min=0,
            qualifying_break_min=0,
            auto_break_min=0,
            paid_net_min=0,
            continuous_max_stretch_min=0,
            auto_break_state=AutoBreakState.NO_AUTO_BREAK,
            adjusted_order_bookings=tuple(order_bookings),
            blocking_items=(),
            break_windows_used=(),
            short_break_windows=(),
        )

    shift_start = min(s for s, _ in presence_windows)
    shift_end = max(e for _, e in presence_windows)

    # Check if Sachbearbeiter/MA override resolved real breaks first (G07 / §2.3 option 1)
    effective_breaks_input = list(recorded_breaks)
    resolved_real = False
    if override is not None and override.resolved_break_windows:
        effective_breaks_input.extend(override.resolved_break_windows)
        resolved_real = True

    # Fixed windows deduplicate cleanly with recorded breaks inside shift
    fixed_utc = _fixed_break_windows_utc(
        shift_start, shift_end, snapshot.fixed_break_windows, event_timezone=event_timezone
    )
    merged_recorded = merge_windows(effective_breaks_input, shift_start, shift_end)
    merged_paid_int = merge_windows(paid_interruptions, shift_start, shift_end)

    # Merge fixed windows ONLY if employee didn't declare worked-through override
    worked_through_override = override is not None and not override.resolved_break_windows and bool(override.reason_code)
    if fixed_utc and not worked_through_override:
        merged_all_breaks = merge_windows(list(merged_recorded) + list(fixed_utc), shift_start, shift_end)
    else:
        merged_all_breaks = merged_recorded

    qualifying_windows: List[Tuple[datetime, datetime]] = []
    short_windows: List[Tuple[datetime, datetime]] = []
    for bs, be in merged_all_breaks:
        dur = _minutes(bs, be)
        if dur >= MIN_ARBZG_BREAK_MINUTES:
            qualifying_windows.append((bs, be))
        elif snapshot.allow_short_break_credit:
            qualifying_windows.append((bs, be))
        else:
            short_windows.append((bs, be))

    paid_int_min = sum(_minutes(s, e) for s, e in merged_paid_int)
    short_break_min = sum(_minutes(s, e) for s, e in short_windows)
    qualifying_break_min = sum(_minutes(s, e) for s, e in qualifying_windows)
    raw_presence_min = sum(_minutes(s, e) for s, e in presence_windows)

    unpaid_short_deduction = short_break_min if snapshot.unpaid_short_break_reduces_net else 0
    net_before_auto = max(0, raw_presence_min - qualifying_break_min - unpaid_short_deduction)
    shortfall_min, auto_candidate_min = _einschleif_auto_deduction(
        net_before_auto, qualifying_break_min, is_minor
    )
    max_stretch = _max_continuous_work_stretch(presence_windows, qualifying_windows)

    blockers: List[BlockingItem] = []
    if short_windows and not snapshot.allow_short_break_credit:
        blockers.append(
            BlockingItem(
                code=BlockingCode.MIN_BREAK_UNDER_15M,
                severity=ComplianceStatus.YELLOW,
                work_date=work_date,
                metadata={"short_break_min": short_break_min, "count": len(short_windows)},
            )
        )

    if max_stretch > 360:
        blockers.append(
            BlockingItem(
                code=BlockingCode.ARBZG_6H_CONTINUOUS_EXCEEDED,
                severity=ComplianceStatus.RED,
                work_date=work_date,
                metadata={"continuous_min": max_stretch},
            )
        )

    auto_break_min = 0
    auto_state = AutoBreakState.NO_AUTO_BREAK
    adjusted_orders = list(order_bookings)

    if resolved_real:
        auto_state = (
            AutoBreakState.PERIOD_LOCKED
            if period_status == PayrollPeriodStatus.CLOSED_GOBD
            else AutoBreakState.RESOLVED_REAL_BREAK
        )
        # Synchronize resolved real break windows into order durations (1 Wahrheit!)
        synced_orders: List[AuftragsBuchung] = []
        for ob in adjusted_orders:
            if ob.end_utc is None:
                synced_orders.append(ob)
                continue
            overlap_breaks = merge_windows(override.resolved_break_windows, ob.start_utc, ob.end_utc)  # type: ignore[union-attr]
            cut = sum(_minutes(s, e) for s, e in overlap_breaks)
            synced_orders.append(
                AuftragsBuchung(
                    order_id=ob.order_id,
                    crew_id=ob.crew_id,
                    work_date=ob.work_date,
                    start_utc=ob.start_utc,
                    end_utc=ob.end_utc,
                    raw_order_min=ob.raw_order_min,
                    effective_order_min=max(0, ob.raw_order_min - cut),
                    synthetic_auto_break_min=0,
                    is_open=ob.is_open,
                )
            )
        adjusted_orders = synced_orders
    elif worked_through_override and (shortfall_min > 0 or fixed_utc):
        # BAG 5 AZR 51/24 (G07): full wage restored, order stays untouched, ArbZG recorded
        auto_break_min = 0
        auto_state = (
            AutoBreakState.PERIOD_LOCKED
            if period_status == PayrollPeriodStatus.CLOSED_GOBD
            else AutoBreakState.OVERRIDDEN_WORKED_THROUGH
        )
        blockers.append(
            BlockingItem(
                code=BlockingCode.ARBZG_BREAK_DEFICIT,
                severity=ComplianceStatus.YELLOW,
                work_date=work_date,
                metadata={
                    "shortfall_min": shortfall_min,
                    "override_reason": override.reason_code if override else "",
                    "audit_protocol": True,
                },
            )
        )
    elif shortfall_min > 0:
        blockers.append(
            BlockingItem(
                code=BlockingCode.ARBZG_BREAK_DEFICIT,
                severity=ComplianceStatus.RED,
                work_date=work_date,
                metadata={"shortfall_min": shortfall_min},
            )
        )
        if snapshot.auto_break_enabled and auto_candidate_min > 0:
            auto_break_min = auto_candidate_min
            if override is not None and override.reminded_employee:
                auto_state = AutoBreakState.REMINDED_EMPLOYEE
            else:
                auto_state = AutoBreakState.AUTO_BREAK_UNREVIEWED
            blockers.append(
                BlockingItem(
                    code=BlockingCode.AUTO_BREAK_UNREVIEWED,
                    severity=ComplianceStatus.RED,
                    work_date=work_date,
                    metadata={"auto_break_min": auto_break_min, "shortfall_min": shortfall_min},
                )
            )
            if snapshot.auto_break_order_policy == AutoBreakOrderPolicy.SYNC_ORDER_AND_WAGE:
                # Only reduce proportional to opt-in sync policy, tagged SYNTHETIC_AUTO_BREAK
                remaining = auto_break_min
                synced: List[AuftragsBuchung] = []
                for ob in adjusted_orders:
                    cut = min(remaining, ob.raw_order_min)
                    remaining -= cut
                    synced.append(
                        AuftragsBuchung(
                            order_id=ob.order_id,
                            crew_id=ob.crew_id,
                            work_date=ob.work_date,
                            start_utc=ob.start_utc,
                            end_utc=ob.end_utc,
                            raw_order_min=ob.raw_order_min,
                            effective_order_min=ob.raw_order_min - cut,
                            synthetic_auto_break_min=cut,
                            is_open=ob.is_open,
                        )
                    )
                adjusted_orders = synced
            # STRICT_NO_FALSIFICATION: order_bookings.effective_order_min == raw_order_min

    paid_net_min = max(0, net_before_auto - auto_break_min)
    return BreakEvalResult(
        paid_interruption_min=paid_int_min,
        unpaid_short_break_min=short_break_min,
        qualifying_break_min=qualifying_break_min,
        auto_break_min=auto_break_min,
        paid_net_min=paid_net_min,
        continuous_max_stretch_min=max_stretch,
        auto_break_state=auto_state,
        adjusted_order_bookings=tuple(adjusted_orders),
        blocking_items=tuple(blockers),
        break_windows_used=tuple(qualifying_windows),
        short_break_windows=tuple(short_windows),
    )
