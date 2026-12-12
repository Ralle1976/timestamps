"""Wave 2A ORM models: WebPush subscriptions, AutoPauseKonflikt (D1) & NachbearbeitungAntrag (§12.2)."""
from datetime import date, datetime, timezone
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

SUPPORTED_LOCALES = ("de", "en", "pl", "tr", "el", "ar")
NACHBEARBEITUNG_STATUS = ("PENDING_APPROVAL", "APPROVED", "REJECTED")
NACHBEARBEITUNG_KINDS = ("MISSING_BREAK", "CLOCK_OUT", "CLOCK_IN", "WORKED_THROUGH_OVERRIDE")
AUTO_PAUSE_STATES = (
    "AUTO_BREAK_UNREVIEWED",
    "REMINDED_EMPLOYEE",
    "RESOLVED_REAL_BREAK",
    "OVERRIDDEN_WORKED_THROUGH",
    "PERIOD_LOCKED",
)


class WebPushSubscription(Base):
    """Browser VAPID Web-Push subscription (§12.1)."""

    __tablename__ = "web_push_subscriptions"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    endpoint: Mapped[str] = mapped_column(Text, nullable=False)
    p256dh: Mapped[str] = mapped_column(Text, nullable=False)
    auth: Mapped[str] = mapped_column(Text, nullable=False)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )
    last_sent_at_utc: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        Index("idx_web_push_sub_user", "tenant_id", "user_id", "is_active"),
    )


class AutoPauseKonflikt(Base):
    """D1 Auto-Pause State Machine conflict ticket with 30-day repeat counter & BAG 5 AZR 51/24 override."""

    __tablename__ = "auto_pause_konflikte"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    raw_gross_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    recorded_break_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    auto_break_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    raw_order_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    effective_order_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
    )
    state: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="AUTO_BREAK_UNREVIEWED",
        server_default=text("'AUTO_BREAK_UNREVIEWED'"),
    )
    override_reason_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_break_start_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_break_end_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reminded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_reminded_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint(
            "state IN ('AUTO_BREAK_UNREVIEWED', 'REMINDED_EMPLOYEE', 'RESOLVED_REAL_BREAK', 'OVERRIDDEN_WORKED_THROUGH', 'PERIOD_LOCKED')",
            name="check_auto_pause_konflikt_state",
        ),
        Index("idx_auto_pause_konflikte_lookup", "tenant_id", "user_id", "work_date"),
    )


class NachbearbeitungAntrag(Base):
    """§12.2 M4 -> D1 -> R8 Post-shift employee edit pending supervisor approval (never mutates raw punch)."""

    __tablename__ = "nachbearbeitungen"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    zeiteintrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag.id", ondelete="SET NULL"),
        nullable=True,
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    edit_kind: Mapped[str] = mapped_column(Text, nullable=False)
    before_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    after_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="PENDING_APPROVAL",
        server_default=text("'PENDING_APPROVAL'"),
        index=True,
    )
    decided_by: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    decided_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING_APPROVAL', 'APPROVED', 'REJECTED')",
            name="check_nachbearbeitung_status",
        ),
        CheckConstraint(
            "edit_kind IN ('MISSING_BREAK', 'CLOCK_OUT', 'CLOCK_IN', 'WORKED_THROUGH_OVERRIDE')",
            name="check_nachbearbeitung_kind",
        ),
        Index("idx_nachbearbeitungen_tenant_status", "tenant_id", "status", "work_date"),
    )
