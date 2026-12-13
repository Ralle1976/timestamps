"""45-pair rule exclusion matrix (§3), PolicyRiskAcknowledgement check & 422 RULE_CONFLICT."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import itertools
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from app.domain.calc_engine.models import (
    AutoBreakOrderPolicy,
    EmploymentType,
    KarenzOrderPolicy,
    OvertimeCapBehavior,
    PauseRoundingMode,
    RoundingDirection,
    RoundingMode,
    RuleConflictAction,
    RuleSnapshot,
    TimeModelType,
    statutory_params_by_year,
)


class RuleFeature(str):
    pass


from enum import Enum  # noqa: E402


class RuleFeatureEnum(str, Enum):
    PER_PUNCH_ROUNDING = "PER_PUNCH_ROUNDING"
    DAILY_NET_ROUNDING = "DAILY_NET_ROUNDING"
    EMPLOYER_FAVORABLE_ROUNDING = "EMPLOYER_FAVORABLE_ROUNDING"
    PAUSE_ROUND_BEGIN_END = "PAUSE_ROUND_BEGIN_END"
    PAUSE_ROUND_DURATION = "PAUSE_ROUND_DURATION"
    KARENZ_WINDOW = "KARENZ_WINDOW"
    ORDER_CLOCKING = "ORDER_CLOCKING"
    AUTO_OR_FIXED_BREAK = "AUTO_OR_FIXED_BREAK"
    INCLUSIVE_OVERTIME = "INCLUSIVE_OVERTIME"
    TRUST_BASED_MODE = "TRUST_BASED_MODE"


@dataclass(frozen=True)
class MatrixRuleOutcome:
    action: RuleConflictAction
    risk_key: str
    legal_ref: str


@dataclass(frozen=True)
class RuleConflictItem:
    code: str
    risk_key: str
    action: RuleConflictAction
    legal_ref: str
    features: Tuple[str, ...] = ()


@dataclass(frozen=True)
class MatrixEvaluationResult:
    valid: bool
    hard_blocks: Tuple[RuleConflictItem, ...]
    warnings: Tuple[RuleConflictItem, ...]
    unacknowledged_warnings: Tuple[RuleConflictItem, ...]
    active_features: Tuple[RuleFeatureEnum, ...]


class RuleConflictError(Exception):
    """Structured domain error mapping to HTTP 422 RULE_CONFLICT."""

    code = "RULE_CONFLICT"
    http_status = 422

    def __init__(self, conflicts: Sequence[RuleConflictItem]):
        self.conflicts = tuple(conflicts)
        keys = ", ".join(c.risk_key for c in self.conflicts)
        super().__init__(f"{self.code}: {keys}")

    def to_dict(self) -> Dict[str, object]:
        return {
            "code": self.code,
            "http_status": self.http_status,
            "conflicts": [
                {
                    "code": c.code,
                    "risk_key": c.risk_key,
                    "action": c.action.value,
                    "legal_ref": c.legal_ref,
                    "features": list(c.features),
                }
                for c in self.conflicts
            ],
        }


def rule_conflict_to_http_exception(err: RuleConflictError):
    """Convert RuleConflictError to FastAPI HTTPException(422) lazily."""
    from fastapi import HTTPException

    return HTTPException(status_code=err.http_status, detail=err.to_dict())


_PAIR_OVERRIDES: Mapping[frozenset[RuleFeatureEnum], MatrixRuleOutcome] = {
    frozenset({RuleFeatureEnum.PER_PUNCH_ROUNDING, RuleFeatureEnum.DAILY_NET_ROUNDING}): MatrixRuleOutcome(
        action=RuleConflictAction.HARD_BLOCK,
        risk_key="ROUNDING_DOUBLE_MODE_CONFLICT",
        legal_ref="BGB_611A_MILOG_ADDITIVITY",
    ),
    frozenset({RuleFeatureEnum.PAUSE_ROUND_BEGIN_END, RuleFeatureEnum.PAUSE_ROUND_DURATION}): MatrixRuleOutcome(
        action=RuleConflictAction.HARD_BLOCK,
        risk_key="PAUSE_ROUNDING_DOUBLE_MODE_CONFLICT",
        legal_ref="ARBZG_4_PAUSE_ROUNDING",
    ),
    frozenset({RuleFeatureEnum.PER_PUNCH_ROUNDING, RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="EMPLOYER_ROUNDING_PER_PUNCH_RISK",
        legal_ref="BGB_611A_MILOG",
    ),
    frozenset({RuleFeatureEnum.DAILY_NET_ROUNDING, RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="EMPLOYER_ROUNDING_DAILY_NET_RISK",
        legal_ref="BGB_611A_MILOG",
    ),
    frozenset({RuleFeatureEnum.PER_PUNCH_ROUNDING, RuleFeatureEnum.KARENZ_WINDOW}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="KARENZ_PINNED_SKIP_PER_PUNCH_REQUIRED",
        legal_ref="EUGH_BAG_WORKING_TIME",
    ),
    frozenset({RuleFeatureEnum.KARENZ_WINDOW, RuleFeatureEnum.ORDER_CLOCKING}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="KARENZ_ORDER_POLICY_ACK_REQUIRED",
        legal_ref="ORDER_VS_WAGE_TRUTH",
    ),
    frozenset({RuleFeatureEnum.AUTO_OR_FIXED_BREAK, RuleFeatureEnum.TRUST_BASED_MODE}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="TRUST_BASED_AUTO_BREAK_CONFLICT_RISK",
        legal_ref="BAG_5_AZR_51_24_EUGH",
    ),
    frozenset({RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING, RuleFeatureEnum.TRUST_BASED_MODE}): MatrixRuleOutcome(
        action=RuleConflictAction.HARD_BLOCK,
        risk_key="TRUST_BASED_EMPLOYER_ROUNDING_FORBIDDEN",
        legal_ref="EUGH_BAG_TRUST_BASED",
    ),
    frozenset({RuleFeatureEnum.PER_PUNCH_ROUNDING, RuleFeatureEnum.TRUST_BASED_MODE}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="TRUST_BASED_PER_PUNCH_ROUNDING_RISK",
        legal_ref="EUGH_BAG_TRUST_BASED",
    ),
    frozenset({RuleFeatureEnum.INCLUSIVE_OVERTIME, RuleFeatureEnum.TRUST_BASED_MODE}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="TRUST_BASED_INCLUSIVE_OVERTIME_RISK",
        legal_ref="BGB_307_BAG_5_AZR_517_09",
    ),
    frozenset({RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING, RuleFeatureEnum.INCLUSIVE_OVERTIME}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="INCLUSIVE_EMPLOYER_ROUNDING_RISK",
        legal_ref="MILOG_BGB_307",
    ),
    frozenset({RuleFeatureEnum.AUTO_OR_FIXED_BREAK, RuleFeatureEnum.ORDER_CLOCKING}): MatrixRuleOutcome(
        action=RuleConflictAction.WARN_ACK,
        risk_key="AUTO_BREAK_STRICT_NO_ORDER_FALSIFICATION",
        legal_ref="STGB_263_ORDER_TRUTH",
    ),
}


def _build_45_pair_matrix() -> Dict[frozenset[RuleFeatureEnum], MatrixRuleOutcome]:
    matrix: Dict[frozenset[RuleFeatureEnum], MatrixRuleOutcome] = {}
    for left, right in itertools.combinations(RuleFeatureEnum, 2):
        key = frozenset({left, right})
        matrix[key] = _PAIR_OVERRIDES.get(
            key,
            MatrixRuleOutcome(
                action=RuleConflictAction.ALLOW,
                risk_key=f"ALLOW_{left.value}_{right.value}",
                legal_ref="OK",
            ),
        )
    if len(matrix) != 45:
        raise AssertionError(f"Expected 45 pairwise matrix combinations, got {len(matrix)}")
    return matrix


PAIRWISE_EXCLUSION_MATRIX: Dict[frozenset[RuleFeatureEnum], MatrixRuleOutcome] = _build_45_pair_matrix()


def lookup_pair_outcome(left: RuleFeatureEnum, right: RuleFeatureEnum) -> MatrixRuleOutcome:
    if left == right:
        return MatrixRuleOutcome(RuleConflictAction.ALLOW, f"SELF_{left.value}", "OK")
    return PAIRWISE_EXCLUSION_MATRIX[frozenset({left, right})]


def extract_active_features(
    snapshot: RuleSnapshot,
    *,
    requested_rounding_modes: Sequence[RoundingMode] = (),
    requested_pause_rounding_modes: Sequence[PauseRoundingMode] = (),
    has_order_clocking: bool = False,
) -> Set[RuleFeatureEnum]:
    """Derive active features from RuleSnapshot and explicit request flags."""
    active: Set[RuleFeatureEnum] = set()
    modes = set(requested_rounding_modes) or {snapshot.rounding_mode}
    if RoundingMode.PER_PUNCH in modes:
        active.add(RuleFeatureEnum.PER_PUNCH_ROUNDING)
    if RoundingMode.DAILY_NET_SUM in modes:
        active.add(RuleFeatureEnum.DAILY_NET_ROUNDING)
    if snapshot.rounding_direction == RoundingDirection.EMPLOYER_FAVORABLE and (
        RoundingMode.PER_PUNCH in modes or RoundingMode.DAILY_NET_SUM in modes
    ):
        active.add(RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING)

    p_modes = set(requested_pause_rounding_modes) or {snapshot.pause_rounding_mode}
    if PauseRoundingMode.BEGIN_END in p_modes:
        active.add(RuleFeatureEnum.PAUSE_ROUND_BEGIN_END)
    if PauseRoundingMode.DURATION in p_modes:
        active.add(RuleFeatureEnum.PAUSE_ROUND_DURATION)

    if snapshot.karenz_before_min > 0 or snapshot.karenz_after_min > 0:
        active.add(RuleFeatureEnum.KARENZ_WINDOW)
    if has_order_clocking:
        active.add(RuleFeatureEnum.ORDER_CLOCKING)
    if snapshot.auto_break_enabled or bool(snapshot.fixed_break_windows):
        active.add(RuleFeatureEnum.AUTO_OR_FIXED_BREAK)
    if snapshot.overtime_inclusive_hours > Decimal("0") or snapshot.overtime_inclusive_cap_hours is not None:
        active.add(RuleFeatureEnum.INCLUSIVE_OVERTIME)
    if (
        snapshot.time_model_type == TimeModelType.TRUST_BASED
        or snapshot.employment_type == EmploymentType.TRUST_BASED
    ):
        active.add(RuleFeatureEnum.TRUST_BASED_MODE)
    return active


def evaluate_exclusion_matrix(
    snapshot: RuleSnapshot,
    *,
    requested_rounding_modes: Sequence[RoundingMode] = (),
    requested_pause_rounding_modes: Sequence[PauseRoundingMode] = (),
    has_order_clocking: bool = False,
    reference_year: Optional[int] = None,
    require_acknowledgements: bool = True,
    raise_on_conflict: bool = False,
) -> MatrixEvaluationResult:
    """Evaluate all 45 pairwise rules + statutory hard blocks & PolicyRiskAcknowledgements."""
    active = extract_active_features(
        snapshot,
        requested_rounding_modes=requested_rounding_modes,
        requested_pause_rounding_modes=requested_pause_rounding_modes,
        has_order_clocking=has_order_clocking,
    )
    year = reference_year or snapshot.effective_from.year
    statutory = statutory_params_by_year(year)

    hard_blocks: List[RuleConflictItem] = []
    warnings: List[RuleConflictItem] = []

    def _record(action: RuleConflictAction, risk_key: str, legal_ref: str, features: Tuple[str, ...] = ()) -> None:
        item = RuleConflictItem(
            code="RULE_CONFLICT",
            risk_key=risk_key,
            action=action,
            legal_ref=legal_ref,
            features=features,
        )
        if action == RuleConflictAction.HARD_BLOCK:
            hard_blocks.append(item)
        elif action == RuleConflictAction.WARN_ACK:
            warnings.append(item)

    # 1. All pairwise combinations from the 45-pair exclusion matrix
    for left, right in itertools.combinations(sorted(active, key=lambda x: x.value), 2):
        outcome = lookup_pair_outcome(left, right)
        if outcome.action != RuleConflictAction.ALLOW:
            _record(outcome.action, outcome.risk_key, outcome.legal_ref, (left.value, right.value))

    # 2. Structural §3 checks
    if RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING in active:
        if (
            snapshot.employment_type == EmploymentType.MINIJOB
            or snapshot.hourly_wage_eur <= statutory.milog_hourly_eur
        ):
            _record(
                RuleConflictAction.HARD_BLOCK,
                "MILOG_OR_MINIJOB_EMPLOYER_ROUNDING_FORBIDDEN",
                "MILOG_1_BGB_611A",
                (RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING.value,),
            )
        else:
            _record(
                RuleConflictAction.WARN_ACK,
                "EMPLOYER_FAVORABLE_ROUNDING_RISK",
                "BGB_611A_MILOG",
                (RuleFeatureEnum.EMPLOYER_FAVORABLE_ROUNDING.value,),
            )

    if snapshot.pause_rounding_mode != PauseRoundingMode.NONE:
        if snapshot.pause_rounding_threshold_min >= snapshot.pause_rounding_interval_min:
            _record(
                RuleConflictAction.HARD_BLOCK,
                "PAUSE_ROUNDING_THRESHOLD_GE_INTERVAL",
                "ARBZG_4",
                (snapshot.pause_rounding_mode.value,),
            )

    if RuleFeatureEnum.KARENZ_WINDOW in active and has_order_clocking:
        if snapshot.karenz_order_policy == KarenzOrderPolicy.SILENT_DIFFERENCE:
            _record(
                RuleConflictAction.HARD_BLOCK,
                "KARENZ_ORDER_SILENT_DIFFERENCE_FORBIDDEN",
                "BGB_611A_ORDER_TRUTH",
                (RuleFeatureEnum.KARENZ_WINDOW.value, RuleFeatureEnum.ORDER_CLOCKING.value),
            )

    if RuleFeatureEnum.AUTO_OR_FIXED_BREAK in active:
        if not snapshot.deduct_recorded_breaks_from_auto:
            _record(
                RuleConflictAction.HARD_BLOCK,
                "AUTO_BREAK_DOUBLE_DEDUCTION_FORBIDDEN",
                "ARBZG_4_DOUBLE_DEDUCT",
                (RuleFeatureEnum.AUTO_OR_FIXED_BREAK.value,),
            )
        if not snapshot.auto_break_override_enabled or not snapshot.fixed_break_override_enabled:
            _record(
                RuleConflictAction.HARD_BLOCK,
                "BAG_5_AZR_51_24_OVERRIDE_REQUIRED",
                "BAG_5_AZR_51_24",
                (RuleFeatureEnum.AUTO_OR_FIXED_BREAK.value,),
            )

    if snapshot.allow_short_break_credit:
        _record(
            RuleConflictAction.WARN_ACK,
            "ALLOW_SHORT_BREAK_CREDIT_RISK",
            "ARBZG_4_SATZ_2_15M",
        )

    if snapshot.auto_break_order_policy == AutoBreakOrderPolicy.SYNC_ORDER_AND_WAGE:
        if snapshot.sync_order_auto_break_without_client_signoff:
            _record(
                RuleConflictAction.HARD_BLOCK,
                "SYNC_ORDER_AUTO_BREAK_REQUIRES_CLIENT_SIGNOFF",
                "STGB_263_BILLING",
            )
        else:
            _record(
                RuleConflictAction.WARN_ACK,
                "SYNTHETIC_AUTO_BREAK_ORDER_SYNC_RISK",
                "STGB_263_BILLING",
            )

    if snapshot.multi_crew_overlap_allowed:
        _record(
            RuleConflictAction.HARD_BLOCK,
            "MULTI_CREW_OVERLAP_FORBIDDEN",
            "BGB_ORDER_INTEGRITY",
        )

    if RuleFeatureEnum.INCLUSIVE_OVERTIME in active:
        if (
            snapshot.employment_type == EmploymentType.MINIJOB
            or snapshot.overtime_inclusive_cap_hours is None
            or snapshot.overtime_inclusive_cap_hours <= Decimal("0")
            or snapshot.overtime_inclusive_hours > snapshot.overtime_inclusive_cap_hours
        ):
            _record(
                RuleConflictAction.HARD_BLOCK,
                "INCLUSIVE_OVERTIME_UNBOUNDED_OR_MINIJOB",
                "BGB_307_BAG_5_AZR_517_09",
                (RuleFeatureEnum.INCLUSIVE_OVERTIME.value,),
            )
        else:
            _record(
                RuleConflictAction.WARN_ACK,
                "INCLUSIVE_OVERTIME_CAP_RISK",
                "BGB_307_BAG_5_AZR_517_09",
                (RuleFeatureEnum.INCLUSIVE_OVERTIME.value,),
            )

    if snapshot.overtime_cap_behavior == OvertimeCapBehavior.FORFEIT:
        if snapshot.employment_type == EmploymentType.MINIJOB:
            _record(
                RuleConflictAction.HARD_BLOCK,
                "MINIJOB_OVERTIME_FORFEIT_FORBIDDEN",
                "MILOG_MINIJOB",
            )
        else:
            _record(
                RuleConflictAction.WARN_ACK,
                "OVERTIME_FORFEIT_KAPPUNG_RISK",
                "BGB_611A",
            )

    if len(set(snapshot.vacation_modes_configured)) > 1:
        _record(
            RuleConflictAction.HARD_BLOCK,
            "VACATION_MODE_MUTUALLY_EXCLUSIVE",
            "BURLG_5_SOKA_BAU",
        )

    if snapshot.vacation_forfeit_enabled and not snapshot.vacation_forfeit_notice_logged:
        _record(
            RuleConflictAction.HARD_BLOCK,
            "VACATION_FORFEIT_COOPERATION_NOTICE_REQUIRED",
            "EUGH_BAG_9_AZR_266_20",
        )

    acked_keys = {ack.risk_key for ack in snapshot.policy_risk_acknowledgements}
    unacked = tuple(w for w in warnings if w.risk_key not in acked_keys)
    all_blocking = tuple(hard_blocks) + (unacked if require_acknowledgements else ())
    valid = len(all_blocking) == 0

    if raise_on_conflict and not valid:
        raise RuleConflictError(all_blocking)

    return MatrixEvaluationResult(
        valid=valid,
        hard_blocks=tuple(hard_blocks),
        warnings=tuple(warnings),
        unacknowledged_warnings=unacked,
        active_features=tuple(sorted(active, key=lambda x: x.value)),
    )
