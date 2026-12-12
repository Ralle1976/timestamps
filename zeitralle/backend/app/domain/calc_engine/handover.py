"""G09 Multi-Kolonne atomic handover (0s overlap + crew leader push notification)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from app.domain.calc_engine.models import AuftragsBuchung


@dataclass(frozen=True)
class HandoverNotification:
    recipient_crew_id: str
    event_code: str
    employee_id: str
    closed_order_id: str
    opened_order_id: str
    handover_at_utc: datetime


@dataclass(frozen=True)
class HandoverResult:
    closed_bookings: Tuple[AuftragsBuchung, ...]
    opened_booking: AuftragsBuchung
    overlap_seconds: int
    notifications: Tuple[HandoverNotification, ...]


def execute_atomic_crew_handover(
    *,
    employee_id: str,
    existing_bookings: Sequence[AuftragsBuchung],
    target_order_id: str,
    target_crew_id: Optional[str],
    handover_at_utc: datetime,
) -> HandoverResult:
    """Atomically close active crew/order bookings at handover_at_utc and open target booking."""
    closed: List[AuftragsBuchung] = []
    notifications: List[HandoverNotification] = []

    for ob in existing_bookings:
        if not ob.is_open:
            continue
        if handover_at_utc < ob.start_utc:
            raise ValueError("HANDOVER_BEFORE_OPEN_START")
        raw_min = int((handover_at_utc - ob.start_utc).total_seconds() // 60)
        closed.append(
            AuftragsBuchung(
                order_id=ob.order_id,
                crew_id=ob.crew_id,
                work_date=ob.work_date,
                start_utc=ob.start_utc,
                end_utc=handover_at_utc,
                raw_order_min=raw_min,
                effective_order_min=raw_min,
                synthetic_auto_break_min=0,
                is_open=False,
            )
        )
        if ob.crew_id and ob.crew_id != target_crew_id:
            notifications.append(
                HandoverNotification(
                    recipient_crew_id=ob.crew_id,
                    event_code="CREW_HANDOVER_LEFT",
                    employee_id=employee_id,
                    closed_order_id=ob.order_id,
                    opened_order_id=target_order_id,
                    handover_at_utc=handover_at_utc,
                )
            )

    opened = AuftragsBuchung(
        order_id=target_order_id,
        crew_id=target_crew_id,
        work_date=handover_at_utc.date(),
        start_utc=handover_at_utc,
        end_utc=None,
        raw_order_min=0,
        effective_order_min=0,
        synthetic_auto_break_min=0,
        is_open=True,
    )

    overlap_seconds = max(
        (int((b.end_utc - opened.start_utc).total_seconds()) for b in closed if b.end_utc is not None),
        default=0,
    )
    return HandoverResult(
        closed_bookings=tuple(closed),
        opened_booking=opened,
        overlap_seconds=max(0, overlap_seconds),
        notifications=tuple(notifications),
    )


def detect_order_overlaps(bookings: Sequence[AuftragsBuchung]) -> Tuple[Tuple[AuftragsBuchung, AuftragsBuchung], ...]:
    """Identify any overlapping closed or open order bookings for an employee."""
    ordered = sorted(bookings, key=lambda b: (b.start_utc, b.order_id))
    overlaps: List[Tuple[AuftragsBuchung, AuftragsBuchung]] = []
    for idx in range(len(ordered) - 1):
        cur = ordered[idx]
        nxt = ordered[idx + 1]
        if cur.end_utc is None or cur.end_utc > nxt.start_utc:
            overlaps.append((cur, nxt))
    return tuple(overlaps)
