"""
TimeStamps Backend - PlanSerie (MS 9 Ressourcenplaner)

Template of a recurring appointment: an RRULE, the first start, the
duration in minutes and the holiday rule. Its occurrences are materialised
as plan_eintraege (one row per date), so single days can be moved,
cancelled or released on their own.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Integer, Text, DateTime, ForeignKey,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base

FEIERTAGS_REGELN = ("auslassen", "verschieben", "ignorieren")


class PlanSerie(Base):
    __tablename__ = "plan_serien"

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

    titel: Mapped[str] = mapped_column(Text, nullable=False)
    # RRULE string as dateutil.rrule.rrulestr reads it, e.g.
    # "FREQ=WEEKLY;BYDAY=MO,TU" or "FREQ=DAILY;INTERVAL=2"
    rrule: Mapped[str] = mapped_column(Text, nullable=False)
    start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    dauer_minuten: Mapped[int] = mapped_column(Integer, nullable=False)
    feiertags_regel: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="auslassen",
        server_default="auslassen",
        comment="auslassen | verschieben | ignorieren"
    )
    # Ausnahme-Flags der Serie; Standard lässt Sonntage/Feiertage/freie Tage aus
    include_saturdays: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    include_sundays: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    include_holidays: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )

    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    beschreibung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # JSONB list of resource ids (UUID strings) every occurrence gets
    ressourcen_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    ist_aktiv: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    generiert_bis: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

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
        CheckConstraint("dauer_minuten > 0", name="check_plan_serie_dauer"),
        CheckConstraint(
            "feiertags_regel IN ('auslassen', 'verschieben', 'ignorieren')",
            name="check_plan_serie_feiertags_regel"
        ),
    )

    def __repr__(self) -> str:
        return f"<PlanSerie(id={self.id}, titel={self.titel}, rrule={self.rrule})>"
