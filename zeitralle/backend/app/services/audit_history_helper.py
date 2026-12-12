"""GoBD §12.3 generic append-only audit change history helper."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Mapping, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.calc_engine.history import build_audit_change_record
from app.models.audit_change_history import AuditChangeHistory


def _sanitize_value(value: Any) -> Any:
    """Convert UUID/date/datetime/Decimal/Enum/collections into JSON-serializable primitives."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Enum):
        return _sanitize_value(value.value)
    if isinstance(value, Mapping):
        return {str(k): _sanitize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_sanitize_value(item) for item in value]
    return str(value)


def sanitize_audit_dict(data: Optional[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return a JSON-serializable shallow/deep copy of a snapshot mapping, or None."""
    if data is None:
        return None
    return {str(k): _sanitize_value(v) for k, v in data.items()}


def actor_role_for(user: Any) -> str:
    """Resolve the actor's role from a TokenPayload or user stub."""
    mitarbeiter = getattr(user, "mitarbeiter", None)
    rolle = getattr(mitarbeiter, "rolle", None) if mitarbeiter is not None else None
    if rolle:
        return str(rolle)
    return str(getattr(user, "role", None) or "admin")


async def record_change_history(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    entity_type: str,
    entity_id: Any,
    action: str,
    actor_user_id: Optional[UUID],
    actor_role: str,
    before_dict: Optional[Mapping[str, Any]] = None,
    after_dict: Optional[Mapping[str, Any]] = None,
    valid_from_date: Optional[date] = None,
    reason: Optional[str] = None,
) -> AuditChangeHistory:
    """Build an immutable AuditChangeHistory entry and add it to the active DB transaction."""
    before_json = sanitize_audit_dict(before_dict)
    after_json = sanitize_audit_dict(after_dict)
    rec = build_audit_change_record(
        tenant_id=tenant_id,
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        actor_user_id=actor_user_id,
        actor_role=actor_role or "system",
        changed_at_utc=datetime.now(timezone.utc),
        valid_from_date=valid_from_date,
        reason=reason,
        before_json=before_json,
        after_json=after_json,
    )
    row = AuditChangeHistory(
        tenant_id=rec.tenant_id,
        entity_type=rec.entity_type,
        entity_id=rec.entity_id,
        action=rec.action,
        actor_user_id=rec.actor_user_id,
        actor_role=rec.actor_role,
        changed_at_utc=rec.changed_at_utc,
        valid_from_date=rec.valid_from_date,
        reason=rec.reason,
        before_json=rec.before_json,
        after_json=rec.after_json,
        changed_fields=list(rec.changed_fields),
    )
    db.add(row)
    return row
