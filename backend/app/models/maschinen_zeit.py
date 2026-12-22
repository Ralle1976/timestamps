"""
TimeStamps Backend - MaschinenZeiteintrag (MS 9 Ressourcenplaner)

Actual hours of a machine on an order - the machine-side input for the
MS 4 costing (Nachkalkulation). Corrections are a storno, never a delete.
"""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Integer, Text, DateTime, ForeignKey,
    CheckConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class MaschinenZeiteintrag(Base):
    """ende NULL = the machine is running; at most one running entry per
    machine (partial unique index uq_maschinenzeit_laufend)."""
    __tablename__ = "maschinen_zeiteintraege"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    ressource_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        # costing data must not vanish with a master-data cleanup
        ForeignKey("ressourcen.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    plan_eintrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("plan_eintraege.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    mitarbeiter_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Operator of the machine"
    )

    start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ende: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    pause_minuten: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    storniert: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    storno_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    storno_am: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        CheckConstraint("ende IS NULL OR ende > start", name="check_maschinenzeit_zeitraum"),
        CheckConstraint("pause_minuten >= 0", name="check_maschinenzeit_pause"),
        CheckConstraint(
            "(NOT storniert AND storno_grund IS NULL) OR (storniert AND storno_grund IS NOT NULL)",
            name="check_maschinenzeit_storno"
        ),
        Index(
            "uq_maschinenzeit_laufend", "ressource_id",
            unique=True,
            postgresql_where=text("ende IS NULL AND NOT storniert")
        ),
        Index("ix_maschinenzeit_ressource_start", "ressource_id", "start"),
    )

    def __repr__(self) -> str:
        return (
            f"<MaschinenZeiteintrag(ressource_id={self.ressource_id}, "
            f"auftrag_id={self.auftrag_id}, start={self.start})>"
        )

    @property
    def dauer_stunden(self) -> Decimal:
        """Net hours (pause deducted), kaufmaennisch gerundet; 0 while open."""
        if self.ende is None:
            return Decimal("0.00")
        sekunden = max((self.ende - self.start).total_seconds() - self.pause_minuten * 60, 0)
        return (Decimal(str(sekunden)) / Decimal(3600)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
