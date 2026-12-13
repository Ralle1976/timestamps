"""§12.3 Generic append-only audit change history and valid_from slice helpers."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, Iterable, Mapping, Optional, Protocol, Tuple, TypeVar
from uuid import UUID

REQUIRE_REASON_ENTITY_TYPES = frozenset({
    "time_model",
    "rule_snapshot",
    "tarif_rate",
    "qualification_rate",
    "leistung_rate",
    "correction",
    "clock_event_correction",
    "payroll_period",
    "retro_adjustment",
})


class EffectiveDatedSlice(Protocol):
    @property
    def valid_from(self) -> date: ...

    @property
    def valid_to(self) -> Optional[date]: ...


TSlice = TypeVar("TSlice", bound=EffectiveDatedSlice)


@dataclass(frozen=True)
class AuditChangeHistoryRecord:
    tenant_id: UUID
    entity_type: str
    entity_id: str
    action: str
    actor_user_id: Optional[UUID]
    actor_role: str
    changed_at_utc: datetime
    valid_from_date: Optional[date]
    reason: Optional[str]
    before_json: Optional[Mapping[str, Any]]
    after_json: Optional[Mapping[str, Any]]
    changed_fields: Tuple[str, ...]


@dataclass(frozen=True)
class TarifRateSlice:
    slice_id: str
    entity_type: str
    entity_id: str
    code: str
    label: str
    hourly_rate_eur: Decimal
    valid_from: date
    valid_to: Optional[date] = None
    reason: Optional[str] = None


@dataclass(frozen=True)
class TimeModelSlice:
    slice_id: str
    time_model_id: str
    valid_from: date
    valid_to: Optional[date] = None
    weekly_target_min_by_weekday: Tuple[int, ...] = (480, 480, 480, 480, 480, 0, 0)
    rounding_mode: str = "NONE"
    karenz_before_min: int = 0
    karenz_after_min: int = 0
    min_break_min: int = 30
    fixed_break_min: int = 0
    reason: Optional[str] = None


def compute_changed_fields(
    before_json: Optional[Mapping[str, Any]],
    after_json: Optional[Mapping[str, Any]],
) -> Tuple[str, ...]:
    """Return sorted field names whose values differ between before and after."""
    before = before_json or {}
    after = after_json or {}
    keys = sorted(set(before.keys()) | set(after.keys()))
    return tuple(k for k in keys if before.get(k) != after.get(k))


def build_audit_change_record(
    *,
    tenant_id: UUID,
    entity_type: str,
    entity_id: str,
    action: str,
    actor_user_id: Optional[UUID],
    actor_role: str,
    changed_at_utc: datetime,
    valid_from_date: Optional[date],
    reason: Optional[str],
    before_json: Optional[Mapping[str, Any]],
    after_json: Optional[Mapping[str, Any]],
) -> AuditChangeHistoryRecord:
    """Create immutable audit_change_history payload enforcing §12.3 reason rule."""
    clean_reason = reason.strip() if reason is not None else None
    if entity_type in REQUIRE_REASON_ENTITY_TYPES:
        if not clean_reason or len(clean_reason) < 5:
            raise ValueError("REASON_REQUIRED_MIN_5_CHARS")
    changed_fields = compute_changed_fields(before_json, after_json)
    return AuditChangeHistoryRecord(
        tenant_id=tenant_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        changed_at_utc=changed_at_utc,
        valid_from_date=valid_from_date,
        reason=clean_reason,
        before_json=dict(before_json) if before_json is not None else None,
        after_json=dict(after_json) if after_json is not None else None,
        changed_fields=changed_fields,
    )


def resolve_active_slice(slices: Iterable[TSlice], on_date: date) -> Optional[TSlice]:
    """Select the effective-dated slice covering on_date (latest valid_from wins)."""
    candidates = [
        item
        for item in slices
        if item.valid_from <= on_date and (item.valid_to is None or on_date <= item.valid_to)
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.valid_from)


def partition_slices(
    slices: Iterable[TSlice],
    reference_date: date,
) -> Dict[str, Any]:
    """Split time slices into current, scheduled (future), and historical buckets."""
    ordered = sorted(slices, key=lambda item: item.valid_from)
    current = resolve_active_slice(ordered, reference_date)
    scheduled = [item for item in ordered if item.valid_from > reference_date]
    historical = [
        item for item in ordered
        if item is not current and item.valid_from <= reference_date
    ]
    return {
        "current": current,
        "scheduled": tuple(scheduled),
        "historical": tuple(historical),
    }
